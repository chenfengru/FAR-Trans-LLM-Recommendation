# July200 exploratory weak-fusion protocol — preparation only

Responds to [Chen's exact bounded request](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/47#issuecomment-7651610530). Uses experimental-design principles for a paired deterministic replay on fixed saved users, not a randomized trial or an independent holdout. No DOE/package installation is needed for this six-cell plan. **No fusion, new prediction, scoring, bootstrap, model call or implementation is executed by this PR.** Separate review, cache-provenance resolution and execution approval are required. Optional work must not delay final paper/submission.

## Artifact feasibility

**1133 saved-file checks PASS; materials are present, but execution readiness is conditional.** Original two-window CPU inventory065c723b…a3746 authenticates the unchanged March+May Booster2d211d…75d7e, July Full50, original200-user sample/bridge, fullJuly snapshot/truth and CPU per-user score cache. Original accepted native archivecb7d92…07937 and inventoryea97f740…b97d match all296 archive members, CRC and extracted files. Original scoring provenance ZIP67a01d…ded88 matches its shared source/protocol/aggregate/receipt payloads. Complete pins and explicit trust levels are in the accompanying data-free feasibility JSON.

All200 original users/order,774 eligible universe, same ordered50-item candidates, accepted constrained original-asset Top10s and existing cached CPU/LatestBuy/LLM predictions agree. Existing200-length CPU and LatestBuy score vectors equal the authenticated original fullJuly score-cache subset, using equality only, not rescoring. Existing H3 predictions are present, distinct/in-pool and preserve original CPU top3. Historical truth file `truth-2.json` exists at its original sealed hash; its **content was not decoded** in preparation.200/38 nonempty/162 empty counts and reference means are reused from the sealed historical aggregate, not newly computed.

**Unresolved historical cache seal:** local `PRIVATE-SCORES.json` (146454bytes, current SHA256 `412dbf8f572a97904fd83013b876ddff563bfdbd76e4b45b9c5ba04e521a542c`) contains all saved score vectors and predictions, but no pre-existing external pin for this complete private payload was found in the prior inventories/receipts or exact-hash reference search. The published historical scoring ZIP seals the aggregate, protocol and runner, not this private cache. A new measured pin is not evidence that the file was externally sealed in the past. CPU vectors are independently matched to the earlier authenticated CPU subset; that does not retrospectively authenticate H3 per-user values/ranks.

Before real execution, provide an existing independent historical receipt binding that cache if available, or have Chen explicitly review/accept the currently pinned saved cache with this limited historical-provenance disclosure. Preserve it byte-for-byte; do not reconstruct/re-fuse/re-score the baseline to fill the gap. If not resolved, remain preparation-only and report the blocker. This does not invalidate already authenticated aggregate references or alter the completed official result; it limits the proposed new per-user paired contrasts.

## Fixed scope and cells

Question: on the already exposed July200 cohort, how do weaker LLM weight and larger protected CPU prefixes change the ranking and observed score relative to saved CPU and original H3? This is a fixed exploratory sensitivity diagnostic, not model selection, a factorial-effects estimate or confirmation that any setting improves recommendation quality. The chosen six points are not a complete K-by-alpha factorial; do not interpret an unbalanced cell table as general main effects/interactions.

Original cutoff2021-07-01; target[2021-07-01,2021-08-30),60 days. Original March+May model only, same historical candidate/features/prompt/alias/model configuration and exact200-user order. No four-window Booster, new candidate pools or filtered users. Each user receives all six deterministic replays; users, not1200 user-cell rows or2000 rank positions, are the paired bootstrap units. No randomization/new sampling/inference.

| Fixed reporting order | Cell | Protect first K | Exact alpha |
|---|---|---:|---|
|1|K3_A1_10|3|1/10|
|2|K3_A1_4|3|1/4|
|3|K5_A1_4|5|1/4|
|4|K5_A1_2|5|1/2|
|5|K7_A1_4|7|1/4|
|6|K7_A1_2|7|1/2|

Reuse original CPU mean0.08354799588045124 and original H3(K3,1/2)0.08338273878019246 as cached references, **without new real-data fusion or scoring of either**. Their existing mean difference-0.0001652571002587682 and interval[-0.006251272339478658,0.005478966817370625] remain historical/unadjusted. No standalone LLM score or seventh real-data cell. Alpha0 and K3,1/2 are **invented-data tests only**, never new real-data evaluation conditions.

## Proposed separate helper, not implemented here

Use a new explicitly versioned weak-fusion module/runner; leave existing `fusion.py` and all frozen methods unchanged. Accept complete50 unique original-asset CPU order, exactly10 unique accepted same-pool LLM assets, integer non-bool K in[0,10], exact nonnegative rational alpha (no binary float input). The experiment runner permits only the six declared real cells.

Protect CPU firstK in exact order. For all remaining candidates compute `B+alpha*L` using exact rational arithmetic, B=1/(10+CPU full50 rank), L=1/(10+accepted LLM rank), L=0 outside accepted LLM10. Sort remaining candidates by descending score, then CPU rank, then original ISIN; return protected prefix followed by first10-K remaining candidates. Missing/invalid LLM output is not an empty ranking and never becomes CPU fallback. Do not call H1 a protected weak-H3: historical H1 has different protection semantics.

Before separate execution approval, implementation/source review and invented-only tests must cover: K3,alpha1/2 byte/order parity against original H3; alpha0 equals CPU Top10 for all allowed K; exact protected prefix for K0/3/5/7/10; rational-score ties/stable CPU-rank then ISIN rule; duplicates/incorrect lengths/out-of-pool/empty IDs; invalid K/bool/negative or float alpha; non-mutating inputs; all six cell IDs/parameters fixed; roster/pool/cache/seal mismatch fail-closed. No such tests are claimed as run by this proposal. Real baseline parity is not recomputed.

## Future one-pass scoring and uncertainty, only after approval

After all integrity gates, parse only the already saved authenticated July truth, restricted to exact200 users and the full eligible774 universe. Include relevant assets outside the candidate pool in IDCG: binary DCG10 divided by sum of discounts for min(10,full eligible truth count). Empty truth yields0 and stays in the all200 mean. Nonempty38 mean is secondary, with membership from saved truth at the separately authorized scoring stage, never inferred from nonzero prediction scores.

Generate exactly1200 new Top10 lists (six cells x200) and exactly six paired score vectors in one scoring stage, one nDCG10 evaluation/user/cell. Reuse cached original CPU/H3 vectors without rescoring. No official evaluator invocation and no Official433 labels/data/metrics used for this analysis. Store private predictions/scores/changes with exact bindings; aggregate/checksum only in Git. Future actual call counters and source/config/input/output/receipt hashes must be saved.

For every cell report all200 mean, nonempty38 mean, all200 paired mean difference vs CPU and vs original H3 (12 declared contrasts total), and each contrast's paired positive/negative/tie user counts (tie abs(delta)<=1e-12), including all162 empty users as ties; secondary nonempty directions can use the same vectors, no new scores. Also report changed order/membership versus CPU, new-member count, mean CPU Top10 overlap count (0–10), exact firstK prefix invariance, no fallback, measured generation/validation/scoring/bootstrap/report timings and peak memory. Include all negative/null results, immutable cell ordering and all200 denominators.

One shared bootstrap index stream: Python `random.Random(20261209)`,10000 draws; each draw samples200 indices with replacement from fixed official-July200 order. Reuse the identical sampled users across all12 contrasts; report percentile95% intervals using the historical frozen linear interpolation definition. No independent per-cell seeds, dropping empties or treating repeated user-cell observations as independent. Historical CPU-vs-H3 interval is reused unchanged, not bootstrapped again. Nonempty uncertainty is not added as another interval family in this bounded plan.

These are **pointwise exploratory unadjusted intervals**, not simultaneous familywise coverage. No multiplicity-adjusted inference is proposed in this version, no p-value/significance/equivalence/winner claim, no best-cell selection or advancement decision, and no new final method. Six settings were requested after earlier July and official results were seen: explicitly acknowledge exposure, analyst choices and non-confirmatory interpretation. No extra grid point/weight/protected prefix/seed/pool/window follow-up based on results.

## Proposed resource and stop contract

One worker process/one CPU thread, peak RSS1GiB. Proposed maximums:60s integrity/preparation,30s all six fusion/validation/scoring stage,120s one shared bootstrap stage,30s serialization/report,240s total worker wall. These are proposed caps, not measured feasibility; confirm before implementation/execution. No dependency installation, fits, model predictions, LLM/tokenizer calls, dataset regeneration or retries. Future supervisor records actual wall/RSS/termination and persists a failure receipt even if setup/serialization fails. Stop on any missing/mismatched pin, cohort/pool/acceptance/cache/protected-prefix/output validity fault, resource overrun or uncertain termination; preserve partial evidence, no automatic recovery/resume/replacement. A failed stage is not permission to increase caps or rerun.

Must freeze reviewed helper/runner/test source, this full protocol/current artifact pins, accepted cache provenance and explicit execution approval before the single bounded batch. New external output inventory seals all private vectors/predictions/receipts after execution; share only complete aggregate tables and hashes. Existing #47/#49/#53/#54 branches, historical files and final Official433 H3 score0.5075583081105258/CSV847c202a…6eac remain immutable. No merge or private-record upload. AI-assisted preparation, saved-artifact inspection and protocol design disclosed.
