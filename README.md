# VoiceTurnCheck

[Português do Brasil](README.pt-BR.md)

Did the transcript change, or did an agent pick the wrong action despite a correct transcript? Compare both stages from saved evidence. VoiceTurnCheck runs locally with Python 3.11+ and the standard library. It reads JSON, never records audio, calls an API or drives the desktop.

## Try six synthetic commands

```sh
python voiceturncheck.py demo.json
python voiceturncheck.py demo.json --json
python -B -m unittest -v
```

Three lines from the demo illustrate different investigations.

```text
en-route  text=match  action=mismatch
pt-neg  text=changed  action=mismatch  flags=negation
pt-gap  text=match  action=unknown
```

Inspect routing and execution for the first case. In the second, a negation disappeared and the action differs, but the records alone cannot establish causation. For the third, look for the missing action log before classifying the outcome.

## Your own records

Provide a nonempty UTF-8 JSON array (up to 4 MiB per input file). One row represents one turn.

```json
[
  {"id":"case-1","reference":"Open notes","transcript":"Open notes","expected":"open:notes","observed":"open:mail"},
  {"id":"case-2","reference":"Do not send","transcript":"Do not send","expected":"no_action","observed":null}
]
```

- Use unique, non-sensitive IDs of 1–80 ASCII letters, digits, dots, underscores or hyphens, starting with a letter or digit. The report includes IDs and classifications only. Keep raw files private.
- `reference` is what you intended to say. `transcript` is the text recorded by the speech engine. An empty transcript is valid. Comparison ignores case via lowercasing, repeated whitespace and Unicode canonical differences (NFC). Accents, order and punctuation matter.
- `expected` and `observed` are exact, case-sensitive labels in your own vocabulary. Include important details such as the recipient or amount in those labels. Only use `no_action` when an explicit decision to do nothing is expected or documented. A missing or null `observed` means `unknown`.
- `negation` flags differences in a short list of Portuguese and English negation markers. `number` checks ordered numeric strings, including signs, decimal separators and percentages. These hints can miss changes of meaning, including moved negations or spelled-out quantities. The tool does not infer intent, verify side effects or classify safety.

By default a valid report exits 0. Add `--strict` to exit 1 for any changed text, mismatched action or unknown action. Input errors exit 2 without printing partial results. Use `--json` for a structured summary and rows.

## Compare an OpenSky benchmark

Use a local copy of [the benchmark JSON](https://github.com/saadkamal/opensky/blob/main/docs/benchmarks/whisper-languages.json). Build a separate UTF-8 JSON object mapping each language ID to its reference sentence from the [matching test script](https://github.com/saadkamal/opensky/blob/main/scripts/check-languages.js). A synthetic example of that format is `{"en":"Open notes","pt":"Abrir notas"}`. Use the actual IDs and phrases for your file.

```sh
python voiceturncheck.py whisper-languages.json --opensky refs.json --json
```

The adapter requires paired `primary` and `comparison` arrays keyed by `id` and positive integer `run`. It compares `text` to the reference and preserves the logged shortcut result (`match`, `miss`, `wrong action`). The [benchmark](https://github.com/saadkamal/opensky/blob/main/docs/benchmarks/whisper.md) stops at shortcut selection. Every action is therefore `unknown`, and strict mode always exits 1 for this format. No external data ships with the demo.
