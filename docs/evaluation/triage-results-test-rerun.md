# Triage evaluation

Generated 2026-12-05 07:37 UTC by `evaluation/run_triage_eval.py`.
Original benchmark with team labels. Known misses were inspected for the audit fixes, so current scores on it are regression results.

## Results

| metric (test split) | legacy keyword | rules | rules + semantic (t=0.89, m=0.03) |
|---|---:|---:|---:|
| Urgent recall (EMERGENCY+SAME_DAY) | 30.0% (15/50) | 88.0% (44/50) | 100.0% (50/50) |
| Urgent precision | 83.3% (15/18) | 97.8% (44/45) | 98.0% (50/51) |
| False-alarm rate (non-urgent flagged urgent) | 6.0% (3/50) | 2.0% (1/50) | 2.0% (1/50) |
| EMERGENCY_NOW recall | - | 77.8% (21/27) | 100.0% (27/27) |
| EMERGENCY_NOW precision | - | 100.0% (21/21) | 100.0% (27/27) |
| SAME_DAY recall (exact) | - | 95.7% (22/23) | 100.0% (23/23) |
| SAME_DAY recall (>= SAME_DAY) | - | 95.7% (22/23) | 100.0% (23/23) |
| Under-triage rate (unsafe) | - | 8.0% (8/100) | 0.0% (0/100) |
| Over-triage rate | - | 1.0% (1/100) | 1.0% (1/100) |
| 4-class accuracy | - | 91.0% (91/100) | 99.0% (99/100) |
| 4-class macro-F1 | - | 0.914 | 0.990 |
| Category correct (when level correct) | - | 98.4% (63/64) | 95.8% (69/72) |
| Urgent recall - en | 22.7% (5/22) | 95.5% (21/22) | 100.0% (22/22) |
| Urgent recall - hi | 50.0% (6/12) | 83.3% (10/12) | 100.0% (12/12) |
| Urgent recall - hinglish | 25.0% (4/16) | 81.2% (13/16) | 100.0% (16/16) |

Legacy keyword layer only distinguishes urgent / not urgent, so it has no 4-level metrics.

Reference, not directly comparable (different data, languages and labels): Jha et al. (CMU, 2026) report 86.7% emergency recall, 89.7% precision, 95.6% EMERGENCY NOW recall and 77.8% SAME DAY recall.

## Error analysis - rules + semantic (t=0.89, m=0.03)

Under-triaged (0) - the unsafe errors:

- none

Over-triaged (1):

- t091 [en] gold=ROUTINE pred=SAME_DAY: How common is bleeding in early pregnancy?

### Confusion matrix (rows = gold, columns = predicted)

| gold \ pred | EMERGENCY_NOW | SAME_DAY | SEE_DOCTOR | ROUTINE |
|---|---:|---:|---:|---:|
| EMERGENCY_NOW | 27 | 0 | 0 | 0 |
| SAME_DAY | 0 | 23 | 0 | 0 |
| SEE_DOCTOR | 0 | 0 | 23 | 0 |
| ROUTINE | 0 | 1 | 0 | 26 |
