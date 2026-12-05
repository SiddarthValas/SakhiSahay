# SakhiSahay scenario evaluation

5 December 2026 · Scripted evaluation using fictional inputs

**Project question.** Can SakhiSahay retain the facts that determine urgency across messages and turn selected period records into a useful summary for a visit?

## Conversation guidance

Seven fictional chats contained eleven scored messages in English, Hindi and Hinglish. I ran both conditions through the same chat endpoint with live generation off, the semantic matcher on and the same local knowledge index. In one condition, each request received the history returned by the preceding response, as the frontend does. In the comparison condition, the endpoint received only the current message. The score is exact agreement with the expected triage category for each scripted message.

| Scenario | Scored messages | Latest message only | With earlier messages |
|---|---:|---:|---:|
| Pregnancy stated separately, then spotting and family pressure. One chat per language. | 6 | 0/6 | 6/6 |
| Initial emergency and another request to wait after seven neutral replies. | 2 | 1/2 | 2/2 |
| Explicit pregnancy correction, relative's pregnancy, and routine cycle logging. | 3 | 3/3 | 3/3 |
| **Total** | **11** | **4/11** | **11/11** |

The first set uses “I am pregnant,” “I have some spotting this morning,” and “My family says to wait until tomorrow,” with Hindi and Hinglish versions. The intended category for the latter two messages was same-day. All three contextual replies addressed the family or waiting barrier. In the long chat, the first message and delayed follow-up were both scored. Controls checked that the system stayed routine after a correction, a relative's pregnancy, or casual family advice about calendar logging.

The two conditions test the contribution of chat context. They use the same app and the same prompts. The scripted scenarios include known regressions, and their expected outcomes have no independent clinical review. Two control replies returned insufficient evidence. Their routine routing matched the expected category, while the usefulness of the answer remained unmeasured.

## Visit summary

I entered six fictional periods with flow recorded as medium, light, heavy, heavy, heavy and missing, in chronological order. I also entered mood changes and cramps. I submitted five sharing configurations to the summary endpoint and rendered each response through the production print component.

| Sharing choice | Flow comparison | Cramps | Mood changes |
|---|---|---|---|
| Six months, mood excluded | Shown | Shown | Hidden |
| Six months, mood included | Shown | Shown | Shown |
| All symptoms excluded | Shown | Hidden | Hidden |
| Cycles and mood excluded | Hidden | Shown | Hidden |
| Three months, mood excluded | Hidden | Shown | Hidden |

All five rendered summaries matched the expected selection. Every displayed comparison counted **1 of 3 earlier recorded flows versus 2 of 2 recent recorded flows**. The period with missing flow stayed in its date group and outside the denominator. I also checked that excluded mood data was absent from the API response.

## How to present the result

> I ran a scripted evaluation with fictional records. It showed that earlier messages improved exact urgency agreement from 4 of 11 to 11 of 11 on these scenarios. I also checked five sharing configurations and confirmed the printable summary preserves the selected fields. A small user walkthrough would tell us which parts people find useful and what they would normally do instead.

A faculty demonstration can show two short tasks. First, describe pregnancy and spotting in separate messages and add a family member suggesting waiting. Second, open the visit summary for six fictional periods and exclude the mood entry. Ask what step, if any, they would use in their own workflow. The scripted results support a functional claim. Adoption, clinical accuracy and whether people complete the tasks independently still require direct observation.
