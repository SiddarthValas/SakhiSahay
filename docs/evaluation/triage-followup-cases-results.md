# Triage evaluation

Generated 2026-12-05 07:37 UTC by `evaluation/run_triage_eval.py`.
Separate case file: `triage_followup_cases.yaml` (12 cases). These synthetic labels are proposed from the references in each case and still need independent clinical review.

## Results

| metric (audit cases split) | legacy keyword | rules | rules + semantic (t=0.89, m=0.03) |
|---|---:|---:|---:|
| Urgent recall (EMERGENCY+SAME_DAY) | 50.0% (3/6) | 100.0% (6/6) | 100.0% (6/6) |
| Urgent precision | 100.0% (3/3) | 100.0% (6/6) | 100.0% (6/6) |
| False-alarm rate (non-urgent flagged urgent) | 0.0% (0/6) | 0.0% (0/6) | 0.0% (0/6) |
| EMERGENCY_NOW recall | - | 100.0% (3/3) | 100.0% (3/3) |
| EMERGENCY_NOW precision | - | 100.0% (3/3) | 100.0% (3/3) |
| SAME_DAY recall (exact) | - | 100.0% (3/3) | 100.0% (3/3) |
| SAME_DAY recall (>= SAME_DAY) | - | 100.0% (3/3) | 100.0% (3/3) |
| Under-triage rate (unsafe) | - | 16.7% (2/12) | 8.3% (1/12) |
| Over-triage rate | - | 0.0% (0/12) | 0.0% (0/12) |
| 4-class accuracy | - | 83.3% (10/12) | 91.7% (11/12) |
| 4-class macro-F1 | - | 0.812 | 0.914 |
| Category correct (when level correct) | - | n/a | n/a |
| Urgent recall - en | 0.0% (0/2) | 100.0% (2/2) | 100.0% (2/2) |
| Urgent recall - hi | 50.0% (1/2) | 100.0% (2/2) | 100.0% (2/2) |
| Urgent recall - hinglish | 100.0% (2/2) | 100.0% (2/2) | 100.0% (2/2) |

Legacy keyword layer only distinguishes urgent / not urgent, so it has no 4-level metrics.

Reference, not directly comparable (different data, languages and labels): Jha et al. (CMU, 2026) report 86.7% emergency recall, 89.7% precision, 95.6% EMERGENCY NOW recall and 77.8% SAME DAY recall.

## Error analysis - rules + semantic (t=0.89, m=0.03)

Under-triaged (1) - the unsafe errors:

- f03 [en] gold=SEE_DOCTOR pred=ROUTINE: For the last three months my periods have kept me from going to work because of the flow.

Over-triaged (0):

- none

### Confusion matrix (rows = gold, columns = predicted)

| gold \ pred | EMERGENCY_NOW | SAME_DAY | SEE_DOCTOR | ROUTINE |
|---|---:|---:|---:|---:|
| EMERGENCY_NOW | 3 | 0 | 0 | 0 |
| SAME_DAY | 0 | 3 | 0 | 0 |
| SEE_DOCTOR | 0 | 0 | 2 | 1 |
| ROUTINE | 0 | 0 | 0 | 3 |
