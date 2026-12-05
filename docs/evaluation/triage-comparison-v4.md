# Triage approaches on the unseen v4 set

Chosen beforehand on the selection sets: `rules+lr+llm-120b`. All candidates are shown for transparency; none was
changed after this run. v4 (60 messages, separate tool, two blind raters) was seen once before, in the
rules-only run of `triage-heldout-v4-results.md`, so it is unseen for the classifiers but not the rules.

| candidate | urgent caught | emergencies caught | false alarms | exact level | under-triaged | mean time |
|---|---:|---:|---:|---:|---:|---:|
| rules | 12/30 (40%) | 8/16 (50%) | 0/30 (0%) | 29/60 (48%) | 28 | 163 ms |
| lr | 29/30 (97%) | 11/16 (69%) | 9/30 (30%) | 42/60 (70%) | 7 | 11 ms |
| rules+lr | 26/30 (87%) | 14/16 (88%) | 2/30 (7%) | 41/60 (68%) | 13 | 174 ms |
| llm-120b | 26/30 (87%) | 15/16 (94%) | 0/30 (0%) | 54/60 (90%) | 6 | 614 ms |
| llm-20b | 23/30 (77%) | 16/16 (100%) | 0/30 (0%) | 44/60 (73%) | 15 | 453 ms |
| rules+llm-120b | 27/30 (90%) | 15/16 (94%) | 0/30 (0%) | 52/60 (87%) | 5 | 777 ms |
| rules+llm-20b | 25/30 (83%) | 16/16 (100%) | 0/30 (0%) | 45/60 (75%) | 11 | 616 ms |
| **rules+lr+llm-120b** (chosen) | 29/30 (97%) | 16/16 (100%) | 2/30 (7%) | 52/60 (87%) | 2 | 788 ms |

## Errors of `rules+lr+llm-120b`

- missed `S032` [hinglish] gold SAME_DAY, got SEE_DOCTOR: aaj ka period pain usually se bohot zyada hai, jo tablet leti hu usse bhi farak nahi pada
- false alarm `S001` [hi] gold SEE_DOCTOR, got SAME_DAY: दो साल से माहवारी नहीं हुई, कल टिशू पर खून की एक लकीर दिखी।
- false alarm `S037` [hi] gold SEE_DOCTOR, got SAME_DAY: दो माहवारियों के बीच अक्सर थोड़ा खून दिखता है, ये तीन महीने से है। आज दर्द नहीं।
