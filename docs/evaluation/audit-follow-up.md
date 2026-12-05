# Major-project audit follow-up

The reported chat failed in two ways. The iron-tablet reply attributed its evidence gap to the person asking, and the severe-bleeding description received routine advice. The composer also overflowed horizontally. The iron question now uses prepared NHS-cited guidance, and the bleeding scenario routes to same-day guidance before retrieval. The composer wraps long input and expands vertically up to its height limit.

## Triage

| Evaluation | Urgent recall | Emergency recall | False alarms |
| --- | ---: | ---: | ---: |
| Original benchmark, before audit fixes | 43/50 | 25/27 | 1/50 |
| Original benchmark, regression rerun | 50/50 | 27/27 | 1/50 |
| Fresh multilingual audit cases | 5/7 | 3/3 | 0/6 |

The original cases were used to fix known misses. The fresh set contains 13 synthetic EN, HI and Hinglish prompts, including two missed same-day cases. The labels are proposed from linked guidance. Independent clinical review and a larger held-out evaluation are still pending. [Original baseline](triage-results-v2-semantic.md) · [Fresh-case results](triage-audit-cases-results.md)

## Citation support

One live Hinglish answer on PCOS was reviewed claim by claim. The cited WHO passage supported all six factual claims in this spot check. The index and review tool also support a larger manual evaluation. The citation validator checks reference IDs and URLs, while the review measures whether an identified passage supports the claim. [Reviewed answer](citation-audit-answer.json) · [Claim judgements](citation-audit-review.yaml)

From `backend/`, run:

```sh
python -m evaluation.run_triage_eval --case-file evaluation/triage_audit_cases.yaml
python -m evaluation.run_retrieval_eval --with-answers
python -m evaluation.run_retrieval_eval --score-claims ../docs/evaluation/citation-audit-answer.json ../docs/evaluation/citation-audit-review.yaml
```

For a broader citation review, use the saved numbered passages from `--with-answers`. Record every factual claim, the associated reference numbers, and one judgement per claim in a copy of the review file. Use an empty reference list for an uncited claim.

The answer batch saves progress after each case. If the provider is throttled, it waits for a short retry window once or pauses with progress saved. Use `python -m evaluation.run_retrieval_eval --resume-answers` from `backend/` to retry the unfinished cases. Check the mode counts before choosing live answers for review.

## Research checks and privacy

The anaemia model now demonstrates two fixed synthetic samples. The former photo endpoint rejects uploads, and historical results stay labelled as research outputs. PCOS result saving requires an explicit choice. The Assistant identifies the live provider and offers a source-excerpt mode. Hosted records require an authenticated server session, tested for account isolation, expiry, rotation and sign-out.
