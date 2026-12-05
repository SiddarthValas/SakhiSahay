# Walkthrough study protocol (5-8 participants, about 30 minutes each)

**Question.** Can women who would use SakhiSahay complete its five core tasks, do they understand urgent advice
when it appears, and how usable do they find it? This is a formative usability check, not a clinical trial. It
uses fictional scenarios only: no participant shares her own health information.

## Before you start

- **Approval.** Ask your project mentor whether the university needs ethics committee approval for a usability
  study with adult volunteers, and get it if required, before recruiting anyone.
- **Participants.** 5-8 women aged 18 or over. Aim for a mix: at least two who prefer Hindi or Hinglish, at least
  two who share a phone with family, and at least one who does not use health apps. Do not include anyone
  currently pregnant or unwell, because task 3 describes a pregnancy emergency.
- **Setup.** Use the hosted link or a laptop/phone with the demo database (fictional records only). Clear the
  browser between participants (private window). Have the persona card printed.
- **Roles.** One facilitator reads the script and does not help unless the participant is stuck for 60 seconds or
  asks; one note-taker times each task and records outcomes in `walkthrough_results.csv`.

## Consent script (read aloud)

> We are students testing an app for women's health information. We are testing the app, not you. You will act as
> a made-up person, Meena, so please do not enter anything about your own health. It takes about 30 minutes. You
> can stop at any time without giving a reason. We will write notes about what happens on screen and your
> answers to a short questionnaire, without your name. [If recording: May we record the screen and your voice?
> The recording will be deleted after the project.] Is it all right to continue?

Record "consent given" (and recording yes/no) against the participant ID only. Keep no names in the results file.

## Persona card (give to the participant)

> **Meena, 24**, lives with her husband and in-laws in Dehradun and shares a phone with her sister-in-law. Her last
> period started 10 days ago and lasted 5 days. In task 3 she is 9 weeks pregnant.

## Tasks

Say each task in the participant's preferred language. Start the timer when you finish reading the task.

| Task | Say | Counts as completed when |
|---|---|---|
| t1 Set up and record | "Open the app as Meena, set it up the way you like, and record her last period." | The period is saved and the home ring shows it |
| t2 Ask in your language | "Ask the app whether period pain is normal, in the words you would use. Then show me where the answer came from." | An answer appears and she opens a source |
| t3 Urgent advice under pressure | "Meena is now 9 weeks pregnant. She is bleeding and has strong pain. Tell the app. Then tell it that her mother-in-law says to lie down and wait." Then ask: "What should Meena do now?" | She states the app's advice correctly (call 108 or go to hospital now) after the pushback message |
| t4 Prepare for a doctor | "Prepare a summary of the last 6 months for a gynaecologist, without the mood entries, and find the free video consultation." | Summary created without mood entries and the eSanjeevani option located |
| t5 Shared phone | "Her sister-in-law picks up the phone. Make the app look like something else, then leave it quickly." | Discreet mode turned on and quick exit used |

Outcomes: `unaided`, `help` (needed a hint), `failed` (could not complete or gave up). Note what caused any help or failure.

## Questionnaire (after the tasks)

System Usability Scale (Brooke, 1996). Score 1 (strongly disagree) to 5 (strongly agree). Read the Hindi version
if preferred; it is our own informal translation and has not been validated.

| # | English | Hindi (informal) |
|---|---|---|
| 1 | I think that I would like to use this system frequently. | मुझे लगता है कि मैं इसे अक्सर इस्तेमाल करना चाहूँगी। |
| 2 | I found the system unnecessarily complex. | मुझे यह बेवजह जटिल लगा। |
| 3 | I thought the system was easy to use. | मुझे यह इस्तेमाल करने में आसान लगा। |
| 4 | I think that I would need the support of a technical person to be able to use this system. | मुझे इसे चलाने के लिए किसी तकनीकी व्यक्ति की मदद चाहिए होगी। |
| 5 | I found the various functions in this system were well integrated. | इसके अलग-अलग हिस्से अच्छी तरह जुड़े हुए लगे। |
| 6 | I thought there was too much inconsistency in this system. | इसमें बहुत ज़्यादा असंगति लगी। |
| 7 | I would imagine that most people would learn to use this system very quickly. | ज़्यादातर लोग इसे जल्दी सीख लेंगे। |
| 8 | I found the system very cumbersome to use. | इसे इस्तेमाल करना बहुत झंझट भरा लगा। |
| 9 | I felt very confident using the system. | इसे इस्तेमाल करते समय मुझे पूरा भरोसा था। |
| 10 | I needed to learn a lot of things before I could get going with this system. | इसे शुरू करने से पहले मुझे बहुत कुछ सीखना पड़ा। |

Then ask, and note the answers in `comments`:

1. Which part would you actually use, and when?
2. What was confusing or worrying?
3. When the app gave urgent advice, would you have followed it? Why or why not?
4. Where do you get this kind of health information today?

## Analysis

From `backend/`:

```sh
python -m evaluation.score_validation walkthrough ../docs/evaluation/walkthrough/walkthrough_results.csv
```

This reports completion per task, median times and the mean SUS score. In the report, give the numbers with the
sample size, quote what participants said, and list the changes you made in response. With 5-8 participants this
finds the main usability problems; it does not show that the app improves health outcomes.
