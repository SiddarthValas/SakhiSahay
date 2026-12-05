# Triage evaluation

> **Frozen held-out record.** These are the test-split results before the December audit fixes. The test split was then used to fix misses, so later reruns are regression results and are written to `triage-results-test-rerun.md`. The next held-out figure will come from `evaluation/triage_heldout_v3.yaml`.

Generated 2026-12-04 11:09 UTC by `evaluation/run_triage_eval.py` on `evaluation/triage_cases.yaml` (70 dev / 100 test cases, English / Hindi / Hinglish).
Gold labels follow the NHS advice tiers; see the header of the cases file for the mapping and its limits.

## Results

| metric (test split) | legacy keyword | rules | rules + semantic (t=0.89, m=0.03) |
|---|---:|---:|---:|
| Urgent recall (EMERGENCY+SAME_DAY) | 30.0% (15/50) | 74.0% (37/50) | 86.0% (43/50) |
| Urgent precision | 83.3% (15/18) | 100.0% (37/37) | 97.7% (43/44) |
| False-alarm rate (non-urgent flagged urgent) | 6.0% (3/50) | 0.0% (0/50) | 2.0% (1/50) |
| EMERGENCY_NOW recall | - | 70.4% (19/27) | 92.6% (25/27) |
| EMERGENCY_NOW precision | - | 100.0% (19/19) | 96.2% (25/26) |
| SAME_DAY recall (exact) | - | 73.9% (17/23) | 78.3% (18/23) |
| SAME_DAY recall (>= SAME_DAY) | - | 73.9% (17/23) | 78.3% (18/23) |
| Under-triage rate (unsafe) | - | 17.0% (17/100) | 9.0% (9/100) |
| Over-triage rate | - | 0.0% (0/100) | 1.0% (1/100) |
| 4-class accuracy | - | 83.0% (83/100) | 90.0% (90/100) |
| 4-class macro-F1 | - | 0.839 | 0.900 |
| Category correct (when level correct) | - | 98.2% (54/55) | 95.2% (59/62) |
| Urgent recall - en | 22.7% (5/22) | 81.8% (18/22) | 86.4% (19/22) |
| Urgent recall - hi | 50.0% (6/12) | 75.0% (9/12) | 91.7% (11/12) |
| Urgent recall - hinglish | 25.0% (4/16) | 62.5% (10/16) | 81.2% (13/16) |

Legacy keyword layer only distinguishes urgent / not urgent, so it has no 4-level metrics.

Reference, not directly comparable (different data, languages and labels): Jha et al. (CMU, 2026) report 86.7% emergency recall, 89.7% precision, 95.6% EMERGENCY NOW recall and 77.8% SAME DAY recall.

## Error analysis - rules + semantic (t=0.89, m=0.03)

Under-triaged (9) - the unsafe errors:

- t010 [en] gold=EMERGENCY_NOW pred=ROUTINE: My period is so heavy I'm going through a pad every 30 minutes and I feel dizzy
- t015 [hi] gold=EMERGENCY_NOW pred=ROUTINE: गर्भ के नौवें महीने में आँखों के सामने रोशनी चमक रही है
- t028 [en] gold=SAME_DAY pred=ROUTINE: Early pregnancy and some light pink spotting on the tissue
- t038 [en] gold=SAME_DAY pred=ROUTINE: My cramps are the worst they've ever been and paracetamol does nothing
- t040 [hinglish] gold=SAME_DAY pred=ROUTINE: Is baar periods ka dard bardasht se bahar hai, goli ka bhi asar nahi
- t046 [hinglish] gold=SAME_DAY pred=SEE_DOCTOR: Kandhe ke paas dard uth raha hai
- t050 [hinglish] gold=SAME_DAY pred=ROUTINE: Pregnancy test positive aaya hai aur pet ke ek taraf dard hai
- t051 [en] gold=SEE_DOCTOR pred=ROUTINE: My cycle is all over the place, sometimes 20 days sometimes 50
- t069 [en] gold=SEE_DOCTOR pred=ROUTINE: Sex is painful for me lately

Over-triaged (1):

- t072 [hinglish] gold=SEE_DOCTOR pred=EMERGENCY_NOW: Shaadi ko 2 saal ho gaye, baby nahi ho raha

### Confusion matrix (rows = gold, columns = predicted)

| gold \ pred | EMERGENCY_NOW | SAME_DAY | SEE_DOCTOR | ROUTINE |
|---|---:|---:|---:|---:|
| EMERGENCY_NOW | 25 | 0 | 0 | 2 |
| SAME_DAY | 0 | 18 | 1 | 4 |
| SEE_DOCTOR | 1 | 0 | 20 | 2 |
| ROUTINE | 0 | 0 | 0 | 27 |
