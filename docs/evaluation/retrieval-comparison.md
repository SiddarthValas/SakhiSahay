# Retrieval comparison

Generated 2026-12-05 16:08 UTC. Same 33 graded questions, same corpus, same gates; only the ranking method differs. Reference design: Jha et al. (CMU, 2026), dense E5 + BM25 fused with Reciprocal Rank Fusion, reranked with MedCPT.

| method | reranker | Hit@6 | Passage Hit@3 | Distinct-page Hit@3 | Passage MRR | Distinct-page MRR | EN | HI | Hinglish | out-of-scope gated | median ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| dense | - | 33/33 | 32/33 | 32/33 | 0.894 | 0.896 | 20/20 | 6/6 | 7/7 | 2/3 | 10 |
| hybrid | - | 33/33 | 31/33 | 33/33 | 0.904 | 0.909 | 20/20 | 6/6 | 7/7 | 2/3 | 9 |

Limits: 36 hand-written questions labelled by the team, source-level matching, gates calibrated on the same set. The dev set is near ceiling for dense retrieval, so differences are small here; see the held-out set for a fairer comparison.
