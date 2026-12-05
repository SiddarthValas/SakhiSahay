# Retrieval on the held-out set (retrieval-heldout-v1)

Generated 2026-12-05 16:06 UTC. Same 44 graded questions, same corpus, same gates; only the ranking method differs. Reference design: Jha et al. (CMU, 2026), dense E5 + BM25 fused with Reciprocal Rank Fusion, reranked with MedCPT.

| method | reranker | Hit@6 | Passage Hit@3 | Distinct-page Hit@3 | Passage MRR | Distinct-page MRR | EN | HI | Hinglish | out-of-scope gated | median ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| dense | - | 38/44 | 35/44 | 35/44 | 0.753 | 0.755 | 19/20 | 10/12 | 9/12 | 3/4 | 11 |
| hybrid | - | 40/44 | 35/44 | 36/44 | 0.753 | 0.756 | 20/20 | 10/12 | 10/12 | 3/4 | 9 |

48 questions written in new wording by an AI assistant, frozen (sha256 lock) before this only run, and not used to change retrieval or the gates. Source-level matching.
