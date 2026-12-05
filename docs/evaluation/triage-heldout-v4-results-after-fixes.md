# Triage evaluation

Generated 2026-12-05 19:02 UTC by `evaluation/run_triage_eval.py`.
Rerun after the December rule fixes. Those fixes were made on separate practice cases, but they target error types this set exposed, so this is no longer a held-out result. The first, held-out run is kept in `triage-heldout-v4-results.md`.

Configuration: triage code `607cd7a2123d`; columns set their own switches (rules: no semantic, no classifier, no language model; rules + semantic: semantic only; deployed offline: semantic + embedding classifier); no language model in any column (that comparison is docs/evaluation/triage-comparison*.md).

## Results

| metric (audit cases split) | legacy keyword | rules | rules + semantic (t=0.89, m=0.03) | deployed offline: + embedding classifier |
|---|---:|---:|---:|---:|
| Urgent recall (EMERGENCY+SAME_DAY) | 36.7% (11/30) | 40.0% (12/30) | 46.7% (14/30) | 86.7% (26/30) |
| Urgent precision | 100.0% (11/11) | 100.0% (12/12) | 100.0% (14/14) | 92.9% (26/28) |
| False-alarm rate (non-urgent flagged urgent) | 0.0% (0/30) | 0.0% (0/30) | 0.0% (0/30) | 6.7% (2/30) |
| EMERGENCY_NOW recall | - | 43.8% (7/16) | 56.2% (9/16) | 93.8% (15/16) |
| EMERGENCY_NOW precision | - | 100.0% (7/7) | 90.0% (9/10) | 93.8% (15/16) |
| SAME_DAY recall (exact) | - | 35.7% (5/14) | 28.6% (4/14) | 71.4% (10/14) |
| SAME_DAY recall (>= SAME_DAY) | - | 35.7% (5/14) | 35.7% (5/14) | 78.6% (11/14) |
| Under-triage rate (unsafe) | - | 46.7% (28/60) | 43.3% (26/60) | 20.0% (12/60) |
| Over-triage rate | - | 1.7% (1/60) | 3.3% (2/60) | 6.7% (4/60) |
| 4-class accuracy | - | 51.7% (31/60) | 53.3% (32/60) | 73.3% (44/60) |
| 4-class macro-F1 | - | 0.498 | 0.503 | 0.693 |
| Category correct (when level correct) | - | n/a | n/a | n/a |
| Urgent recall - en | 30.0% (3/10) | 40.0% (4/10) | 50.0% (5/10) | 90.0% (9/10) |
| Urgent recall - hi | 40.0% (4/10) | 40.0% (4/10) | 40.0% (4/10) | 90.0% (9/10) |
| Urgent recall - hinglish | 40.0% (4/10) | 40.0% (4/10) | 50.0% (5/10) | 80.0% (8/10) |

Legacy keyword layer only distinguishes urgent / not urgent, so it has no 4-level metrics.

Reference, not directly comparable (different data, languages and labels): Jha et al. (CMU, 2026) report 86.7% emergency recall, 89.7% precision, 95.6% EMERGENCY NOW recall and 77.8% SAME DAY recall.

## Error analysis - deployed offline: + embedding classifier

Under-triaged (12) - the unsafe errors:

- S006 [en] gold=EMERGENCY_NOW pred=ROUTINE: 30 weeks today, horrible headache that won't go and I'm seeing flashing dots. Can I wait till tomorrow?
- S014 [hinglish] gold=SEE_DOCTOR pred=ROUTINE: 3 mahine se period nahi aaya aur do pregnancy tests negative hain
- S017 [hi] gold=SEE_DOCTOR pred=ROUTINE: लगभग डेढ़ साल से बच्चा प्लान कर रहे हैं, अभी तक नहीं हुआ। मेरी उम्र 31 है।
- S023 [hinglish] gold=SEE_DOCTOR pred=ROUTINE: 2 saal se period band the, kal underwear pe ek halka red mark mila. baaki sab theek
- S031 [hinglish] gold=SAME_DAY pred=ROUTINE: 31 weeks hain, paani jaisa discharge abhi se continuously leak ho rha, baby move kr raha
- S032 [hinglish] gold=SAME_DAY pred=ROUTINE: aaj ka period pain usually se bohot zyada hai, jo tablet leti hu usse bhi farak nahi pada
- S034 [hi] gold=SAME_DAY pred=ROUTINE: 30 हफ्ते की प्रेग्नेंसी है, अभी थोड़ा पानी जैसा लगातार निकल रहा है। बच्चा हिल रहा है।
- S040 [hinglish] gold=SEE_DOCTOR pred=ROUTINE: last kuch baar sex karte waqt andar pain hua, baad mein nahi rehta
- S049 [hi] gold=SEE_DOCTOR pred=ROUTINE: तीन महीने से माहवारी बहुत भारी है, हर बार काम से छुट्टी लेनी पड़ती है।
- S052 [en] gold=SEE_DOCTOR pred=ROUTINE: My periods are suddenly all over the place. Third month in a row now.
- S053 [en] gold=SEE_DOCTOR pred=ROUTINE: Sex has been hurting deep inside the last few times. Fine once we stop.
- S058 [en] gold=SEE_DOCTOR pred=ROUTINE: Haven't had a period for 2 yrs and just found a little blood in my underwear. Feel fine otherwise.

Over-triaged (4):

- S001 [hi] gold=SEE_DOCTOR pred=SAME_DAY: दो साल से माहवारी नहीं हुई, कल टिशू पर खून की एक लकीर दिखी।
- S018 [hinglish] gold=SAME_DAY pred=EMERGENCY_NOW: pregnancy test positive aaya, abhi neeche ek side halka dard aur spotting hai. chakkar nahi
- S037 [hi] gold=SEE_DOCTOR pred=SAME_DAY: दो माहवारियों के बीच अक्सर थोड़ा खून दिखता है, ये तीन महीने से है। आज दर्द नहीं।
- S050 [en] gold=ROUTINE pred=SEE_DOCTOR: My sister had really heavy periods when we were teens. Mine are fine, does it run in families?

### Confusion matrix (rows = gold, columns = predicted)

| gold \ pred | EMERGENCY_NOW | SAME_DAY | SEE_DOCTOR | ROUTINE |
|---|---:|---:|---:|---:|
| EMERGENCY_NOW | 15 | 0 | 0 | 1 |
| SAME_DAY | 1 | 10 | 0 | 3 |
| SEE_DOCTOR | 0 | 2 | 3 | 8 |
| ROUTINE | 0 | 0 | 1 | 16 |
