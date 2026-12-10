# Four-window CPU development comparison — exact proposal, no fit yet

This specifies Chen's proposed expansion from March+May to February/March/April/May. It is ready for joint protocol confirmation, not evidence that a new model has been trained or selected. The existing model, July results and historical September500 result remain unchanged.

The machine-readable contract is `final-temporal-cpu-four-window-proposal-2026-12-10.json`, raw SHA-256 `54e7dbc91e98675e0d4bcd6ea0c139f1a3abcd3be5cdc638ddfc04b4046d9262`. Its ten feature definitions and complete LightGBM configuration were checked identical to the executed original protocol `6bb5b47e515a05d46bac860d76768585244b05003718b9531f1a5fce1b0ba65b`.

## Time boundaries

| Training snapshot cutoff | Binary purchase-label interval, end exclusive |
|---|---|
| 2021-02-01 | [2021-02-01, 2021-04-02) |
| 2021-03-01 | [2021-03-01, 2021-04-30) |
| 2021-04-01 | [2021-04-01, 2021-05-31) |
| 2021-05-01 | [2021-05-01, 2021-06-30) |

All four target windows are exactly60 days and finish before the July1 validation cutoff. Features, categories, eligibility and warm-user selection are strictly as of each individual cutoff; do not project July/September universes backwards. Apply the same existing deduplication, exclusion, count precision, Recent-Buy50 and deterministic tie rules.

Adjacent target windows overlap. Keep the existing unit-weight snapshot-user groups, including all-zero groups; do not silently rebalance or deduplicate across snapshots. Their repeated targets are not independent statistical replicates. This increases the training data and changes its temporal weighting; any observed difference is not a clean causal estimate of training-set size alone.

## Fixed comparison

Fit one new100-tree CPU model with exactly the original ten numeric features, LightGBM4.6.0 configuration, seed and four threads. Preserve the March+May Booster `2d211d778b6da1d8209825a1e00d76156b79f9250e8f5a13027fbaeff9875d7e`; no old-model refit. March/May matrices may be reused only after authenticating the exact original snapshots, feature/label/group hashes and contract.

Validate on the exact frozen July10604 order,774 eligible assets, identical530200 feature rows, full eligible truth and candidate pools. Retain all9017 empty-truth users; report1587 nonempty users separately. Reuse authenticated original artifacts, old per-user scores and Latest Buy reference; all exact file pins are in the JSON contract. Original all-user means are LightGBM `0.08242856696367941` and Latest Buy `0.0806266213369384`.

Primary comparison is new four-window model minus old March+May model. Report one paired-user bootstrap with10000 Python `random.Random` draws, seed20261209, two-sided95% percentile interval with linear interpolation. July is already exposed development data; its interval does not undo prior selection or constitute fresh confirmatory testing.

Proposed conservative operational advancement rule: positive mean difference above1e-12 AND lower95% paired endpoint above zero AND all integrity/resource gates pass; otherwise keep the old model. **This exact rule is proposed for Chen's confirmation, not already agreed.** Do not follow an unfavorable outcome with another window/seed/weight/feature/hyperparameter search.

Report build/fit/predict/bootstrap time, peak RSS, training groups/rows/all-zero counts, model size and source/environment hashes. Old measured fit2.213368699998682s and full-run peak876363776bytes are descriptive reference values, not controlled same-load performance benchmarks. Caps:4 threads,4GiB peak RSS,900s build,900s fit,300s prediction/scoring and300s bootstrap; abort on cap/error without automatic retry, fallback fit or cohort reduction.

## Explicit stopping point

No new fit, dataset projection, label parsing or score run was performed to prepare this proposal. No September500 reranking/scoring, new FKN-label access, LLM call, July200 hybrid rescore, teacher generation or final refit is included.

If the development result merits further work, a February–July final refit requires a separate decision and frozen method/source contract. A July1 target endsAugust30 and is pre-September; an August1 sixty-day target crosses the September1 boundary and must not be used. Once July labels train a final refit, July cannot serve as held-out validation for that model. Exact new FKN users/package and the team's substantive LLM requirement remain separate. Chen retains LLM execution; G2 diagnostic continuation is independent of CPU model selection.
