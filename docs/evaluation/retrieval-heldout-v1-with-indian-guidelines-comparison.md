# Retrieval on the held-out set (retrieval-heldout-v1-with-indian-guidelines)

Generated 2026-12-06 11:34 UTC. Same 44 graded questions, same corpus, same gates; only the ranking method differs. Reference design: Jha et al. (CMU, 2026), dense E5 + BM25 fused with Reciprocal Rank Fusion, reranked with MedCPT.

| method | reranker | Hit@6 | Passage Hit@3 | Distinct-page Hit@3 | Passage MRR | Distinct-page MRR | EN | HI | Hinglish | out-of-scope gated | median ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| hybrid | - | 44/44 | 37/44 | 37/44 | 0.806 | 0.814 | 20/20 | 12/12 | 12/12 | 3/4 | 12 |
| dense | - | 38/44 | 34/44 | 35/44 | 0.735 | 0.739 | 19/20 | 10/12 | 9/12 | 3/4 | 9 |

Rerun after indexing two Indian guidelines used with permission (ICMR-NIN Dietary Guidelines for Indians 2024, selected
guidelines, 82 passages; FOGSI Focus PCOS lifestyle practice points, 13 passages). Same 44 frozen questions, same gates,
same code. Before (index of 19 sources, re-run today, identical to the after-fixes file): hybrid 43/44, dense 38/44.

What changed, honestly:
- hybrid 43/44 -> 44/44. The gained question (hr-hi-10, Hindi, causes of infertility; expected who-infertility) is a
  side effect: more documents change the BM25 statistics. The new sources did not answer it.
- No question in this set expects the new sources (it was frozen before they were added), so this run measures
  whether they crowd out the existing ones. Out-of-scope gating is unchanged (3/4).
- Costs: dense hr-hl-05 (PCOD weight and late periods) drops from rank 1 to 3, with ICMR-NIN and FOGSI above the
  NHS page; hybrid hr-hl-10 ("copper t lagwana safe hai kya") now ranks ICMR-NIN first, which is irrelevant, though
  the expected source is still at rank 4.
