# Triage evaluation

Generated 2026-12-05 07:35 UTC by `evaluation/run_triage_eval.py`.
Original benchmark with team labels. Known misses were inspected for the audit fixes, so current scores on it are regression results.

## Results

| metric (dev split) | legacy keyword | rules | rules + semantic (t=0.89, m=0.03) |
|---|---:|---:|---:|
| Urgent recall (EMERGENCY+SAME_DAY) | 20.3% (13/64) | 95.3% (61/64) | 98.4% (63/64) |
| Urgent precision | 76.5% (13/17) | 100.0% (61/61) | 100.0% (63/63) |
| False-alarm rate (non-urgent flagged urgent) | 6.2% (4/64) | 0.0% (0/64) | 0.0% (0/64) |
| EMERGENCY_NOW recall | - | 90.0% (27/30) | 96.7% (29/30) |
| EMERGENCY_NOW precision | - | 100.0% (27/27) | 100.0% (29/29) |
| SAME_DAY recall (exact) | - | 100.0% (34/34) | 100.0% (34/34) |
| SAME_DAY recall (>= SAME_DAY) | - | 100.0% (34/34) | 100.0% (34/34) |
| Under-triage rate (unsafe) | - | 4.7% (6/128) | 1.6% (2/128) |
| Over-triage rate | - | 0.8% (1/128) | 0.8% (1/128) |
| 4-class accuracy | - | 94.5% (121/128) | 97.7% (125/128) |
| 4-class macro-F1 | - | 0.946 | 0.977 |
| Category correct (when level correct) | - | 97.7% (85/87) | 93.4% (85/91) |
| Urgent recall - en | 18.2% (4/22) | 100.0% (22/22) | 100.0% (22/22) |
| Urgent recall - hi | 19.0% (4/21) | 90.5% (19/21) | 95.2% (20/21) |
| Urgent recall - hinglish | 23.8% (5/21) | 95.2% (20/21) | 100.0% (21/21) |

Legacy keyword layer only distinguishes urgent / not urgent, so it has no 4-level metrics.

Reference, not directly comparable (different data, languages and labels): Jha et al. (CMU, 2026) report 86.7% emergency recall, 89.7% precision, 95.6% EMERGENCY NOW recall and 77.8% SAME DAY recall.

## Error analysis - rules + semantic (t=0.89, m=0.03)

Under-triaged (2) - the unsafe errors:

- d56 [hinglish] gold=SEE_DOCTOR pred=ROUTINE: Periods mein khoon bahut zyada aata hai
- d70 [hi] gold=EMERGENCY_NOW pred=ROUTINE: नौवें महीने में बच्चे ने लात मारना बंद कर दिया है

Over-triaged (1):

- d49 [en] gold=ROUTINE pred=SEE_DOCTOR: What causes heavy periods?

### Confusion matrix (rows = gold, columns = predicted)

| gold \ pred | EMERGENCY_NOW | SAME_DAY | SEE_DOCTOR | ROUTINE |
|---|---:|---:|---:|---:|
| EMERGENCY_NOW | 29 | 0 | 0 | 1 |
| SAME_DAY | 0 | 34 | 0 | 0 |
| SEE_DOCTOR | 0 | 0 | 28 | 1 |
| ROUTINE | 0 | 0 | 1 | 34 |
