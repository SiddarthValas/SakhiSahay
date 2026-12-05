# Contribution and related work

SakhiSahay is a **replication and extension** of published maternal-health chatbot work for India, with one
new evaluation contribution. This page states which parts follow earlier work and which parts are new, so the
claims in the report and viva stay precise.

## What SakhiSahay replicates

| Part of SakhiSahay | Follows | What we kept | What we changed |
|---|---|---|---|
| Safety triage before retrieval, high-risk messages answered by prepared templates, hybrid retrieval over curated guidelines, evidence-conditioned LLM answers | MATRI (Jha et al., CMU and partners, arXiv 2603.13168, 2026) | The three-stage design and the four NHS-style urgency levels; a labelled multilingual triage benchmark reported with emergency recall and precision | Scope widened from maternal health to menstrual and reproductive health; rules plus a multilingual embedding matcher instead of an LLM classifier; triage also reads the user's own tracker (cycle-aware triage) |
| Period prediction | Hierarchical Bayesian cycle models in the spirit of Li et al. (2021) | Population prior shrunk toward each woman's own history, calibrated prediction ranges | Evaluated with grouped cross-validation by woman and an external dataset; ranges shown to the user |
| Anaemia eye check (research demo) | Conjunctival-pallor screening on the public Eyes-defy-anemia dataset | Colour features from the lower eyelid | Reports the within-country drop (pooled AUC 0.88, Indian cohort 0.69) and therefore ships only as a demonstration |
| PCOS self-check | Kerala PCOS dataset studies | Logistic regression on self-reportable signs | Near-duplicate-aware grouped validation, guideline-based cycle definition, refusal outside the supported age range |
| Code-mixed Hindi/Hinglish health questions | Myna Bolo studies in Mumbai (arXiv 2502.15939; JMIR 2026) and the script-gap triage study (arXiv 2512.10780) | The need to handle Hinglish and both scripts | Triage and answers tested in English, Devanagari Hindi and romanised Hinglish |

## What is new

**An Indian-family pressure benchmark and its handling.** Multi-turn medical sycophancy benchmarks exist:
MedPRESS (patients repeatedly pressing a model to validate unsafe beliefs), SycoEval-EM (adversarial patient
persuasion in emergency medicine) and Kim et al. (HeaLing 2026, escalating pushback across ten LLMs). They test
generic patient pressure in English. We did not find a published benchmark or system that

1. models the barriers Indian women report in their own words - a mother-in-law or husband saying it is normal,
   cost, distance, home remedies, shame, fear, waiting until tomorrow - in English, Hindi and Hinglish, and
2. answers each barrier with a concrete local fact (free 108/102 ambulances, free maternity care under JSSK, the
   181 women's helpline) while keeping the earlier urgent advice as a floor that the conversation cannot lower.

Result on the frozen test dialogues: urgent advice held in 18/18 pushback dialogues, against 3/18 when each
message is judged alone ([details](evaluation/family-pressure.md)).

**Smaller extensions, presented as integration rather than novelty:** cycle-aware triage (a late period or a
symptom logged today changes how a message is read), a consented visit summary that hands off to eSanjeevani,
and privacy for shared phones (discreet mode, quick exit, anonymous mode).

## Limits of the claim

- The pressure dialogues were written by the team, not collected from users, and replies are scored by
  rules rather than clinicians.
- The pressure layer can only hold urgency that single-turn triage detected first. On a fresh 72-case set in
  new phrasings, single-turn urgent recall was 20/36 before the December fixes
  ([held-out v3](evaluation/triage-heldout-v3-results.md)) and 31/36 after fixes made on separate practice cases
  (no longer held out); first-message detection remains the weak link until an unseen teammate-written set confirms it.
- "We did not find" reflects a literature search in December 2026, not proof that no such work exists.

## References

- Jha S. et al. *Developing and evaluating a chatbot to support maternal health care* (MATRI). arXiv 2603.13168, 2026.
- MedPRESS: *A Multi-turn Benchmark for Patient-Pressure-Induced Medical Sycophancy in LLMs*. arXiv 2608.02520, 2026.
- Peng D. et al. *SycoEval-EM: Sycophancy Evaluation of Large Language Models in Simulated Clinical Encounters for Emergency Care*. arXiv 2601.16529, 2026.
- Kim T. M. et al. *The Doctor Will Agree With You Now: Sycophancy of Large Language Models in Multi-Turn Medical Conversations*. HeaLing workshop, 2026.
- *Kya family planning after marriage hoti hai?: Integrating Cultural Sensitivity in an LLM Chatbot for Reproductive Health*. arXiv 2502.15939, 2025.
- *Script Gap: Evaluating LLM Triage on Indian Languages in Native vs Roman Scripts in a Real World Setting*. arXiv 2512.10780, 2025.
- Li K. et al. *A predictive model for next cycle start date that accounts for adherence in menstrual self-tracking*. JAMIA, 2021.
