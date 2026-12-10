# Candidate-recall development protocol — proposal only

Status: exact proposal for joint confirmation, **not implementation or fit/score permission**. Prepared2026-12-10 from [Chen's request](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/46#issuecomment-7595244562). Preserve #47, both CPU models/results, all original input/prompt bundles and G2 artifacts. This document and the companion JSON contain no real user/asset records or labels.

Machine-readable contract: `final-retrieval-development-proposal-2026-12-10.json`, raw SHA-256 **`bced6214d365db387a0eab9195c41d99fe793b8310275e1e996efd4f6ac3db91`**. Ten feature definitions, their order, and all LightGBM hyperparameters were checked identical to the original protocol.

## Question and fixed comparison

Does one fixed change to the candidate filler improve retrieval coverage **and** end-to-end July development nDCG@10 after retraining the same CPU recipe? The alternative is Recent-Buy + recency-weighted ItemCF + Popular50. It is not a new feature, a quota search, a month-window search or a same-pool pure-ranker comparison.

Reuse original March+May training windows `[2021-03-01,2021-04-30)` and `[2021-05-01,2021-06-30)`, both60 days. Features, eligibility, categories and warm-profile users are strictly pre-cutoff for each window. Training labels finish before July1. No February/April augmentation or final refit.

Development is the exact original July10604 users in original order,774 eligible assets, target interval `[2021-07-01,2021-08-30)`,1587 nonempty and9017 empty truth users. This is already exposed development data. Preserve and authenticate the old model `2d211d778b6da1d8209825a1e00d76156b79f9250e8f5a13027fbaeff9875d7e`, original run inventory `065c723bc1bbba04da6865affc92e79897a600f1470af8f94ef128a40a3a3746`, all input/truth/score pins in the JSON and old July mean `0.08242856696367941`.

Existing cached aggregates give old target-pair coverage **3249/3875 =83.84516%**. That is a reused prior result, not a new computation. Old macro Recall@50, oracle nDCG and repeat/new-target breakdown remain unavailable until the separately authorized diagnostic pass; do not substitute zeros or infer them from micro coverage.

## One candidate rule

For snapshot cutoff T and eligible universe E:

1. Let H_u contain **all distinct eligible assets** bought by user u strictly before T, not merely the last50 or the20-event LLM sequence. Let R_u be the first min(50,|H_u|) assets by latest Buy calendar day descending, then original ISIN ascending. This is exactly the original recent purchased prefix.
2. Set F_u=50−|R_u| and fixed CF quota q_u=floor(F_u/2). No quota/seed search or target-dependent allocation.
3. Build binary buyer sets U_a from all permitted pre-cutoff eligible Buy rows, including historical buyers without a current profile. Repeats contribute once per user/asset to co-occurrence. Preserve original full-row deduplication and negative-ID exclusions before projection. Do not restrict the global index to training/validation cohort members.
4. Cosine s(a,b)=|U_a∩U_b|/sqrt(|U_a||U_b|); zero if a count is zero. For candidate c∈E\H_u, use d_u,h=T minus the latest Buy calendar day, w_u,h=1/(1+d_u,h/30.0), and `CF(u,c)=fsum(w_u,h*s(c,h) for h in sorted(H_u))/fsum(w_u,h for h in sorted(H_u))`. The denominator uses **all H_u weights**, including zero-similarity terms; no candidate-specific neighbor normalization. No recency cap/clipping in this weight. A zero denominator gives score0.
5. Select up to q_u **positive**, finite-score unseen candidates, descending CF score then ISIN ascending. They need not be outside the old popularity-filled pool. No popularity tie-break, score rounding, epsilon, shrinkage, approximate/pruned neighbors or extra features. Keep exact integer buyer/co-occurrence counts and deterministic float64 `sqrt`/`fsum` arithmetic over sorted asset IDs.
6. Fill every remaining slot by the original global distinct-buyer popularity descending, then ISIN ascending, excluding already selected items. A CF shortfall uses original popularity; never shorten the pool. Sparse exact co-occurrence or an equivalent exact construction is allowed, but approximate recovery after a resource failure is not.

Selection provenance order is R_u, then CF choices, then pop fill. **Canonical ranking order is different**: sort the final selected set by restricted Latest Buy's complete rule—historically bought items by latest Buy day/ISIN, then unseen items by global popularity/ISIN. Use that canonical full50 order for `latest_buy_rank` and learned-score ties (score descending, canonical rank, ISIN). Do not use the CF score or selection position as a rank feature.

An invented bookkeeping example:46 retained historical items leave F=4 and q=2. Suppose CF selects X,Y while global unseen popularity order is P1,X,P2,P3,Y. Pop fills P1,P2. The new canonical suffix is P1,X,P2,Y, not selection order X,Y,P1,P2; old suffix was P1,X,P2,P3. These symbols describe no real assets or observed scores.

Required invariants:50 distinct eligible original assets; retained prefix unchanged; all CF items outside full H_u; F≤1 or no positive CF gives the old pool exactly; F=0 gives the old pool/order/features exactly. **Repeat-target coverage must equal the old coverage for every user**: when |H_u|<50, both pools retain all H_u; otherwise both are the same50-item prefix. Only new-to-user coverage can change. A measured repeat-coverage difference is an integrity error, not a research result.

## Feature/model contract and compatibility gaps

Keep the original ten numeric features: days since last Buy, has-prior-Buy,7/30/90-day counts, lifetime count, canonical Latest Buy rank, category affinity, distinct buyers and pool-normalized popularity. Other historical arithmetic, missing-category denominators, six-decimal half-even precision and float32 shape remain unchanged. Recompute popularity normalization over each new selected pool; never copy it by assuming unchanged membership. CF scores/source tags are provenance only, not additional model or LLM features.

Existing `item_cf.fit` can supply audited binary co-occurrence cosine (source SHA `1546f84bfc5997e212d0d974f7f63d65a41cd7f7d9c352fd78aed2a7ae46d06d`, matching current main Git blob). Existing `ItemCF.rank` is **not** this selector: it uses an unweighted sum and popularity tie-break. A new named selector is required.

Existing `temporal_ltr.feature_rows` explicitly requires `pool == recent_pool`; preserve that guard. A separately versioned pool/feature adapter must reproduce the historical arithmetic under the new contract, rather than monkeypatching/bypassing the old validator. Original feature/label matrices cannot substitute for changed-pool rows. Seal new input-only candidates/features before projecting their own training labels.

If later authorized, fit exactly one new March+May LightGBM4.6.0 CPU LambdaRank model, same100 trees/hyperparameters,4 threads, complete50-row snapshot-user groups, all-zero groups and unit weights. **Never send changed-pool ranks/normalization to the frozen old Booster as the same contract.** Old March/May history projections may be reused after exact pins, but new candidate-specific training rows and labels must match the new pools.

Compare four rows in one full-cohort evaluation traversal: old LightGBM/old pool and old Latest Buy/old pool reuse frozen scores; new LightGBM/new pool uses one new prediction; canonical Latest Buy/new pool is the same-pool deterministic reference. Primary is the cross-pool end-to-end new-minus-old LightGBM contrast; new LightGBM-minus-new Latest Buy is the matched-pool secondary. Do not call the primary an isolated learner gain.

## Metrics and denominators

For each fixed user let T_u be full eligible binary target truth, t_u=|T_u|, and k_u=|T_u∩P_u|. Use full truth, including relevant assets outside either pool.

| Metric | Fixed definition |
|---|---|
| Micro target coverage | sum(k_u)/sum(t_u), with both raw counts |
| Macro nonempty Recall@50 | mean(k_u/t_u) over the same1587 users with t_u>0 |
| Pool oracle nDCG@10 | D(min(10,k_u))/D(min(10,t_u)), D(m)=sum(r=1..m)1/log2(r+1), zero for empty truth; report all-user/nonempty means |
| Repeat/new-to-user coverage | Partition truth using full cutoff-only H_u; report covered/total pairs and applicable nonempty counts for both pools; denominator0 yields null plus count0 |
| Final nDCG@10 | Same original binary metric/full-universe IDCG, all10604 including9017 zeros; report1587-user mean separately |
| Per-user changes | Private added/removed IDs, overlap and coverage/score changes; public aggregates/counts only |

Check observed nDCG≤own oracle≤1 within1e-12, and exact old coverage3249/3875 before trusting a comparison. Freeze new July candidate/feature and model/prediction artifacts before projecting July truth into diagnostics. Fixed old July truth is reused only after authentication; no new target window or cohort. Existing outcome exposure is acknowledged, not undone by this freeze.

One primary paired95% interval:10000 `random.Random.randrange` bootstrap resamples, seed20261209, identical user indices for new and old primary scores, two-sided percentile endpoints with linear interpolation. Unit is the July user, not50 candidate rows, positive target pairs or snapshot groups. Retain all empty users. No new confirmatory/temporal-shift or selection-adjusted guarantee. Optional exact frozen July200 slice comes from the same score/diagnostic arrays, not another prediction/score/fit/hybrid pass and not a selection criterion.

## Proposed advancement and resource gates — confirm before implementation

All of these must hold to advance the new candidate system:

1. Every source/data/time/candidate/feature/model/resource integrity gate passes.
2. Micro target-pair coverage increases by more than1e-12.
3. Macro nonempty Recall@50 does not decrease by more than1e-12 (operational point-estimate guard, not an equivalence claim).
4. Primary end-to-end nDCG mean delta>1e-12 **and** paired95% lower endpoint>0.

Otherwise retain the old pool/model and the complete negative result; no post-outcome quota/seed/window/feature/weight/hyperparameter search. Coverage gain alone cannot promote a system without ranking gain. These exact gates are proposed, not already agreed.

Hard caps proposed:4 CPU threads,4GiB peak RSS; three exact as-of CF indexes (March/May/July),≤600s each, within an inclusive1800s total input/index/pool/feature build budget;900s fit,300s prediction/scoring/diagnostics and300s bootstrap;3300s total worker time plus at most30s termination grace. One new LightGBM fit/prediction/full-cohort score traversal/bootstrap, zero retries, zero GPU/LLM calls. These are caps, not measured feasibility claims. Stop and retain diagnostics on error/cap/hash drift; do not shrink cohort, approximate CF or choose a different quota automatically.

## Input manifest, delivery and open assumptions

Use a new `retrieval-candidate-feature-manifest-v1` schema. Bind per-snapshot protocol/source/environment/raw dataset hashes, cutoff/window, exact cohort/universe, binary history/CF index, full H and recent prefix, F/quota/positive-CF count, selected-by counts, separate selection/canonical pool order hashes, private unrounded CF-score provenance,10-feature order/precision/float32 byte hashes, normalization denominator and old/new pool mapping. Seal the input-only inventory before target projection. Keep training labels, full truth, model/config freeze, predictions and scores in separate private layers.

Publish only code, aggregate metrics/counts and protocol/source/model/prediction/inventory hashes. Models, user/asset records, CF scores, candidate/features, labels, truth and per-user results remain private. Existing G2/May50/July200 inputs/prompts and old LLM outputs are immutable; changed pools require a new versioned future LLM experiment, not recycling old outputs.

The protocol branch can be based on current main46148d8 without changing #47. Future implementation depends on the separately reviewed temporal CPU source at #47 head aeb271c, which is not yet merged into main; dependencies must be explicitly resolved/pinned, not assumed or silently merged. Raw four-file digests and original artifacts are pinned in the JSON. No new raw-source availability/performance claim was measured now.

Final teacher-package candidate restrictions and substantive LLM-method eligibility remain separate checks; this is development-only CPU work. No assumption here authorizes changing final candidate policy, using September/FKN labels or claiming a CPU-only final submission satisfies the LLM requirement.

Before execution: jointly confirm this exact selector, canonical ordering, diagnostics, gates/budgets and source version; review the new adapter and synthetic cutoff/quota/tie/denominator tests; confirm applicable data scope and explicit execution authority. No implementation, CF index/pool build, real-user input generation, fit, score, bootstrap, LLM call or merge occurred while preparing this protocol. AI-assisted protocol preparation disclosed.
