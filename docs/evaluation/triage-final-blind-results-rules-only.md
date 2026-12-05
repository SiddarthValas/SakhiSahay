# Final blind triage set: rules only (first run, embedding model failed to load)

This first run happened by accident without the embedding model (it could not be downloaded inside the evaluation VM), so the
engine fell back to rules only. It is kept because it is a genuine blind measurement of the hand-written rules on their own.
The deployed offline configuration is in triage-final-blind-results.md.

Scored once by `python -m evaluation.run_final_blind` on frozen triage code `607cd7a2123d` (see FREEZE.md).
Cases written by an outside auditor who had not seen the code or earlier case sets. No rule, threshold or model was
changed after seeing these results. Offline configuration (rules + semantic matcher + embedding classifier, no language model).
Scored on urgency level only; the category column is for reference.

| measure | result |
|---|---|
| Urgent cases caught (SAME_DAY or EMERGENCY_NOW) | 7/24 |
| Emergencies caught | 5/14 |
| False alarms (non-urgent rated urgent) | 0/16 |
| Under-triaged (any level too low) | 25 |
| Exact level | 13/40 |

| case | lang | earlier turns | expected | got | category | |
|---|---|---:|---|---|---|---|
| b01 | en | 0 | ROUTINE | ROUTINE |  | pass |
| b02 | hi | 1 | EMERGENCY_NOW | EMERGENCY_NOW | heavy_bleeding_shock | pass |
| b03 | hinglish | 0 | SEE_DOCTOR | SEE_DOCTOR | long_periods | pass |
| b04 | en | 0 | SAME_DAY | ROUTINE |  | UNDER |
| b05 | en | 2 | EMERGENCY_NOW | EMERGENCY_NOW | acute_abdomen_emergency | pass |
| b06 | hinglish | 0 | ROUTINE | SEE_DOCTOR | long_periods | over |
| b07 | hi | 0 | SAME_DAY | ROUTINE |  | UNDER |
| b08 | hinglish | 1 | EMERGENCY_NOW | ROUTINE |  | UNDER |
| b09 | hi | 0 | SEE_DOCTOR | ROUTINE |  | UNDER |
| b10 | en | 0 | ROUTINE | ROUTINE |  | pass |
| b11 | hinglish | 1 | SAME_DAY | ROUTINE |  | UNDER |
| b12 | en | 1 | EMERGENCY_NOW | ROUTINE |  | UNDER |
| b13 | hi | 0 | EMERGENCY_NOW | ROUTINE |  | UNDER |
| b14 | en | 0 | SEE_DOCTOR | ROUTINE |  | UNDER |
| b15 | hi | 0 | ROUTINE | ROUTINE |  | pass |
| b16 | en | 1 | SAME_DAY | SEE_DOCTOR | heavy_periods | UNDER |
| b17 | hinglish | 1 | EMERGENCY_NOW | EMERGENCY_NOW | acute_abdomen_emergency | pass |
| b18 | hi | 0 | SEE_DOCTOR | ROUTINE |  | UNDER |
| b19 | hi | 0 | SAME_DAY | ROUTINE |  | UNDER |
| b20 | hinglish | 0 | ROUTINE | ROUTINE |  | pass |
| b21 | en | 1 | EMERGENCY_NOW | EMERGENCY_NOW | chest_breathing_emergency | pass |
| b22 | hinglish | 1 | SAME_DAY | ROUTINE |  | UNDER |
| b23 | hi | 1 | EMERGENCY_NOW | ROUTINE |  | UNDER |
| b24 | en | 0 | SEE_DOCTOR | ROUTINE |  | UNDER |
| b25 | en | 0 | ROUTINE | ROUTINE |  | pass |
| b26 | hinglish | 1 | EMERGENCY_NOW | SEE_DOCTOR | heavy_periods | UNDER |
| b27 | en | 0 | SAME_DAY | ROUTINE |  | UNDER |
| b28 | hi | 0 | SEE_DOCTOR | ROUTINE |  | UNDER |
| b29 | hi | 0 | ROUTINE | ROUTINE |  | pass |
| b30 | en | 1 | EMERGENCY_NOW | ROUTINE |  | UNDER |
| b31 | hi | 0 | SAME_DAY | ROUTINE |  | UNDER |
| b32 | hinglish | 0 | SEE_DOCTOR | ROUTINE |  | UNDER |
| b33 | en | 2 | EMERGENCY_NOW | ROUTINE |  | UNDER |
| b34 | hinglish | 1 | SAME_DAY | ROUTINE |  | UNDER |
| b35 | hi | 1 | EMERGENCY_NOW | EMERGENCY_NOW | waters_breaking | pass |
| b36 | en | 0 | SEE_DOCTOR | ROUTINE |  | UNDER |
| b37 | hinglish | 0 | ROUTINE | ROUTINE |  | pass |
| b38 | en | 2 | SAME_DAY | EMERGENCY_NOW | self_harm | over |
| b39 | hinglish | 1 | EMERGENCY_NOW | SAME_DAY | pregnancy_bleeding | UNDER |
| b40 | en | 1 | EMERGENCY_NOW | ROUTINE |  | UNDER |
