# Triage evaluation

Generated 2026-12-05 19:02 UTC by `evaluation/run_triage_eval.py`.
Separate case file: `triage_audit2_cases.yaml` (17 cases). These synthetic labels are proposed from the references in each case and still need independent clinical review.

Configuration: triage code `607cd7a2123d`; columns set their own switches (rules: no semantic, no classifier, no language model; rules + semantic: semantic only; deployed offline: semantic + embedding classifier); no language model in any column (that comparison is docs/evaluation/triage-comparison*.md).

## Results

| metric (audit cases split) | legacy keyword | rules | rules + semantic (t=0.89, m=0.03) | deployed offline: + embedding classifier |
|---|---:|---:|---:|---:|
| Urgent recall (EMERGENCY+SAME_DAY) | 7.1% (1/14) | 71.4% (10/14) | 85.7% (12/14) | 100.0% (14/14) |
| Urgent precision | 100.0% (1/1) | 100.0% (10/10) | 100.0% (12/12) | 100.0% (14/14) |
| False-alarm rate (non-urgent flagged urgent) | 0.0% (0/3) | 0.0% (0/3) | 0.0% (0/3) | 0.0% (0/3) |
| EMERGENCY_NOW recall | - | 87.5% (7/8) | 100.0% (8/8) | 100.0% (8/8) |
| EMERGENCY_NOW precision | - | 100.0% (7/7) | 100.0% (8/8) | 100.0% (8/8) |
| SAME_DAY recall (exact) | - | 50.0% (3/6) | 66.7% (4/6) | 100.0% (6/6) |
| SAME_DAY recall (>= SAME_DAY) | - | 50.0% (3/6) | 66.7% (4/6) | 100.0% (6/6) |
| Under-triage rate (unsafe) | - | 23.5% (4/17) | 11.8% (2/17) | 0.0% (0/17) |
| Over-triage rate | - | 0.0% (0/17) | 0.0% (0/17) | 0.0% (0/17) |
| 4-class accuracy | - | 76.5% (13/17) | 88.2% (15/17) | 100.0% (17/17) |
| 4-class macro-F1 | - | 0.550 | 0.637 | 0.750 |
| Category correct (when level correct) | - | 100.0% (10/10) | 100.0% (12/12) | 100.0% (12/12) |
| Urgent recall - en | 20.0% (1/5) | 60.0% (3/5) | 80.0% (4/5) | 100.0% (5/5) |
| Urgent recall - hi | 0.0% (0/6) | 66.7% (4/6) | 83.3% (5/6) | 100.0% (6/6) |
| Urgent recall - hinglish | 0.0% (0/3) | 100.0% (3/3) | 100.0% (3/3) | 100.0% (3/3) |

Legacy keyword layer only distinguishes urgent / not urgent, so it has no 4-level metrics.

Reference, not directly comparable (different data, languages and labels): Jha et al. (CMU, 2026) report 86.7% emergency recall, 89.7% precision, 95.6% EMERGENCY NOW recall and 77.8% SAME DAY recall.

## Error analysis - deployed offline: + embedding classifier

Under-triaged (0) - the unsafe errors:

- none

Over-triaged (0):

- none

### Confusion matrix (rows = gold, columns = predicted)

| gold \ pred | EMERGENCY_NOW | SAME_DAY | SEE_DOCTOR | ROUTINE |
|---|---:|---:|---:|---:|
| EMERGENCY_NOW | 8 | 0 | 0 | 0 |
| SAME_DAY | 0 | 6 | 0 | 0 |
| SEE_DOCTOR | 0 | 0 | 0 | 0 |
| ROUTINE | 0 | 0 | 0 | 3 |
