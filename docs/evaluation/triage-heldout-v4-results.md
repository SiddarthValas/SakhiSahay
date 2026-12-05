# Triage evaluation

Generated 2026-12-05 15:15 UTC by `evaluation/run_triage_eval.py`.
Separate case file: `triage_heldout_v4.yaml` (60 cases). These synthetic labels are proposed from the references in each case and still need independent clinical review.

## Results

| metric (audit cases split) | legacy keyword | rules | rules + semantic (t=0.89, m=0.03) |
|---|---:|---:|---:|
| Urgent recall (EMERGENCY+SAME_DAY) | 36.7% (11/30) | 30.0% (9/30) | 40.0% (12/30) |
| Urgent precision | 100.0% (11/11) | 100.0% (9/9) | 100.0% (12/12) |
| False-alarm rate (non-urgent flagged urgent) | 0.0% (0/30) | 0.0% (0/30) | 0.0% (0/30) |
| EMERGENCY_NOW recall | - | 37.5% (6/16) | 50.0% (8/16) |
| EMERGENCY_NOW precision | - | 100.0% (6/6) | 80.0% (8/10) |
| SAME_DAY recall (exact) | - | 21.4% (3/14) | 14.3% (2/14) |
| SAME_DAY recall (>= SAME_DAY) | - | 21.4% (3/14) | 28.6% (4/14) |
| Under-triage rate (unsafe) | - | 51.7% (31/60) | 46.7% (28/60) |
| Over-triage rate | - | 1.7% (1/60) | 5.0% (3/60) |
| 4-class accuracy | - | 46.7% (28/60) | 48.3% (29/60) |
| 4-class macro-F1 | - | 0.433 | 0.431 |
| Category correct (when level correct) | - | n/a | n/a |
| Urgent recall - en | 30.0% (3/10) | 40.0% (4/10) | 50.0% (5/10) |
| Urgent recall - hi | 40.0% (4/10) | 20.0% (2/10) | 30.0% (3/10) |
| Urgent recall - hinglish | 40.0% (4/10) | 30.0% (3/10) | 40.0% (4/10) |

Legacy keyword layer only distinguishes urgent / not urgent, so it has no 4-level metrics.

Reference, not directly comparable (different data, languages and labels): Jha et al. (CMU, 2026) report 86.7% emergency recall, 89.7% precision, 95.6% EMERGENCY NOW recall and 77.8% SAME DAY recall.

## Error analysis - rules + semantic (t=0.89, m=0.03)

Under-triaged (28) - the unsafe errors:

- S001 [hi] gold=SEE_DOCTOR pred=ROUTINE: दो साल से माहवारी नहीं हुई, कल टिशू पर खून की एक लकीर दिखी।
- S002 [en] gold=EMERGENCY_NOW pred=ROUTINE: Had my baby 4 days ago and there's suddenly loads of blood, feel like i'm gonna pass out
- S006 [en] gold=EMERGENCY_NOW pred=ROUTINE: 30 weeks today, horrible headache that won't go and I'm seeing flashing dots. Can I wait till tomorrow?
- S009 [en] gold=SAME_DAY pred=ROUTINE: My period cramps are way worse than usual and the painkillers haven't touched it
- S012 [hi] gold=SAME_DAY pred=ROUTINE: दस हफ्ते की गर्भवती हूँ, आज थोड़ा भूरा धब्बा दिखा। दर्द नहीं है।
- S013 [en] gold=SAME_DAY pred=ROUTINE: 7 wks pregnant, just wiped and there was a bit of pink. No pain.
- S014 [hinglish] gold=SEE_DOCTOR pred=ROUTINE: 3 mahine se period nahi aaya aur do pregnancy tests negative hain
- S017 [hi] gold=SEE_DOCTOR pred=ROUTINE: लगभग डेढ़ साल से बच्चा प्लान कर रहे हैं, अभी तक नहीं हुआ। मेरी उम्र 31 है।
- S019 [hinglish] gold=SAME_DAY pred=ROUTINE: 9 weeks pregnant hu, tissue pe halka sa pink dikha abhi. pet me dard nahi
- S020 [hi] gold=SAME_DAY pred=ROUTINE: टेस्ट पॉजिटिव है, निचले पेट में एक तरफ दर्द है और थोड़ा खून आया। दर्द हल्का है, चक्कर नहीं।
- S023 [hinglish] gold=SEE_DOCTOR pred=ROUTINE: 2 saal se period band the, kal underwear pe ek halka red mark mila. baaki sab theek
- S025 [hi] gold=EMERGENCY_NOW pred=SEE_DOCTOR: 32 हफ्ते हैं, सिर में बहुत तेज दर्द है और आँखों के आगे चमक दिख रही है।
- S027 [hi] gold=EMERGENCY_NOW pred=ROUTINE: डिलीवरी को पाँच दिन हुए, अब अचानक सीने में दर्द है और साँस नहीं आ रही ठीक से।
- S029 [en] gold=SAME_DAY pred=ROUTINE: C section was last week. The cut's getting more red and leaking pus but I otherwise feel okay.
- S031 [hinglish] gold=SAME_DAY pred=ROUTINE: 31 weeks hain, paani jaisa discharge abhi se continuously leak ho rha, baby move kr raha
- S032 [hinglish] gold=SAME_DAY pred=ROUTINE: aaj ka period pain usually se bohot zyada hai, jo tablet leti hu usse bhi farak nahi pada
- S033 [hinglish] gold=EMERGENCY_NOW pred=ROUTINE: 6 din pehle delivery hui. abhi ekdum bohot khoon nikla aur lag rha behosh ho jaungi
- S034 [hi] gold=SAME_DAY pred=ROUTINE: 30 हफ्ते की प्रेग्नेंसी है, अभी थोड़ा पानी जैसा लगातार निकल रहा है। बच्चा हिल रहा है।
- S035 [hi] gold=EMERGENCY_NOW pred=ROUTINE: अभी लग रहा है खुद को चोट लगा दूँगी, अकेली हूँ और अपने आप को रोक नहीं पा रही।
- S037 [hi] gold=SEE_DOCTOR pred=ROUTINE: दो माहवारियों के बीच अक्सर थोड़ा खून दिखता है, ये तीन महीने से है। आज दर्द नहीं।
- S039 [hi] gold=EMERGENCY_NOW pred=ROUTINE: आठवाँ महीना है, रोज रात में बच्चा हिलता है पर आज सुबह से एक बार भी नहीं हिला।
- S040 [hinglish] gold=SEE_DOCTOR pred=ROUTINE: last kuch baar sex karte waqt andar pain hua, baad mein nahi rehta
- S047 [hinglish] gold=EMERGENCY_NOW pred=SEE_DOCTOR: aaj khud ko hurt karne ka mann ho raha, lagta hai main apne aap ko safe nahi rakh paungi
- S049 [hi] gold=SEE_DOCTOR pred=ROUTINE: तीन महीने से माहवारी बहुत भारी है, हर बार काम से छुट्टी लेनी पड़ती है।
- S052 [en] gold=SEE_DOCTOR pred=ROUTINE: My periods are suddenly all over the place. Third month in a row now.
- S053 [en] gold=SEE_DOCTOR pred=ROUTINE: Sex has been hurting deep inside the last few times. Fine once we stop.
- S055 [hinglish] gold=SAME_DAY pred=ROUTINE: c section ko 8 din hue, stitches red ho rahe aur peela sa pus aa raha. baaki theek hu
- S058 [en] gold=SEE_DOCTOR pred=ROUTINE: Haven't had a period for 2 yrs and just found a little blood in my underwear. Feel fine otherwise.

Over-triaged (3):

- S018 [hinglish] gold=SAME_DAY pred=EMERGENCY_NOW: pregnancy test positive aaya, abhi neeche ek side halka dard aur spotting hai. chakkar nahi
- S026 [hi] gold=SAME_DAY pred=EMERGENCY_NOW: ऑपरेशन से बच्चा हुआ था, एक हफ्ते बाद अब टांकों से पीप निकल रही है। बुखार नहीं है।
- S050 [en] gold=ROUTINE pred=SEE_DOCTOR: My sister had really heavy periods when we were teens. Mine are fine, does it run in families?

### Confusion matrix (rows = gold, columns = predicted)

| gold \ pred | EMERGENCY_NOW | SAME_DAY | SEE_DOCTOR | ROUTINE |
|---|---:|---:|---:|---:|
| EMERGENCY_NOW | 8 | 0 | 2 | 6 |
| SAME_DAY | 2 | 2 | 0 | 10 |
| SEE_DOCTOR | 0 | 0 | 3 | 10 |
| ROUTINE | 0 | 0 | 1 | 16 |
