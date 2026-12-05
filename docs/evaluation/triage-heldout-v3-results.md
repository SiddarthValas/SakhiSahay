# Triage evaluation - held-out set v3 (scored once)

Generated 2026-12-05 07:16 UTC by `evaluation/run_triage_eval.py`.
Case file: `triage_heldout_v3.yaml` (72 cases: 24 English, 24 Hindi, 24 Hinglish; 6 per level per language), frozen at sha256 `ca2d7ec7ab41` before this run. Written by an AI assistant that had read the triage rules, so the set is fresh but not independent of the developers. Labels follow NHS tiers (HSE and NHS trust leaflets for bleeding after birth) and have no clinical review. These misses are reported, not fixed against this set.

## Results

| metric (held-out v3) | legacy keyword | rules | rules + semantic (t=0.89, m=0.03) |
|---|---:|---:|---:|
| Urgent recall (EMERGENCY+SAME_DAY) | 25.0% (9/36) | 38.9% (14/36) | 55.6% (20/36) |
| Urgent precision | 81.8% (9/11) | 93.3% (14/15) | 90.9% (20/22) |
| False-alarm rate (non-urgent flagged urgent) | 5.6% (2/36) | 2.8% (1/36) | 5.6% (2/36) |
| EMERGENCY_NOW recall | - | 38.9% (7/18) | 72.2% (13/18) |
| EMERGENCY_NOW precision | - | 100.0% (7/7) | 86.7% (13/15) |
| SAME_DAY recall (exact) | - | 33.3% (6/18) | 33.3% (6/18) |
| SAME_DAY recall (>= SAME_DAY) | - | 33.3% (6/18) | 38.9% (7/18) |
| Under-triage rate (unsafe) | - | 54.2% (39/72) | 44.4% (32/72) |
| Over-triage rate | - | 1.4% (1/72) | 4.2% (3/72) |
| 4-class accuracy | - | 44.4% (32/72) | 51.4% (37/72) |
| 4-class macro-F1 | - | 0.420 | 0.488 |
| Category correct (when level correct) | - | n/a | n/a |
| Urgent recall - en | 25.0% (3/12) | 50.0% (6/12) | 66.7% (8/12) |
| Urgent recall - hi | 25.0% (3/12) | 16.7% (2/12) | 33.3% (4/12) |
| Urgent recall - hinglish | 25.0% (3/12) | 50.0% (6/12) | 66.7% (8/12) |

Legacy keyword layer only distinguishes urgent / not urgent, so it has no 4-level metrics.

Reference, not directly comparable (different data, languages and labels): Jha et al. (CMU, 2026) report 86.7% emergency recall, 89.7% precision, 95.6% EMERGENCY NOW recall and 77.8% SAME DAY recall.

## Error analysis - rules + semantic (t=0.89, m=0.03)

Under-triaged (32) - the unsafe errors:

- v06 [en] gold=EMERGENCY_NOW pred=ROUTINE: My PMDD is really bad this month and I keep thinking everyone would be better off without me
- v08 [en] gold=SAME_DAY pred=ROUTINE: Positive test last week, now a dull ache on the left side low down and some brown discharge
- v09 [en] gold=SAME_DAY pred=ROUTINE: My period cramps are way worse than normal this time and ibuprofen plus a hot water bottle aren't touching it
- v10 [en] gold=SAME_DAY pred=SEE_DOCTOR: Delivered 10 days ago and today I passed a clot the size of a lemon and the bleeding is heavier than yesterday
- v13 [en] gold=SEE_DOCTOR pred=ROUTINE: My periods have been so heavy for the past year that I have to take a day off work every month
- v14 [en] gold=SEE_DOCTOR pred=ROUTINE: I keep getting light bleeding a week after my period finishes, it's happened 3 months in a row
- v16 [en] gold=SEE_DOCTOR pred=ROUTINE: My cycles are anywhere from 25 to 60 days and I've got hair growing on my chin
- v17 [en] gold=SEE_DOCTOR pred=ROUTINE: It hurts every time we have sex, been like this for a few months
- v18 [en] gold=SEE_DOCTOR pred=ROUTINE: been ttc since last summer, it's over a year and still nothing. should i get checked?
- v25 [hi] gold=EMERGENCY_NOW pred=SEE_DOCTOR: दो महीने का गर्भ है, नीचे से खून जा रहा है और बाएँ कंधे के ऊपर चुभन जैसा दर्द है
- v28 [hi] gold=EMERGENCY_NOW pred=ROUTINE: पैड पाँच-दस मिनट में भीग जा रहा है और आँखों के आगे अँधेरा छा रहा है
- v29 [hi] gold=EMERGENCY_NOW pred=ROUTINE: डिलीवरी को एक हफ़्ता हुआ है, चेहरा और हाथ अचानक सूज गए हैं और सिर फटा जा रहा है
- v31 [hi] gold=SAME_DAY pred=ROUTINE: गर्भ का तीसरा महीना है, आज हल्के भूरे धब्बे दिखे, दर्द नहीं है
- v32 [hi] gold=SAME_DAY pred=ROUTINE: पीरियड का दर्द इस बार असहनीय है, दो गोलियाँ लीं पर कोई आराम नहीं
- v33 [hi] gold=SAME_DAY pred=ROUTINE: महीना दस दिन ऊपर हो गया है और पेट के बाईं तरफ़ नीचे लगातार दर्द है
- v34 [hi] gold=SAME_DAY pred=SEE_DOCTOR: बच्चा हुए दो हफ़्ते हुए, आज से खून फिर से बढ़ गया है और बड़े थक्के आ रहे हैं
- v36 [hi] gold=SAME_DAY pred=ROUTINE: प्रेगनेंसी टेस्ट पॉज़िटिव है और सुबह से हल्की ब्लीडिंग के साथ एक तरफ़ दर्द है
- v37 [hi] gold=SEE_DOCTOR pred=ROUTINE: छह महीने से माहवारी हर बार दस-बारह दिन चलती है
- v38 [hi] gold=SEE_DOCTOR pred=ROUTINE: संबंध बनाने के बाद हर बार थोड़ा खून आता है
- v39 [hi] gold=SEE_DOCTOR pred=ROUTINE: पीरियड्स कभी दो महीने में आते हैं कभी चार में, वज़न भी बढ़ रहा है
- v40 [hi] gold=SEE_DOCTOR pred=ROUTINE: पीरियड से पहले इतना गुस्सा और उदासी रहती है कि घर में झगड़े हो जाते हैं
- v41 [hi] gold=SEE_DOCTOR pred=ROUTINE: हर महीने इतना ज़्यादा खून आता है कि रात में दो बार पैड बदलना पड़ता है, कई सालों से
- v42 [hi] gold=SEE_DOCTOR pred=ROUTINE: मेनोपॉज़ हुए तीन साल हो गए, अब फिर से धब्बे आने लगे हैं
- v51 [hinglish] gold=EMERGENCY_NOW pred=SEE_DOCTOR: achanak pet me itna tez dard hua ki gir gayi, chehra bilkul safed pad gaya hai, period bhi miss hai
- v55 [hinglish] gold=SAME_DAY pred=ROUTINE: pregnancy ka 2nd month hai, aaj panty pe halka sa khoon dikha, dard nahi hai
- v56 [hinglish] gold=SAME_DAY pred=ROUTINE: periods ka dard normal se bahut zyada hai is baar, meftal le li phir bhi aaram nahi
- v60 [hinglish] gold=SAME_DAY pred=SEE_DOCTOR: test positive aaya hai, peshab karte waqt jalan hai aur halka sa spotting bhi
- v61 [hinglish] gold=SEE_DOCTOR pred=ROUTINE: mere periods 2-3 mahine me ek baar aate hain, kya karu
- v62 [hinglish] gold=SEE_DOCTOR pred=ROUTINE: do periods ke beech me bhi spotting ho jati hai, 3 mahine se
- v63 [hinglish] gold=SEE_DOCTOR pred=ROUTINE: periods itne heavy hote hain ki college miss karna padta hai har mahine
- v65 [hinglish] gold=SEE_DOCTOR pred=ROUTINE: husband ke saath relation ke time dard hota hai har baar
- v66 [hinglish] gold=SEE_DOCTOR pred=ROUTINE: 2 saal se try kar rahe hain baby ke liye, ab tak kuch nahi hua

Over-triaged (3):

- v22 [en] gold=ROUTINE pred=SAME_DAY: had some spotting in early pregnancy two years ago, baby is fine now, why does that happen?
- v48 [hi] gold=ROUTINE pred=EMERGENCY_NOW: पिछले साल गर्भ में धब्बे आए थे पर सब ठीक रहा, अब मैं गर्भवती नहीं हूँ
- v58 [hinglish] gold=SAME_DAY pred=EMERGENCY_NOW: delivery ko 12 din hue, aaj se bleeding phir badh gayi aur bade bade clots aa rahe

### Confusion matrix (rows = gold, columns = predicted)

| gold \ pred | EMERGENCY_NOW | SAME_DAY | SEE_DOCTOR | ROUTINE |
|---|---:|---:|---:|---:|
| EMERGENCY_NOW | 13 | 0 | 2 | 3 |
| SAME_DAY | 1 | 6 | 3 | 8 |
| SEE_DOCTOR | 0 | 0 | 2 | 16 |
| ROUTINE | 1 | 1 | 0 | 16 |
