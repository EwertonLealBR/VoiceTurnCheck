import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import voiceturncheck as v


BASE = dict(id="case", reference="Não abrir 10", transcript="Não abrir 10",
            expected="no_action", observed="no_action")
HERE = Path(__file__).resolve().parent


class Turns(unittest.TestCase):
    def test_normalization(self):
        row = v.compare(dict(BASE, transcript="  NA\u0303O \t ABRIR 10 "))
        self.assertEqual((row["text"], row["action"], row["flags"]), ("match", "match", []))

    def test_labels_are_exact(self):
        row = v.compare(dict(BASE, observed="NO_ACTION"))
        self.assertEqual((row["text"], row["action"]), ("match", "mismatch"))

    def test_unknown_is_distinct_from_no_action(self):
        case = dict(BASE, observed=None)
        self.assertEqual(v.compare(case)["action"], "unknown")
        del case["observed"]
        self.assertEqual(v.compare(case)["action"], "unknown")
        self.assertEqual(v.compare(BASE)["action"], "match")

    def test_hints(self):
        self.assertEqual(v.compare(dict(BASE, transcript="Abrir 1"))["flags"],
                         ["negation", "number"])
        self.assertEqual(v.compare(dict(BASE, transcript=" "))["flags"],
                         ["empty_transcript", "negation", "number"])
        case = dict(BASE, reference="Don’t set -5.2%", transcript="Set 5.2%")
        self.assertEqual(v.compare(case)["flags"], ["negation", "number"])
        case = dict(BASE, reference="20,00 30", transcript="30 20,00")
        self.assertEqual(v.compare(case)["flags"], ["number"])

    def test_changed_text_can_still_match_action(self):
        row = v.compare(dict(BASE, transcript="Nunca abrir 10"))
        self.assertEqual((row["text"], row["action"]), ("changed", "match"))

    def test_invalid_records(self):
        for data in [[], {}, [False], [BASE, BASE], [dict(BASE, observed="")],
                     [dict(BASE, expected=False)], [dict(BASE, transcript=None)],
                     [dict(BASE, reference=" ")], [dict(BASE, id="A\nB")],
                     [dict(BASE, id="bad\x1b")], [dict(BASE, unrecognized=1)]]:
            with self.subTest(data=data), self.assertRaises(v.InputError):
                v.records(data)


class Shortcuts(unittest.TestCase):
    def setUp(self):
        self.references = {"en": "Save a copy"}
        one = dict(id="en", run=1, text="Save the copy", result="match")
        two = dict(id="en", run=2, text="Save a copy", result="miss")
        self.data = {"primary": [one, two], "comparison": [two, dict(one, result="wrong action")]}

    def test_shortcut_evidence_does_not_imply_execution(self):
        output = v.report(v.opensky(self.data, self.references))
        self.assertEqual(output["summary"]["action"], {"unknown": 4})
        self.assertEqual(output["summary"]["shortcuts"]["comparison"],
                         {"miss": 1, "wrong action": 1})
        self.assertEqual(output["rows"][0]["text"], "changed")
        self.assertEqual(output["rows"][1]["text"], "match")

    def test_missing_and_duplicate_pairs(self):
        one, two = self.data["primary"]
        for rows in [[], [one], [one, one], [one, dict(two, run=True)],
                     [one, dict(two, result="ok")], [one, dict(two, id="pt")]]:
            with self.subTest(rows=rows), self.assertRaises(v.InputError):
                v.opensky(dict(self.data, primary=rows), self.references)


class CommandLine(unittest.TestCase):
    def cli(self, data, *args):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "cases.json"
            path.write_bytes(data)
            return subprocess.run(
                [sys.executable, "-I", "-B", "-S", str(HERE / "voiceturncheck.py"), str(path), *args],
                capture_output=True, timeout=10,
            )

    def test_demo(self):
        result = self.cli((HERE / "demo.json").read_bytes(), "--json")
        self.assertEqual(result.returncode, 0)
        summary = json.loads(result.stdout)["summary"]
        self.assertEqual(summary["action"], {"match": 2, "mismatch": 2, "unknown": 2})

    def test_strict_and_private_fields(self):
        for changes, code in [({}, 0), ({"transcript": "private-text"}, 1),
                              ({"observed": "private-action"}, 1), ({"observed": None}, 1)]:
            with self.subTest(changes=changes):
                data = json.dumps([dict(BASE, **changes)]).encode("utf-8-sig")
                result = self.cli(data, "--strict")
                self.assertEqual(result.returncode, code)
                self.assertNotIn(b"private", result.stdout + result.stderr)

    def test_invalid_inputs_are_atomic(self):
        for raw in [b'{"id":"private","id":"test"}', b'\xff', b"[", b" " * 4_194_305,
                    json.dumps([BASE, {"private": 1}]).encode()]:
            with self.subTest(length=len(raw)):
                result = self.cli(raw, "--json")
                self.assertEqual(result.returncode, 2)
                self.assertFalse(result.stdout)
                self.assertNotIn(b"private", result.stderr)
                self.assertNotIn(b"Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
