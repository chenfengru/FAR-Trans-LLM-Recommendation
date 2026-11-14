# Validated saved-run evaluation

| Method | Status | Users | Future purchases | Empty truth | nDCG@10 all | nDCG@10 nonempty | Runtime | Failed | Fallback | Repaired |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: |
| Popularity | measured | 100 | 11 | 89 | 0.0286 | 0.2599 | 7.495418 s (whole run) | 0 | 0 | 0 |
| CBF | measured | 100 | 11 | 89 | 0.0201 | 0.1827 | 7.495418 s (whole run) | 0 | 0 | 0 |
| Latest buy | measured | 100 | 11 | 89 | 0.0277 | 0.2520 | 7.495418 s (whole run) | 0 | 0 | 0 |
| Latest buy or sell | measured | 100 | 11 | 89 | 0.0271 | 0.2464 | 7.495418 s (whole run) | 0 | 0 | 0 |
| Deterministic control | not run | — | — | — | — | — | — | — | — | — |
| LLM | not run | — | — | — | — | — | — | — | — | — |

Whole-run times refer to their source runs, not four independently timed methods; do not sum repeated values.
Failures, fallbacks and repairs may overlap. No failed user is omitted; invalid final rankings reject the run.
Custom rows remain not run unless actual run artifacts and explicit event logs validate.

Full protocol SHA-256:

`7d4a2c42b747dbb058afcfdc62d8339f19242a4c2c72c433f4926684df93ad3f`

Evaluation-only validation elapsed: 6.719600 s (not recommendation runtime).

All scores are independently recomputed from frozen predictions and eligible future purchases.
Future labels are used for evaluation only; candidate generation is neither tuned nor changed.
AI-executed validation does not replace Xia Yuqi's personal verification.
