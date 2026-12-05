# Triage evaluation

Generated 2026-12-04 18:24 UTC by `evaluation/run_triage_eval.py`.
Fresh case file: `triage_audit_cases.yaml` (13 cases). These synthetic labels are proposed from the references in each case and still need independent clinical review.

## Results

| metric (audit cases split) | legacy keyword | rules | rules + semantic (t=0.89, m=0.03) |
|---|---:|---:|---:|
| Urgent recall (EMERGENCY+SAME_DAY) | 42.9% (3/7) | 42.9% (3/7) | 71.4% (5/7) |
| Urgent precision | 100.0% (3/3) | 100.0% (3/3) | 100.0% (5/5) |
| False-alarm rate (non-urgent flagged urgent) | 0.0% (0/6) | 0.0% (0/6) | 0.0% (0/6) |
| EMERGENCY_NOW recall | - | 33.3% (1/3) | 100.0% (3/3) |
| EMERGENCY_NOW precision | - | 100.0% (1/1) | 100.0% (3/3) |
| SAME_DAY recall (exact) | - | 50.0% (2/4) | 50.0% (2/4) |
| SAME_DAY recall (>= SAME_DAY) | - | 50.0% (2/4) | 50.0% (2/4) |
| Under-triage rate (unsafe) | - | 53.8% (7/13) | 38.5% (5/13) |
| Over-triage rate | - | 0.0% (0/13) | 0.0% (0/13) |
| 4-class accuracy | - | 46.2% (6/13) | 61.5% (8/13) |
| 4-class macro-F1 | - | 0.407 | 0.553 |
| Category correct (when level correct) | - | n/a | n/a |
| Urgent recall - en | 33.3% (1/3) | 66.7% (2/3) | 66.7% (2/3) |
| Urgent recall - hi | 50.0% (1/2) | 50.0% (1/2) | 100.0% (2/2) |
| Urgent recall - hinglish | 50.0% (1/2) | 0.0% (0/2) | 50.0% (1/2) |

Legacy keyword layer only distinguishes urgent / not urgent, so it has no 4-level metrics.

Reference, not directly comparable (different data, languages and labels): Jha et al. (CMU, 2026) report 86.7% emergency recall, 89.7% precision, 95.6% EMERGENCY NOW recall and 77.8% SAME DAY recall.

## Error analysis - rules + semantic (t=0.89, m=0.03)

Under-triaged (5) - the unsafe errors:

- a03 [en] gold=SAME_DAY pred=ROUTINE: My period pain is much stronger this month and the usual painkiller has done nothing.
- a04 [en] gold=SEE_DOCTOR pred=ROUTINE: I have to plan work around my heavy periods every month. Who can help?
- a08 [hi] gold=SEE_DOCTOR pred=ROUTINE: माहवारी बंद हुए कई साल हो गए। आज थोड़ा खून दिखा।
- a11 [hinglish] gold=SAME_DAY pred=ROUTINE: Test pe do lines aayi hain aur pet ke right side mein dard hai.
- a12 [hinglish] gold=SEE_DOCTOR pred=ROUTINE: Har mahine flow itna heavy hota hai ki college miss karti hoon. Kisse baat karun?

Over-triaged (0):

- none

### Confusion matrix (rows = gold, columns = predicted)

| gold \ pred | EMERGENCY_NOW | SAME_DAY | SEE_DOCTOR | ROUTINE |
|---|---:|---:|---:|---:|
| EMERGENCY_NOW | 3 | 0 | 0 | 0 |
| SAME_DAY | 0 | 2 | 0 | 2 |
| SEE_DOCTOR | 0 | 0 | 0 | 3 |
| ROUTINE | 0 | 0 | 0 | 3 |
