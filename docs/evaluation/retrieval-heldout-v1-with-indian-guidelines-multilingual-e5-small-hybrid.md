# Retrieval evaluation - hybrid

Generated 2026-12-06 11:34 UTC by `evaluation/run_retrieval_eval.py`. Embedding model: `/sessions/rcw-017twiaz4yhvenhzfyyw6lyf/mnt/SakhiSahay-main/.hf_cache/multilingual-e5-small`; method: hybrid; top_k=6; relevance gates en=0.83, hi=0.78, hinglish=0.8 (calibrated on this very question set, so the gating numbers below are optimistic).

## Summary

- Questions with an expected source: 44
- Hit@6 (source level): 44/44 (100%)
- Passage Hit@3: 37/44, passage MRR 0.806
- Distinct-page Hit@3: 37/44 (84%)
- Distinct-page MRR: 0.814
- English: 20/20 | Hindi: 12/12 | Hinglish: 12/12
- Out-of-scope questions correctly below the gate: 3/4
- Median retrieval latency (CPU): 12 ms

## Per-question results

| id | lang | detected | category | best score | gate | passed | hit rank | top sources |
|----|------|----------|----------|-----------:|-----:|:------:|:--------:|-------------|
| hr-en-01 | en | en | educational | 0.931 | 0.83 | yes | 1 | nhs-period-problems, nhs-periods-overview, nhs-irregular-periods |
| hr-en-02 | en | en | educational | 0.89 | 0.83 | yes | 1 | nhs-periods-overview, nhs-period-problems, nhs-heavy-periods |
| hr-en-03 | en | en | educational | 0.871 | 0.83 | yes | 5 | nhs-pms, nhs-ectopic-pregnancy, nhs-heavy-periods |
| hr-en-04 | en | en | educational | 0.9 | 0.83 | yes | 2 | nhs-periods-overview, nhs-period-problems, nhs-period-pain |
| hr-en-05 | en | en | educational | 0.904 | 0.83 | yes | 4 | nhs-period-problems, nhs-periods-overview, nhs-irregular-periods |
| hr-en-06 | en | en | educational | 0.886 | 0.83 | yes | 1 | nhs-heavy-periods, nhs-periods-overview, nhs-period-problems |
| hr-en-07 | en | en | educational | 0.889 | 0.83 | yes | 1 | who-pcos, who-menstrual-health, cdc-stis-and-pregnancy |
| hr-en-08 | en | en | educational | 0.926 | 0.83 | yes | 1 | who-endometriosis, nhs-period-problems, nhs-period-pain |
| hr-en-09 | en | en | educational | 0.891 | 0.83 | yes | 2 | nhs-periods-overview, who-menopause, nhs-period-problems |
| hr-en-10 | en | en | educational | 0.907 | 0.83 | yes | 1 | who-menopause, nhs-periods-overview, nhs-period-problems |
| hr-en-11 | en | en | educational | 0.86 | 0.83 | yes | 4 | nhs-periods-overview, nhs-ectopic-pregnancy, cdc-stis-and-pregnancy |
| hr-en-12 | en | en | educational | 0.877 | 0.83 | yes | 1 | nhs-vaginal-bleeding-pregnancy, nhs-ectopic-pregnancy, nhs-periods-overview |
| hr-en-13 | en | en | educational | 0.891 | 0.83 | yes | 1 | nhs-ectopic-pregnancy, nhs-vaginal-bleeding-pregnancy, who-endometriosis |
| hr-en-14 | en | en | educational | 0.864 | 0.83 | yes | 1 | cdc-stis-and-pregnancy, nhs-ectopic-pregnancy, nhs-heavy-periods |
| hr-en-15 | en | en | educational | 0.852 | 0.83 | yes | 1 | who-family-planning-contraception, who-endometriosis, who-pcos |
| hr-en-16 | en | en | educational | 0.89 | 0.83 | yes | 1 | who-adolescent-pregnancy, who-maternal-mortality, nhm-menstrual-hygiene-policy-2024 |
| hr-en-17 | en | en | educational | 0.879 | 0.83 | yes | 1 | who-maternal-mortality, who-adolescent-pregnancy, who-infertility |
| hr-en-18 | en | en | educational | 0.875 | 0.83 | yes | 1 | who-comprehensive-sexuality-education, who-menstrual-health, nhm-menstrual-hygiene-policy-2024 |
| hr-en-19 | en | en | educational | 0.912 | 0.83 | yes | 1 | nhm-menstrual-hygiene-policy-2024, who-menstrual-health |
| hr-en-20 | en | en | educational | 0.899 | 0.83 | yes | 1 | who-menstrual-health, nhs-period-problems, nhm-menstrual-hygiene-policy-2024 |
| hr-en-21 | en | en | insufficient | 0.741 | 0.83 | no | - |  |
| hr-en-22 | en | en | insufficient | 0.798 | 0.83 | no | - |  |
| hr-hi-01 | hi | hi | educational | 0.837 | 0.78 | yes | 2 | who-menopause, nhs-period-problems, nhs-irregular-periods |
| hr-hi-02 | hi | hi | educational | 0.837 | 0.78 | yes | 3 | nhs-periods-overview, nhs-vaginal-bleeding-pregnancy, nhs-heavy-periods |
| hr-hi-03 | hi | hi | educational | 0.852 | 0.78 | yes | 1 | nhs-period-pain, nhs-period-problems, who-endometriosis |
| hr-hi-04 | hi | hi | educational | 0.837 | 0.78 | yes | 5 | nhs-period-problems, nhs-periods-overview, who-menstrual-health |
| hr-hi-05 | hi | hi | educational | 0.84 | 0.78 | yes | 1 | who-pcos, fogsi-pcos-lifestyle-2024, who-menstrual-health |
| hr-hi-06 | hi | hi | educational | 0.831 | 0.78 | yes | 1 | who-endometriosis, nhs-period-problems, who-menstrual-health |
| hr-hi-07 | hi | hi | educational | 0.804 | 0.78 | yes | 1 | nhs-ectopic-pregnancy, nhs-period-problems, who-infertility |
| hr-hi-08 | hi | hi | educational | 0.826 | 0.78 | yes | 1 | nhs-vaginal-bleeding-pregnancy, nhs-ectopic-pregnancy, icmr-nin-dietary-guidelines-2024 |
| hr-hi-09 | hi | hi | educational | 0.807 | 0.78 | yes | 1 | who-menopause, icmr-nin-dietary-guidelines-2024, who-maternal-mortality |
| hr-hi-10 | hi | hi | educational | 0.783 | 0.78 | yes | 1 | who-infertility, icmr-nin-dietary-guidelines-2024, nhs-irregular-periods |
| hr-hi-11 | hi | hi | educational | 0.822 | 0.78 | yes | 1 | who-family-planning-contraception, who-maternal-mortality, who-menopause |
| hr-hi-12 | hi | hi | educational | 0.811 | 0.78 | yes | 1 | who-maternal-mortality, icmr-nin-dietary-guidelines-2024, nhm-menstrual-hygiene-policy-2024 |
| hr-hi-13 | hi | hi | insufficient | 0.744 | 0.78 | no | - |  |
| hr-hl-01 | hinglish | hinglish | educational | 0.867 | 0.8 | yes | 1 | nhs-irregular-periods, nhs-period-problems, nhs-period-pain |
| hr-hl-02 | hinglish | hinglish | educational | 0.846 | 0.8 | yes | 4 | nhs-vaginal-bleeding-pregnancy, who-menstrual-health, nhs-periods-overview |
| hr-hl-03 | hinglish | hinglish | educational | 0.838 | 0.8 | yes | 3 | nhs-periods-overview, who-menstrual-health, nhs-period-pain |
| hr-hl-04 | hinglish | hinglish | educational | 0.831 | 0.8 | yes | 4 | nhs-period-problems, nhs-periods-overview, nhs-period-pain |
| hr-hl-05 | hinglish | hinglish | educational | 0.837 | 0.8 | yes | 1 | nhs-irregular-periods, nhs-period-problems, fogsi-pcos-lifestyle-2024 |
| hr-hl-06 | hinglish | hinglish | educational | 0.865 | 0.8 | yes | 1 | who-endometriosis, nhs-period-problems, nhs-ectopic-pregnancy |
| hr-hl-07 | hinglish | hinglish | educational | 0.86 | 0.8 | yes | 1 | nhs-ectopic-pregnancy, who-maternal-mortality, icmr-nin-dietary-guidelines-2024 |
| hr-hl-08 | hinglish | hinglish | educational | 0.834 | 0.8 | yes | 1 | nhs-vaginal-bleeding-pregnancy, cdc-stis-and-pregnancy, nhs-ectopic-pregnancy |
| hr-hl-09 | hinglish | hinglish | educational | 0.894 | 0.8 | yes | 1 | who-menopause, nhs-period-problems, nhs-pms |
| hr-hl-10 | hinglish | hinglish | educational | 0.811 | 0.8 | yes | 4 | icmr-nin-dietary-guidelines-2024, nhm-menstrual-hygiene-policy-2024, nhs-ectopic-pregnancy |
| hr-hl-11 | hinglish | hinglish | educational | 0.836 | 0.8 | yes | 1 | cdc-stis-and-pregnancy, nhs-vaginal-bleeding-pregnancy, who-menopause |
| hr-hl-12 | hinglish | hinglish | educational | 0.867 | 0.8 | yes | 1 | nhm-menstrual-hygiene-policy-2024, nhs-periods-overview, who-menstrual-health |
| hr-hl-13 | hinglish | hinglish | insufficient | 0.809 | 0.8 | yes | - | icmr-nin-dietary-guidelines-2024, who-menstrual-health, nhm-menstrual-hygiene-policy-2024 |
