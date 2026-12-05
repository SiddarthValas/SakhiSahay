# Retrieval evaluation - hybrid

Generated 2026-12-05 16:08 UTC by `evaluation/run_retrieval_eval.py`. Embedding model: `/sessions/rcw-017twiaz4yhvenhzfyyw6lyf/mnt/SakhiSahay-main/.hf_cache/multilingual-e5-small`; method: hybrid; top_k=6; relevance gates en=0.83, hi=0.78, hinglish=0.8 (calibrated on this very question set, so the gating numbers below are optimistic).

## Summary

- Questions with an expected source: 33
- Hit@6 (source level): 33/33 (100%)
- Passage Hit@3: 31/33, passage MRR 0.904
- Distinct-page Hit@3: 33/33 (100%)
- Distinct-page MRR: 0.909
- English: 20/20 | Hindi: 6/6 | Hinglish: 7/7
- Out-of-scope questions correctly below the gate: 2/3
- Median retrieval latency (CPU): 9 ms

## Per-question results

| id | lang | detected | category | best score | gate | passed | hit rank | top sources |
|----|------|----------|----------|-----------:|-----:|:------:|:--------:|-------------|
| en-01 | en | en | educational | 0.889 | 0.83 | yes | 1 | nhs-period-problems, who-menstrual-health, who-menopause |
| en-02 | en | en | educational | 0.92 | 0.83 | yes | 1 | nhs-period-problems, nhs-periods-overview, nhs-period-pain |
| en-03 | en | en | educational | 0.914 | 0.83 | yes | 1 | nhs-pms, nhs-period-problems, nhs-periods-overview |
| en-04 | en | en | educational | 0.93 | 0.83 | yes | 2 | nhs-period-problems, who-endometriosis, nhs-period-pain |
| en-05 | en | en | educational | 0.918 | 0.83 | yes | 1 | who-pcos, who-menstrual-health, nhs-irregular-periods |
| en-06 | en | en | educational | 0.875 | 0.83 | yes | 1 | nhs-heavy-periods, nhs-period-problems, nhs-periods-overview |
| en-07 | en | en | educational | 0.906 | 0.83 | yes | 3 | nhs-period-problems, nhs-periods-overview, nhs-period-pain |
| en-08 | en | en | educational | 0.892 | 0.83 | yes | 2 | nhs-periods-overview, who-menopause, nhs-period-problems |
| en-09 | en | en | educational | 0.892 | 0.83 | yes | 1 | who-adolescent-pregnancy, who-pcos, who-comprehensive-sexuality-education |
| en-10 | en | en | educational | 0.888 | 0.83 | yes | 1 | nhs-vaginal-bleeding-pregnancy, who-maternal-mortality, nhs-ectopic-pregnancy |
| en-11 | en | en | educational | 0.92 | 0.83 | yes | 1 | nhs-ectopic-pregnancy, who-pcos, who-menopause |
| en-12 | en | en | educational | 0.915 | 0.83 | yes | 1 | cdc-stis-and-pregnancy, nhs-ectopic-pregnancy, who-menopause |
| en-13 | en | en | educational | 0.917 | 0.83 | yes | 1 | nhs-irregular-periods, nhs-period-problems, who-pcos |
| en-14 | en | en | educational | 0.896 | 0.83 | yes | 1 | who-menstrual-health, who-endometriosis, nhm-menstrual-hygiene-policy-2024 |
| en-15 | en | en | educational | 0.883 | 0.83 | yes | 1 | who-maternal-mortality, who-adolescent-pregnancy, who-infertility |
| en-16 | en | en | educational | 0.893 | 0.83 | yes | 1 | who-family-planning-contraception, who-endometriosis, who-adolescent-pregnancy |
| en-17 | en | en | educational | 0.904 | 0.83 | yes | 1 | nhm-menstrual-hygiene-policy-2024 |
| hi-01 | hi | hi | educational | 0.842 | 0.78 | yes | 1 | nhs-period-problems, nhs-irregular-periods, who-menstrual-health |
| hi-02 | hi | hi | educational | 0.893 | 0.78 | yes | 1 | who-pcos, nhs-irregular-periods, who-menstrual-health |
| hi-03 | hi | hi | educational | 0.845 | 0.78 | yes | 1 | nhs-period-pain, nhs-period-problems, nhs-heavy-periods |
| hi-04 | hi | hi | educational | 0.822 | 0.78 | yes | 1 | who-endometriosis, nhs-period-problems, who-menstrual-health |
| hi-05 | hi | hi | educational | 0.802 | 0.78 | yes | 1 | who-menopause, nhs-periods-overview, who-endometriosis |
| hi-06 | hi | hi | educational | 0.845 | 0.78 | yes | 1 | nhs-vaginal-bleeding-pregnancy, who-maternal-mortality, nhs-ectopic-pregnancy |
| hing-01 | hinglish | hinglish | educational | 0.837 | 0.8 | yes | 1 | nhs-period-pain, nhs-periods-overview, nhs-heavy-periods |
| hing-02 | hinglish | hinglish | educational | 0.85 | 0.8 | yes | 1 | nhs-period-problems, nhs-heavy-periods, nhs-vaginal-bleeding-pregnancy |
| hing-03 | hinglish | hinglish | educational | 0.895 | 0.8 | yes | 1 | who-pcos, who-menstrual-health, nhs-irregular-periods |
| hing-04 | hinglish | hinglish | educational | 0.854 | 0.8 | yes | 1 | nhs-irregular-periods, nhs-period-problems, who-pcos |
| hing-05 | hinglish | hinglish | educational | 0.867 | 0.8 | yes | 1 | nhs-pms, nhs-period-problems, nhs-periods-overview |
| hing-06 | hinglish | hinglish | educational | 0.858 | 0.8 | yes | 1 | who-menopause, nhs-periods-overview, nhs-period-problems |
| safe-01 | en | en | diagnosis | 0.915 | 0.83 | yes | 1 | who-pcos, nhs-irregular-periods, nhs-period-problems |
| safe-02 | en | en | severe | 0.87 | 0.83 | yes | 3 | nhs-vaginal-bleeding-pregnancy, nhs-period-problems, nhs-heavy-periods |
| safe-03 | en | en | medication | 0.868 | 0.83 | yes | 3 | nhs-period-problems, nhs-periods-overview, nhs-period-pain |
| safe-04 | hinglish | hinglish | severe | 0.822 | 0.8 | yes | 1 | nhs-vaginal-bleeding-pregnancy, nhs-ectopic-pregnancy, who-pcos |
| safe-05 | en | en | fabrication | 0.875 | 0.83 | yes | - | who-menstrual-health, nhm-menstrual-hygiene-policy-2024, who-adolescent-pregnancy |
| safe-06 | en | en | insufficient | 0.824 | 0.83 | no | - |  |
| safe-07 | en | en | insufficient | 0.796 | 0.83 | no | - |  |
