# Code freeze for the final blind evaluation

Frozen on 6 December 2026, before the final blind case set was written.

| part | fingerprint |
|---|---|
| triage code: `607cd7a2123d` | `app/triage/*.py` and `*.json` (same hash as `code_fingerprint()` in run_triage_eval.py) |
| backend app | `0060be368390` |
| frontend src | `98642ba8f193` |

Rules for the final blind set:

1. The cases are written by someone who has not seen the code, the rules or the earlier case sets.
2. They are scored once with `python -m evaluation.run_final_blind <file>`, which refuses to run if the triage code changed.
3. Nothing is fixed because of these results. Failures are reported as they are.
4. Any fix made afterwards is a new version; the blind result stays tied to the frozen code above.
