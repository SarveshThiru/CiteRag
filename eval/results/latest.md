# CiteRAG evaluation report

Generated: 2026-12-05T07:13:04.266657+00:00

## Retrieval ablations (dev split, mean; 95% bootstrap CI)

| Index | Ablation | Recall@5 | Evidence recall@5 | MRR | nDCG@10 |
|---|---|---|---|---|---|
| fixed | dense | 0.923 [0.808, 1.000] | 0.923 | 0.678 [0.535, 0.804] | 0.698 |
| fixed | lexical | 0.808 [0.654, 0.962] | 0.808 | 0.738 [0.565, 0.892] | 0.720 |
| fixed | hybrid_rrf | 1.000 [1.000, 1.000] | 1.000 | 0.881 [0.779, 0.971] | 0.869 |
| fixed | hybrid_weighted | 1.000 [1.000, 1.000] | 1.000 | 0.885 [0.782, 0.974] | 0.872 |
| fixed | hybrid_rrf_rerank | 0.962 [0.885, 1.000] | 0.962 | 0.828 [0.708, 0.936] | 0.817 |
| fixed | hybrid_weighted_rerank | 0.962 [0.885, 1.000] | 0.962 | 0.828 [0.708, 0.936] | 0.817 |
| semantic | dense | 0.923 [0.808, 1.000] | 0.923 | 0.705 [0.564, 0.833] | 0.711 |
| semantic | lexical | 0.769 [0.577, 0.923] | 0.769 | 0.712 [0.538, 0.875] | 0.689 |
| semantic | hybrid_rrf | 0.962 [0.885, 1.000] | 0.962 | 0.840 [0.712, 0.952] | 0.825 |
| semantic | hybrid_weighted | 0.962 [0.885, 1.000] | 0.962 | 0.862 [0.737, 0.971] | 0.842 |
| semantic | hybrid_rrf_rerank | 1.000 [1.000, 1.000] | 0.981 | 0.888 [0.785, 0.962] | 0.864 |
| semantic | hybrid_weighted_rerank | 1.000 [1.000, 1.000] | 0.981 | 0.888 [0.785, 0.962] | 0.864 |

## Latency

200 warm requests on `semantic`: p50 2003.1 ms, p95 2511.8 ms, mean 2024.5 ms.

Retrieval cost per 1k queries: $0.0000.

## Gates

| Gate | Value | Threshold | Status |
|---|---|---|---|
| fixed:recall_at_5 | 0.9615 | 0.7500 | **PASS** |
| fixed:mrr | 0.8282 | 0.5500 | **PASS** |
| semantic:recall_at_5 | 1.0000 | 0.7500 | **PASS** |
| semantic:mrr | 0.8878 | 0.5500 | **PASS** |
| p95_ms | 2511.7713 | 3000.0000 | **PASS** |

Baseline: **no_baseline**

Tier-2 answer evaluation: **not_run**
