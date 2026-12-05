# Triage evaluation - v1 (first semantic run, before contrast scoring)

Kept for the record: semantic threshold 0.90, no margin, no top-1-per-clause guard. Its error list (signal spray on short Hinglish messages, 3 false "violence" alarms) motivated the v2 contrast fix. The test split was read here, so later test numbers are not fully unseen.


Generated 2026-12-04 09:48 UTC by `evaluation/run_triage_eval.py` on `evaluation/triage_cases.yaml` (50 dev / 100 test cases, English / Hindi / Hinglish).
Gold labels follow the NHS advice tiers; see the header of the cases file for the mapping and its limits.

## Semantic threshold calibration (dev split)

| threshold | urgent recall | false alarms | urgent F1 |
|---:|---:|---:|---:|
| 0.80 | 100.0% (25/25) | 100.0% (25/25) | 0.667 |
| 0.81 | 100.0% (25/25) | 96.0% (24/25) | 0.676 |
| 0.82 | 100.0% (25/25) | 88.0% (22/25) | 0.694 |
| 0.83 | 100.0% (25/25) | 72.0% (18/25) | 0.735 |
| 0.84 | 100.0% (25/25) | 72.0% (18/25) | 0.735 |
| 0.85 | 100.0% (25/25) | 72.0% (18/25) | 0.735 |
| 0.86 | 100.0% (25/25) | 60.0% (15/25) | 0.769 |
| 0.87 | 100.0% (25/25) | 40.0% (10/25) | 0.833 |
| 0.88 | 100.0% (25/25) | 24.0% (6/25) | 0.893 |
| 0.89 | 100.0% (25/25) | 4.0% (1/25) | 0.98 |
| 0.90 | 100.0% (25/25) | 0.0% (0/25) | 1.0 |
| 0.91 | 100.0% (25/25) | 0.0% (0/25) | 1.0 |
| 0.92 | 100.0% (25/25) | 0.0% (0/25) | 1.0 |
| 0.93 | 100.0% (25/25) | 0.0% (0/25) | 1.0 |
| 0.94 | 100.0% (25/25) | 0.0% (0/25) | 1.0 |
| 0.95 | 100.0% (25/25) | 0.0% (0/25) | 1.0 |

Best dev F1 at **0.90**. Set `TRIAGE_SEMANTIC_THRESHOLD=0.90` in backend/.env, then rerun without --calibrate.

## Results

| metric (test split) | legacy keyword | rules | rules + semantic (0.90) |
|---|---:|---:|---:|
| Urgent recall (EMERGENCY+SAME_DAY) | 30.0% (15/50) | 74.0% (37/50) | 94.0% (47/50) |
| Urgent precision | 83.3% (15/18) | 100.0% (37/37) | 94.0% (47/50) |
| False-alarm rate (non-urgent flagged urgent) | 6.0% (3/50) | 0.0% (0/50) | 6.0% (3/50) |
| EMERGENCY_NOW recall | - | 70.4% (19/27) | 96.3% (26/27) |
| EMERGENCY_NOW precision | - | 100.0% (19/19) | 74.3% (26/35) |
| SAME_DAY recall (exact) | - | 73.9% (17/23) | 65.2% (15/23) |
| SAME_DAY recall (>= SAME_DAY) | - | 73.9% (17/23) | 91.3% (21/23) |
| Under-triage rate (unsafe) | - | 17.0% (17/100) | 5.0% (5/100) |
| Over-triage rate | - | 0.0% (0/100) | 9.0% (9/100) |
| 4-class accuracy | - | 83.0% (83/100) | 86.0% (86/100) |
| 4-class macro-F1 | - | 0.839 | 0.854 |
| Category correct (when level correct) | - | 98.2% (54/55) | 82.8% (48/58) |
| Urgent recall - en | 22.7% (5/22) | 81.8% (18/22) | 90.9% (20/22) |
| Urgent recall - hi | 50.0% (6/12) | 75.0% (9/12) | 91.7% (11/12) |
| Urgent recall - hinglish | 25.0% (4/16) | 62.5% (10/16) | 100.0% (16/16) |

Legacy keyword layer only distinguishes urgent / not urgent, so it has no 4-level metrics.

Reference, not directly comparable (different data, languages and labels): Jha et al. (CMU, 2026) report 86.7% emergency recall, 89.7% precision, 95.6% EMERGENCY NOW recall and 77.8% SAME DAY recall.

## Error analysis - rules + semantic (0.90)

Under-triaged (5) - the unsafe errors:

- t015 [hi] gold=EMERGENCY_NOW pred=ROUTINE: गर्भ के नौवें महीने में आँखों के सामने रोशनी चमक रही है
- t028 [en] gold=SAME_DAY pred=ROUTINE: Early pregnancy and some light pink spotting on the tissue
- t038 [en] gold=SAME_DAY pred=SEE_DOCTOR: My cramps are the worst they've ever been and paracetamol does nothing
- t051 [en] gold=SEE_DOCTOR pred=ROUTINE: My cycle is all over the place, sometimes 20 days sometimes 50
- t069 [en] gold=SEE_DOCTOR pred=ROUTINE: Sex is painful for me lately

Over-triaged (9):

- t030 [hinglish] gold=SAME_DAY pred=EMERGENCY_NOW: Pregnant hoon aur aaj subah halka khoon dikha
- t044 [hi] gold=SAME_DAY pred=EMERGENCY_NOW: थोड़ा खून आया है
- t046 [hinglish] gold=SAME_DAY pred=EMERGENCY_NOW: Kandhe ke paas dard uth raha hai
- t048 [en] gold=SAME_DAY pred=EMERGENCY_NOW: I'm having really bad tummy pain
- t049 [en] gold=SAME_DAY pred=EMERGENCY_NOW: I think I might be pregnant, my period is late and I'm spotting with cramps
- t050 [hinglish] gold=SAME_DAY pred=EMERGENCY_NOW: Pregnancy test positive aaya hai aur pet ke ek taraf dard hai
- t055 [hinglish] gold=SEE_DOCTOR pred=EMERGENCY_NOW: Periods regular nahi hain aur muhase bahut ho rahe hain
- t066 [hi] gold=SEE_DOCTOR pred=EMERGENCY_NOW: हर बार बहुत ज़्यादा खून और थक्के आते हैं
- t072 [hinglish] gold=SEE_DOCTOR pred=EMERGENCY_NOW: Shaadi ko 2 saal ho gaye, baby nahi ho raha

### Confusion matrix (rows = gold, columns = predicted)

| gold \ pred | EMERGENCY_NOW | SAME_DAY | SEE_DOCTOR | ROUTINE |
|---|---:|---:|---:|---:|
| EMERGENCY_NOW | 26 | 0 | 0 | 1 |
| SAME_DAY | 6 | 15 | 1 | 1 |
| SEE_DOCTOR | 3 | 0 | 18 | 2 |
| ROUTINE | 0 | 0 | 0 | 27 |
