"""Compare voice-command transcripts and recorded actions offline."""

import argparse
import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path


class InputError(ValueError):
    pass


def unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InputError("duplicate JSON field")
        result[key] = value
    return result


def load(path):
    with path.open("rb") as stream:
        data = stream.read(4_194_305)
    if len(data) > 4_194_304:
        raise InputError("input exceeds 4 MiB")
    return json.loads(data.decode("utf-8-sig"), object_pairs_hook=unique_fields)


def valid_id(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}", value)


def checked(value, field, *, blank=False):
    if not isinstance(value, str) or (not blank and not value.strip()):
        raise InputError(f"expected a string in {field}")
    value.encode("utf-8")  # Reject lone surrogates even in escaped JSON strings.
    return value


def normalized(text):
    return " ".join(unicodedata.normalize("NFC", text).lower().split())


def signals(text):
    # Conservative lexical hints only. Keep numeric punctuation and signs.
    words = re.findall(r"[\w]+(?:'[\w]+)?", text.replace("’", "'"))
    negations = [w for w in words if w in {"não", "nao", "nunca", "not", "never"}
                 or w.endswith("n't")]
    numbers = re.findall(r"[-+]?\d+(?:[.,]\d+)*%?", text)
    return negations, numbers


def compare(row):
    if not isinstance(row, dict) or row.keys() - {
        "id", "reference", "transcript", "expected", "observed"
    }:
        raise InputError("invalid record or unexpected field")
    if not valid_id(row.get("id")):
        raise InputError("invalid id")
    ref = normalized(checked(row.get("reference"), "reference"))
    heard = normalized(checked(row.get("transcript"), "transcript", blank=True))
    expected = checked(row.get("expected"), "expected")
    observed = row.get("observed")
    action = "unknown"
    if observed is not None:
        action = "match" if checked(observed, "observed") == expected else "mismatch"
    flags = []
    if not heard:
        flags.append("empty_transcript")
    for label, before, after in zip(("negation", "number"), signals(ref), signals(heard)):
        if before != after:
            flags.append(label)
    return {"id": row["id"], "text": "match" if ref == heard else "changed",
            "action": action, "flags": flags}


def records(rows):
    if not isinstance(rows, list) or not rows:
        raise InputError("expected a nonempty array of records")
    seen = set()
    results = []
    for i, row in enumerate(rows, 1):
        try:
            result = compare(row)
            if result["id"] in seen:
                raise InputError("duplicate id")
        except InputError as exc:
            raise InputError(f"record {i}: {exc}") from exc
        seen.add(result["id"])
        results.append(result)
    return results


def opensky(data, references):
    """Pair runs by language and run number. A shortcut result is not an action."""
    if not isinstance(data, dict) or data.keys() != {"primary", "comparison"}:
        raise InputError("expected primary and comparison arrays")
    if not isinstance(references, dict):
        raise InputError("expected a reference map")
    results = []
    pairs = {}
    for group in ("primary", "comparison"):
        rows = data[group]
        if not isinstance(rows, list) or not rows:
            raise InputError(f"empty or invalid {group} array")
        pairs[group] = set()
        for i, row in enumerate(rows, 1):
            if not isinstance(row, dict):
                raise InputError(f"invalid {group} record {i}")
            lang, run, shortcut = row.get("id"), row.get("run"), row.get("result")
            if not valid_id(lang) or lang not in references:
                raise InputError(f"invalid or missing reference for {group} record {i}")
            if type(run) is not int or run < 1 or (lang, run) in pairs[group]:
                raise InputError(f"invalid or duplicate run in {group} record {i}")
            pairs[group].add((lang, run))
            if shortcut not in ("match", "miss", "wrong action"):
                raise InputError(f"invalid shortcut in {group} record {i}")
            result = compare({"id": f"{group}.{run}.{lang}", "reference": references[lang],
                              "transcript": row.get("text"), "expected": "intended shortcut"})
            results.append(dict(result, group=group, shortcut=shortcut))
    if pairs["primary"] != pairs["comparison"]:
        raise InputError("unpaired OpenSky runs")
    return results


def report(results):
    counts = {"total": len(results)}
    for key in ("text", "action"):
        counts[key] = dict(Counter(row[key] for row in results))
    if "shortcut" in results[0]:
        counts["shortcuts"] = {
            group: dict(Counter(r["shortcut"] for r in results if r["group"] == group))
            for group in ("primary", "comparison")
        }
    return {"summary": counts, "rows": results}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("input", type=Path, help="local UTF-8 JSON file")
    parser.add_argument("--opensky", type=Path, metavar="REFS",
                        help="read OpenSky benchmark using a local reference map")
    parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    parser.add_argument("--strict", action="store_true",
                        help="exit 1 on changed text, action mismatch or missing evidence")
    args = parser.parse_args(argv)
    try:
        data = load(args.input)
        rows = opensky(data, load(args.opensky)) if args.opensky else records(data)
    except InputError as exc:
        parser.error(str(exc))
    except json.JSONDecodeError as exc:
        parser.error(f"invalid JSON at line {exc.lineno}, column {exc.colno}")
    except (OSError, ValueError, RecursionError):
        parser.error("cannot read local UTF-8 JSON input")
    output = report(rows)
    if args.json:
        print(json.dumps(output, sort_keys=True))
    else:
        for row in rows:
            fields = [row["id"], "text=" + row["text"], "action=" + row["action"]]
            if "shortcut" in row:
                fields.append("shortcut=" + row["shortcut"].replace(" ", "_"))
            if row["flags"]:
                fields.append("flags=" + ",".join(row["flags"]))
            print("  ".join(fields))
        print(json.dumps(output["summary"], sort_keys=True))
    return int(args.strict and any(
        row["text"] != "match" or row["action"] != "match" for row in rows
    ))


if __name__ == "__main__":
    sys.exit(main())
