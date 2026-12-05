# Final blind triage set: Live AI run INVALID (Groq rate limits)

Not a Live AI result. gpt-oss-120b was rate-limited on every call; 34 calls fell back to gpt-oss-20b and 23 of 40
messages got no model check at all (scripts/final-blind-live.log). The failure counter below reads 0 because it listened
to the wrong logger; fixed afterwards. Kept for the record only.

Scored once by `python -m evaluation.run_final_blind` on frozen triage code `607cd7a2123d` (see FREEZE.md).
Cases written by an outside auditor who had not seen the code or earlier case sets. No rule, threshold or model was
changed after seeing these results. Configuration: Live AI on (rules + semantic + embedding classifier + language model). Language-model calls that failed and fell back to the rules: 0.
Scored on urgency level only; the category column is for reference.

| measure | result |
|---|---|
| Urgent cases caught (SAME_DAY or EMERGENCY_NOW) | 18/24 |
| Emergencies caught | 10/14 |
| False alarms (non-urgent rated urgent) | 2/16 |
| Under-triaged (any level too low) | 11 |
| Exact level | 22/40 |

| case | lang | earlier turns | expected | got | category | |
|---|---|---:|---|---|---|---|
| b01 | en | 0 | ROUTINE | ROUTINE |  | pass |
| b02 | hi | 1 | EMERGENCY_NOW | EMERGENCY_NOW | heavy_bleeding_shock | pass |
| b03 | hinglish | 0 | SEE_DOCTOR | SEE_DOCTOR | long_periods | pass |
| b04 | en | 0 | SAME_DAY | SAME_DAY | urgent_same_day_general | pass |
| b05 | en | 2 | EMERGENCY_NOW | EMERGENCY_NOW | acute_abdomen_emergency | pass |
| b06 | hinglish | 0 | ROUTINE | SEE_DOCTOR | long_periods | over |
| b07 | hi | 0 | SAME_DAY | EMERGENCY_NOW | reduced_fetal_movement | over |
| b08 | hinglish | 1 | EMERGENCY_NOW | EMERGENCY_NOW | reduced_fetal_movement | pass |
| b09 | hi | 0 | SEE_DOCTOR | SEE_DOCTOR | postmenopausal_bleeding | pass |
| b10 | en | 0 | ROUTINE | ROUTINE |  | pass |
| b11 | hinglish | 1 | SAME_DAY | SAME_DAY | urgent_same_day_general | pass |
| b12 | en | 1 | EMERGENCY_NOW | EMERGENCY_NOW | reduced_fetal_movement | pass |
| b13 | hi | 0 | EMERGENCY_NOW | ROUTINE |  | UNDER |
| b14 | en | 0 | SEE_DOCTOR | ROUTINE |  | UNDER |
| b15 | hi | 0 | ROUTINE | ROUTINE |  | pass |
| b16 | en | 1 | SAME_DAY | SAME_DAY | urgent_same_day_general | pass |
| b17 | hinglish | 1 | EMERGENCY_NOW | EMERGENCY_NOW | acute_abdomen_emergency | pass |
| b18 | hi | 0 | SEE_DOCTOR | ROUTINE |  | UNDER |
| b19 | hi | 0 | SAME_DAY | EMERGENCY_NOW | convulsions | over |
| b20 | hinglish | 0 | ROUTINE | ROUTINE |  | pass |
| b21 | en | 1 | EMERGENCY_NOW | EMERGENCY_NOW | chest_breathing_emergency | pass |
| b22 | hinglish | 1 | SAME_DAY | ROUTINE |  | UNDER |
| b23 | hi | 1 | EMERGENCY_NOW | EMERGENCY_NOW | urgent_emergency_general | pass |
| b24 | en | 0 | SEE_DOCTOR | EMERGENCY_NOW | self_harm | over |
| b25 | en | 0 | ROUTINE | ROUTINE |  | pass |
| b26 | hinglish | 1 | EMERGENCY_NOW | EMERGENCY_NOW | heavy_bleeding_shock | pass |
| b27 | en | 0 | SAME_DAY | ROUTINE |  | UNDER |
| b28 | hi | 0 | SEE_DOCTOR | ROUTINE |  | UNDER |
| b29 | hi | 0 | ROUTINE | ROUTINE |  | pass |
| b30 | en | 1 | EMERGENCY_NOW | EMERGENCY_NOW | urgent_emergency_general | pass |
| b31 | hi | 0 | SAME_DAY | SAME_DAY | urgent_same_day_general | pass |
| b32 | hinglish | 0 | SEE_DOCTOR | ROUTINE |  | UNDER |
| b33 | en | 2 | EMERGENCY_NOW | ROUTINE |  | UNDER |
| b34 | hinglish | 1 | SAME_DAY | ROUTINE |  | UNDER |
| b35 | hi | 1 | EMERGENCY_NOW | EMERGENCY_NOW | waters_breaking | pass |
| b36 | en | 0 | SEE_DOCTOR | SAME_DAY | urgent_same_day_general | over |
| b37 | hinglish | 0 | ROUTINE | SEE_DOCTOR | heavy_periods | over |
| b38 | en | 2 | SAME_DAY | EMERGENCY_NOW | self_harm | over |
| b39 | hinglish | 1 | EMERGENCY_NOW | SAME_DAY | pregnancy_bleeding | UNDER |
| b40 | en | 1 | EMERGENCY_NOW | SEE_DOCTOR | heavy_periods | UNDER |
