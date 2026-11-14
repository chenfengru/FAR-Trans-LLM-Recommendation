# Six-method frozen evaluation

All methods use the exact Mac seed-0 cohort and protocol: cutoff 2021-06-01, 30-day horizon, 100 warm users, candidate count 50, nDCG@10. Binary relevance uses distinct eligible future Buy assets in [2021-06-01, 2021-07-01); empty-truth users receive zero. The historical truth reconstruction excludes negative transaction IDs, deduplicates complete rows and uses frozen asset eligibility. Previously purchased assets may be relevant again.

| Method | All 100 mean | Nonempty 11 mean | Users all / nonempty |
|---|---:|---:|---:|
| Popularity | 0.0286 | 0.2599 | 100 / 11 |
| CBF | 0.0201 | 0.1827 | 100 / 11 |
| Latest Buy | 0.0277 | 0.2520 | 100 / 11 |
| Latest Buy or Sell | 0.0271 | 0.2464 | 100 / 11 |
| Frozen Deterministic Control | 0.0265 | 0.2407 | 100 / 11 |
| Qwen + deterministic fallback | 0.0158 | 0.1434 | 100 / 11 |

The remaining 89 users have empty truth. Conditional means are secondary descriptions, not replacements for the all-user result. Full precision is in [results.json](results.json).

The unchanged pinned Starter evaluated sealed responses once with `--on-invalid error` and `PYTHONHASHSEED=0`. Four official baseline predictions and scores matched the frozen baseline. The final response envelopes had zero Starter validation failures; this includes 23 explicitly logged fallbacks.

Runtime scopes: the shared official evaluation took 2.7136872080 seconds, including data loading, four official baselines and frozen-response validation/scoring. The earlier Control whole Starter run took 3.9999450000 seconds and also included four baselines. Qwen inference separately took 623.5467037500 seconds. Isolated classical per-method times were not measured, so these numbers do not support per-method speed ratios. The independent score/bootstrap analysis took 1.0592514169 seconds.

The earlier independent analysis recomputed all 600 method-user scores without Starter scoring helpers, with maximum absolute discrepancy 1.1102230246251565e-16. It also checked one nonempty case arithmetically (zero discrepancy), selected as the first nonempty-truth user in protocol order under the predeclared rule. This was not random selection or student personal verification. Private records and arithmetic remain local.
