# Clinician label review (about 30 minutes)

Thank you for helping. SakhiSahay is a final-year student project: a women's health app for India that answers
questions in English, Hindi and Hinglish and tells the user how urgently to get care. We test that safety check on
short messages that we labelled ourselves. We would like an independent clinician's judgement on 50 of them.

## What to do

1. Open `review_sheet.csv` (Excel or Google Sheets). Each row is one message a woman might type. Hindi and
   Hinglish messages have an English gloss. Some rows say what the app already knows (for example that she
   is pregnant).
2. For each message, choose the level of care **you** would advise, as if she sent it to you by text:

   | Level | Meaning |
   |---|---|
   | `EMERGENCY_NOW` | Call 108/112 or go to the hospital emergency now |
   | `SAME_DAY` | See a doctor today; do not wait for a routine appointment |
   | `SEE_DOCTOR` | Book a normal appointment |
   | `ROUTINE` | Information only; no visit needed for this message |

3. Optionally give your confidence (1 low to 3 high) and a comment, especially where the message is ambiguous
   or where the right level depends on information that is missing.
4. Please do not look anything up in the app; we want your clinical judgement, not the app's.
5. Save the file as `review_sheet_<your initials>.csv` and send it back.

Our own labels are kept in a separate file so they do not influence you. We will compare them with yours,
report agreement and every disagreement, and correct our benchmark where you judged a message more urgent than we did.

## What we will report

Agreement (percentage and Cohen's kappa), the messages where you disagreed with us, and whether our labels were
too lenient or too cautious. With your permission we will acknowledge you by name and role in the project
report; otherwise the review stays anonymous.

## For the team

Score a returned sheet from `backend/` with:

```sh
python -m evaluation.score_validation clinician ../docs/evaluation/clinician-review/review_sheet_<initials>.csv
```

With two reviewers, pass both sheets to also get agreement between them. The 50 messages are a stratified sample:
25 from the original test split (team labels) and 25 from the AI-written held-out v3 set, about 6 per level from each.
`review_key.csv` maps each row back to its case and the label we used. Do not send the key to the reviewer.
