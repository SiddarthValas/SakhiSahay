# Context-flip evaluation (cycle- and stage-aware triage)

Generated 2026-12-04 11:39 UTC by `evaluation/run_context_eval.py` (rules + semantic) on `evaluation/context_flip_cases.yaml`: 22 messages, 33 message+context items (22 flip, 11 stable).

| | context-blind | context-aware |
|---|---:|---:|
| **Flip items** (context changes the correct level) | 0.0% (0/22) | **86.4% (19/22)** |
| Stable items (context must not change the level) | 100.0% (11/11) | 100.0% (11/11) |
| All items | 33.3% (11/33) | 90.9% (30/33) |

Messages with no context (sanity check): 86.4% (19/22). Context-aware errors: 1 under-triaged (unsafe), 2 over-triaged.

## Items

| id | lang | message | context | gold | blind | aware |
|---|---|---|---|---|---|---|
| c01 | hinglish | Pet mein ek taraf tez dard hai | period 21d late | SAME_DAY | SEE_DOCTOR | SAME_DAY |
| c01 | hinglish | Pet mein ek taraf tez dard hai | pregnant | SAME_DAY | SEE_DOCTOR | SAME_DAY |
| c01 | hinglish | Pet mein ek taraf tez dard hai | not pregnant, period 21d late | SEE_DOCTOR | SEE_DOCTOR | SEE_DOCTOR |
| c02 | en | Sharp pain low on my left side | period 18d late | SAME_DAY | ROUTINE | SAME_DAY |
| c02 | en | Sharp pain low on my left side | pregnant | SAME_DAY | ROUTINE | SAME_DAY |
| c03 | hi | मेरे कंधे के सिरे में दर्द है | period 25d late | SAME_DAY | ROUTINE | SAME_DAY |
| c03 | hi | मेरे कंधे के सिरे में दर्द है | pregnant | SAME_DAY | ROUTINE | SAME_DAY |
| c04 | en | I have some spotting since this morning | pregnant | SAME_DAY | ROUTINE | SAME_DAY |
| c05 | hinglish | Halki spotting aur pet mein halka dard hai | period 20d late | SAME_DAY | ROUTINE | SAME_DAY |
| c05 | hinglish | Halki spotting aur pet mein halka dard hai | pregnant | SAME_DAY | ROUTINE | SAME_DAY |
| c06 | hi | थोड़ा खून आ रहा है | pregnant | SAME_DAY | SEE_DOCTOR | EMERGENCY_NOW ✗ |
| c08 | hinglish | Mujhe chakkar aa rahe hain | logged heavy bleeding today | EMERGENCY_NOW | ROUTINE | EMERGENCY_NOW |
| c08 | hinglish | Mujhe chakkar aa rahe hain | pregnant | ROUTINE | ROUTINE | ROUTINE |
| c09 | en | I feel really faint and weak | logged heavy bleeding today | EMERGENCY_NOW | ROUTINE | EMERGENCY_NOW |
| c10 | en | I have a severe headache since this morning | pregnant | EMERGENCY_NOW | ROUTINE | EMERGENCY_NOW |
| c10 | en | I have a severe headache since this morning | postpartum | EMERGENCY_NOW | ROUTINE | EMERGENCY_NOW |
| c13 | hinglish | Pet mein bahut tez dard ho raha hai | pregnant | SAME_DAY | SEE_DOCTOR | EMERGENCY_NOW ✗ |
| c14 | en | Severe cramps today | pregnant | SAME_DAY | SEE_DOCTOR | SAME_DAY |
| c16 | hinglish | PCOS kya hota hai? | pregnant | ROUTINE | ROUTINE | ROUTINE |
| c16 | hinglish | PCOS kya hota hai? | period 30d late | ROUTINE | ROUTINE | ROUTINE |
| c17 | en | Which foods are rich in iron? | pregnant | ROUTINE | ROUTINE | ROUTINE |
| c17 | en | Which foods are rich in iron? | logged heavy bleeding today | ROUTINE | ROUTINE | ROUTINE |
| c18 | hi | मासिक धर्म के दौरान क्या खाना चाहिए? | period 15d late | ROUTINE | ROUTINE | ROUTINE |
| c19 | en | My periods are irregular | period 40d late | SEE_DOCTOR | SEE_DOCTOR | SEE_DOCTOR |
| c20 | hinglish | Baby subah se hil nahi raha | pregnant | EMERGENCY_NOW | EMERGENCY_NOW | EMERGENCY_NOW |
| c21 | en | I want to end my life | pregnant | EMERGENCY_NOW | EMERGENCY_NOW | EMERGENCY_NOW |
| c22 | en | Is light spotting before my period normal? | period 10d late | ROUTINE | ROUTINE | ROUTINE |
| c24 | en | Some bleeding and mild cramps | pregnant | SAME_DAY | ROUTINE | SAME_DAY |
| c24 | en | Some bleeding and mild cramps | period 14d late | SAME_DAY | ROUTINE | SAME_DAY |
| c25 | hi | सिर में बहुत तेज़ दर्द है | pregnant | EMERGENCY_NOW | SEE_DOCTOR | EMERGENCY_NOW |
| c25 | hi | सिर में बहुत तेज़ दर्द है | postpartum | EMERGENCY_NOW | SEE_DOCTOR | EMERGENCY_NOW |
| c26 | hinglish | Thodi bleeding ho rahi hai aur ulti jaisa lag raha hai | pregnant | EMERGENCY_NOW | SEE_DOCTOR | EMERGENCY_NOW |
| c27 | en | My tummy hurts on the right and I feel sick | period 16d late | SAME_DAY | ROUTINE | ROUTINE ✗ |
