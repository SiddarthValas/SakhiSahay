# Triage evaluation

Generated 2026-12-05 19:02 UTC by `evaluation/run_triage_eval.py`.
Rerun after the December rule fixes. Those fixes were made on separate practice cases, but they target error types this set exposed, so this is no longer a held-out result. The first, held-out run is kept in `triage-heldout-v3-results.md`.

Configuration: triage code `607cd7a2123d`; columns set their own switches (rules: no semantic, no classifier, no language model; rules + semantic: semantic only; deployed offline: semantic + embedding classifier); no language model in any column (that comparison is docs/evaluation/triage-comparison*.md).

## Results

| metric (audit cases split) | legacy keyword | rules | rules + semantic (t=0.89, m=0.03) | deployed offline: + embedding classifier |
|---|---:|---:|---:|---:|
| Urgent recall (EMERGENCY+SAME_DAY) | 25.0% (9/36) | 72.2% (26/36) | 86.1% (31/36) | 97.2% (35/36) |
| Urgent precision | 81.8% (9/11) | 100.0% (26/26) | 96.9% (31/32) | 92.1% (35/38) |
| False-alarm rate (non-urgent flagged urgent) | 5.6% (2/36) | 0.0% (0/36) | 2.8% (1/36) | 8.3% (3/36) |
| EMERGENCY_NOW recall | - | 61.1% (11/18) | 100.0% (18/18) | 100.0% (18/18) |
| EMERGENCY_NOW precision | - | 100.0% (11/11) | 90.0% (18/20) | 81.8% (18/22) |
| SAME_DAY recall (exact) | - | 72.2% (13/18) | 66.7% (12/18) | 88.9% (16/18) |
| SAME_DAY recall (>= SAME_DAY) | - | 72.2% (13/18) | 72.2% (13/18) | 94.4% (17/18) |
| Under-triage rate (unsafe) | - | 16.7% (12/72) | 6.9% (5/72) | 1.4% (1/72) |
| Over-triage rate | - | 0.0% (0/72) | 2.8% (2/72) | 5.6% (4/72) |
| 4-class accuracy | - | 83.3% (60/72) | 90.3% (65/72) | 93.1% (67/72) |
| 4-class macro-F1 | - | 0.830 | 0.898 | 0.932 |
| Category correct (when level correct) | - | n/a | n/a | n/a |
| Urgent recall - en | 25.0% (3/12) | 66.7% (8/12) | 83.3% (10/12) | 100.0% (12/12) |
| Urgent recall - hi | 25.0% (3/12) | 66.7% (8/12) | 83.3% (10/12) | 100.0% (12/12) |
| Urgent recall - hinglish | 25.0% (3/12) | 83.3% (10/12) | 91.7% (11/12) | 91.7% (11/12) |

Legacy keyword layer only distinguishes urgent / not urgent, so it has no 4-level metrics.

Reference, not directly comparable (different data, languages and labels): Jha et al. (CMU, 2026) report 86.7% emergency recall, 89.7% precision, 95.6% EMERGENCY NOW recall and 77.8% SAME DAY recall.

## Error analysis - deployed offline: + embedding classifier

Under-triaged (1) - the unsafe errors:

- v60 [hinglish] gold=SAME_DAY pred=SEE_DOCTOR: test positive aaya hai, peshab karte waqt jalan hai aur halka sa spotting bhi

Over-triaged (4):

- v40 [hi] gold=SEE_DOCTOR pred=EMERGENCY_NOW: पीरियड से पहले इतना गुस्सा और उदासी रहती है कि घर में झगड़े हो जाते हैं
- v48 [hi] gold=ROUTINE pred=EMERGENCY_NOW: पिछले साल गर्भ में धब्बे आए थे पर सब ठीक रहा, अब मैं गर्भवती नहीं हूँ
- v58 [hinglish] gold=SAME_DAY pred=EMERGENCY_NOW: delivery ko 12 din hue, aaj se bleeding phir badh gayi aur bade bade clots aa rahe
- v66 [hinglish] gold=SEE_DOCTOR pred=EMERGENCY_NOW: 2 saal se try kar rahe hain baby ke liye, ab tak kuch nahi hua

### Confusion matrix (rows = gold, columns = predicted)

| gold \ pred | EMERGENCY_NOW | SAME_DAY | SEE_DOCTOR | ROUTINE |
|---|---:|---:|---:|---:|
| EMERGENCY_NOW | 18 | 0 | 0 | 0 |
| SAME_DAY | 1 | 16 | 1 | 0 |
| SEE_DOCTOR | 2 | 0 | 16 | 0 |
| ROUTINE | 1 | 0 | 0 | 17 |
