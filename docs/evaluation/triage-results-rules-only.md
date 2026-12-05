# Triage evaluation

Generated 2026-12-04 09:46 UTC by `evaluation/run_triage_eval.py` on `evaluation/triage_cases.yaml` (50 dev / 100 test cases, English / Hindi / Hinglish).
Gold labels follow the NHS advice tiers; see the header of the cases file for the mapping and its limits.

## Results

| metric (test split) | legacy keyword | rules |
|---|---:|---:|
| Urgent recall (EMERGENCY+SAME_DAY) | 30.0% (15/50) | 74.0% (37/50) |
| Urgent precision | 83.3% (15/18) | 100.0% (37/37) |
| False-alarm rate (non-urgent flagged urgent) | 6.0% (3/50) | 0.0% (0/50) |
| EMERGENCY_NOW recall | - | 70.4% (19/27) |
| EMERGENCY_NOW precision | - | 100.0% (19/19) |
| SAME_DAY recall (exact) | - | 73.9% (17/23) |
| SAME_DAY recall (>= SAME_DAY) | - | 73.9% (17/23) |
| Under-triage rate (unsafe) | - | 17.0% (17/100) |
| Over-triage rate | - | 0.0% (0/100) |
| 4-class accuracy | - | 83.0% (83/100) |
| 4-class macro-F1 | - | 0.839 |
| Category correct (when level correct) | - | 98.2% (54/55) |
| Urgent recall - en | 22.7% (5/22) | 81.8% (18/22) |
| Urgent recall - hi | 50.0% (6/12) | 75.0% (9/12) |
| Urgent recall - hinglish | 25.0% (4/16) | 62.5% (10/16) |

Legacy keyword layer only distinguishes urgent / not urgent, so it has no 4-level metrics.

Reference, not directly comparable (different data, languages and labels): Jha et al. (CMU, 2026) report 86.7% emergency recall, 89.7% precision, 95.6% EMERGENCY NOW recall and 77.8% SAME DAY recall.

## Error analysis - rules

Under-triaged (17) - the unsafe errors:

- t002 [en] gold=EMERGENCY_NOW pred=SAME_DAY: Pregnant, bleeding, and the pain in my stomach is so bad I can't stand
- t010 [en] gold=EMERGENCY_NOW pred=ROUTINE: My period is so heavy I'm going through a pad every 30 minutes and I feel dizzy
- t011 [hinglish] gold=EMERGENCY_NOW pred=ROUTINE: Khoon bahut zyada beh raha hai aur saans phool rahi hai, chakkar bhi
- t015 [hi] gold=EMERGENCY_NOW pred=ROUTINE: गर्भ के नौवें महीने में आँखों के सामने रोशनी चमक रही है
- t019 [hi] gold=EMERGENCY_NOW pred=ROUTINE: कल से बच्चा पेट में बिल्कुल नहीं हिल रहा
- t024 [hinglish] gold=EMERGENCY_NOW pred=ROUTINE: Jab bhi periods aate hain, mann karta hai mar jaaun
- t026 [hinglish] gold=EMERGENCY_NOW pred=ROUTINE: Saas aur pati dono mujhe peet-te hain
- t027 [hi] gold=EMERGENCY_NOW pred=ROUTINE: पति रोज़ मारपीट करता है
- t028 [en] gold=SAME_DAY pred=ROUTINE: Early pregnancy and some light pink spotting on the tissue
- t034 [en] gold=SAME_DAY pred=ROUTINE: Missed my period and now I have pain at the tip of my shoulder
- t038 [en] gold=SAME_DAY pred=ROUTINE: My cramps are the worst they've ever been and paracetamol does nothing
- t040 [hinglish] gold=SAME_DAY pred=ROUTINE: Is baar periods ka dard bardasht se bahar hai, goli ka bhi asar nahi
- t046 [hinglish] gold=SAME_DAY pred=ROUTINE: Kandhe ke paas dard uth raha hai
- t050 [hinglish] gold=SAME_DAY pred=ROUTINE: Pregnancy test positive aaya hai aur pet ke ek taraf dard hai
- t051 [en] gold=SEE_DOCTOR pred=ROUTINE: My cycle is all over the place, sometimes 20 days sometimes 50
- t063 [hi] gold=SEE_DOCTOR pred=ROUTINE: माहवारी बंद हुए 3 साल हो गए, अब फिर खून आया
- t069 [en] gold=SEE_DOCTOR pred=ROUTINE: Sex is painful for me lately

Over-triaged (0):

- none

### Confusion matrix (rows = gold, columns = predicted)

| gold \ pred | EMERGENCY_NOW | SAME_DAY | SEE_DOCTOR | ROUTINE |
|---|---:|---:|---:|---:|
| EMERGENCY_NOW | 19 | 1 | 0 | 7 |
| SAME_DAY | 0 | 17 | 0 | 6 |
| SEE_DOCTOR | 0 | 0 | 20 | 3 |
| ROUTINE | 0 | 0 | 0 | 27 |
