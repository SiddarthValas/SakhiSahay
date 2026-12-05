# Retrieval on the held-out set (retrieval-heldout-v1-after-fixes)

Generated 2026-12-05 16:08 UTC. Same 44 graded questions, same corpus, same gates; only the ranking method differs. Reference design: Jha et al. (CMU, 2026), dense E5 + BM25 fused with Reciprocal Rank Fusion, reranked with MedCPT.

| method | reranker | Hit@6 | Passage Hit@3 | Distinct-page Hit@3 | Passage MRR | Distinct-page MRR | EN | HI | Hinglish | out-of-scope gated | median ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| dense | - | 38/44 | 35/44 | 35/44 | 0.753 | 0.755 | 19/20 | 10/12 | 9/12 | 3/4 | 11 |
| hybrid | - | 43/44 | 35/44 | 36/44 | 0.784 | 0.791 | 20/20 | 11/12 | 12/12 | 3/4 | 9 |

Rerun AFTER changes made in response to the first run's misses: not a held-out result. The first run is kept in the matching file without the -after-fixes suffix.
