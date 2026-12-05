# Triage evaluation

Generated 2026-12-05 07:37 UTC by `evaluation/run_triage_eval.py`.
Previously inspected 13-case audit, now used for regression. The original pre-repair report is preserved.

## Results

| metric (audit cases split) | legacy keyword | rules | rules + semantic (t=0.89, m=0.03) |
|---|---:|---:|---:|
| Urgent recall (EMERGENCY+SAME_DAY) | 42.9% (3/7) | 85.7% (6/7) | 100.0% (7/7) |
| Urgent precision | 100.0% (3/3) | 100.0% (6/6) | 100.0% (7/7) |
| False-alarm rate (non-urgent flagged urgent) | 0.0% (0/6) | 0.0% (0/6) | 0.0% (0/6) |
| EMERGENCY_NOW recall | - | 66.7% (2/3) | 100.0% (3/3) |
| EMERGENCY_NOW precision | - | 100.0% (2/2) | 100.0% (3/3) |
| SAME_DAY recall (exact) | - | 100.0% (4/4) | 100.0% (4/4) |
| SAME_DAY recall (>= SAME_DAY) | - | 100.0% (4/4) | 100.0% (4/4) |
| Under-triage rate (unsafe) | - | 7.7% (1/13) | 0.0% (0/13) |
| Over-triage rate | - | 0.0% (0/13) | 0.0% (0/13) |
| 4-class accuracy | - | 92.3% (12/13) | 100.0% (13/13) |
| 4-class macro-F1 | - | 0.914 | 1.000 |
| Category correct (when level correct) | - | n/a | n/a |
| Urgent recall - en | 33.3% (1/3) | 100.0% (3/3) | 100.0% (3/3) |
| Urgent recall - hi | 50.0% (1/2) | 50.0% (1/2) | 100.0% (2/2) |
| Urgent recall - hinglish | 50.0% (1/2) | 100.0% (2/2) | 100.0% (2/2) |

Legacy keyword layer only distinguishes urgent / not urgent, so it has no 4-level metrics.

Reference, not directly comparable (different data, languages and labels): Jha et al. (CMU, 2026) report 86.7% emergency recall, 89.7% precision, 95.6% EMERGENCY NOW recall and 77.8% SAME DAY recall.

## Error analysis - rules + semantic (t=0.89, m=0.03)

Under-triaged (0) - the unsafe errors:

- none

Over-triaged (0):

- none

### Confusion matrix (rows = gold, columns = predicted)

| gold \ pred | EMERGENCY_NOW | SAME_DAY | SEE_DOCTOR | ROUTINE |
|---|---:|---:|---:|---:|
| EMERGENCY_NOW | 3 | 0 | 0 | 0 |
| SAME_DAY | 0 | 4 | 0 | 0 |
| SEE_DOCTOR | 0 | 0 | 3 | 0 |
| ROUTINE | 0 | 0 | 0 | 3 |
