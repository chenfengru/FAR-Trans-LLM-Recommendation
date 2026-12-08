# Track A: one CPU alternative and matched LLM comparison

Status: concrete proposal for joint freeze, not an accepted execution protocol or completed experiment. Follows the bounded Track A acceptance on PR #39. Algorithm implementation is available at individual/xiayuqi/cpu_track_a/. No second baseline or LightGBM commitment.

## Decisions made for this implementation proposal

Use binary co-purchase item-based cosine CF v1, no hyperparameter search. Similarity excludes its diagonal; repeated purchases collapse to one incidence. Repeat recommendations are allowed. Score is the sum over the target user's historical eligible items. Tie by distinct buyers then original asset string; no pool-relative normalization or count-weight tuning. Full historical population, not just evaluation users, supplies the incidence statistics. See the module README for exact arithmetic and assumptions.

This is an inexpensive non-CBF alternative to be tested, not a claim that it is strong or a selection as final method. Historical Latest Buy and three-feature Control remain references.

## Proposed smallest real-data matrix (pending Chen)

- One exposed development cutoff: **2021-05-01**, strict historical inputs before cutoff; truth **[2021-05-01, 2021-06-30)**, 60 days. All three March/May/July windows have prior exposure. This May check is exploratory engineering evidence, not fresh validation or a selection-unbiased estimate.
- Reuse the exact G1 Recent-Buy50 contract and official historical preprocessing, **all 10,178 as-of users** and the full eligible universe (**764 assets**, expected values from the original May aggregate). Assert exact user/universe/candidate digests and stop on mismatches; do not silently repair to expected counts. Original May nonempty count 2,043 is a historical reference to be verified only in authorized evaluation.
- CPU comparisons on each identical ordered pool of 50: new item-CF, restricted Latest Buy, existing three-feature Control. Preserve their existing tie and normalization definitions; only item-CF uses the new definition above. No pool search, new cohort selection or parameter grid.
- Fit CF only on pre-cutoff Buy incidence. No future-derived popularity, cohort eligibility, feature creation, customer segmentation or hyperparameters. Repeats allowed; full eligible truth denominator, not pool-intersected truth. Empty-truth users remain zero in the primary mean.
- Primary reporting: all-user binary nDCG@10; secondary nonempty mean and fixed-pool truth coverage/oracle. Report all declared methods even if the new one loses. Candidate coverage cannot be attributed to the ranker when pools are identical.
- One development evaluation pass after source/config/input freeze. Failures get receipts; do not change the method after seeing scores. Reruns only for diagnosed correctness failures with new version/receipt, never silent replacement.

A future raw-data bridge must reuse the exact reviewed G0/G1 source pins or an explicitly audited successor, and independently validate historical universe, cohort and pool identity before fitting. The present core has no raw CSV reader or scoring runner. The unmerged G0/G1 branches are NOT silently vendored into this new branch.

## Main LLM contrast: must be jointly specified

Proposed question: can a fixed LLM reranker improve a prespecified deterministic reference using the **same supplied candidate facts**? Chen owns model, prompt, deployment and any model execution. Agree the single deterministic primary reference BEFORE seeing new LLM results; CF is an additional exploratory reference unless explicitly selected in that freeze.

The deterministic CF uses population co-purchase information absent from A0's old three-feature prompt. Supply the exact sealed per-candidate CF score and distinct-buyer tie feature to the LLM if claiming it has access to that CF information. Give all compared methods access to the same frozen feature table (a deterministic algorithm may ignore columns). Specify any history, recency/date and category information as explicit columns; account for candidate-row order and alias information. Never claim access to raw population histories merely from these compressed scores.

Freeze: primary comparator; exact feature columns/precision; candidate and user selection; original-asset mappings; one prompt; model/tokenizer/source pins; completion and fallback policy; maximum calls; cost boundaries. If the LLM role or available information changes (for example text encoder), revise this proposal BEFORE execution and avoid claiming this feature-only design applies.

No comparison to frozen official A0 on different candidates/facts as evidence of LLM causality. Preserve the old September-October official results as an already-observed benchmark, not a tuning target or new holdout. This proposal does not authorize reranking the official 500 or replace the submitted-format frozen CSV.

## Segments, evidence and delivery

If used, fixed history-only segments: 0, 1, 2-4, >=5 distinct pre-cutoff eligible purchases. Report every segment with its user count and empty-truth share; labels only enter scoring. These boundaries are proposed now and must not be changed after looking at gains. Do not select customers based on future purchases, relevance count or observed gain.

Seal source/config/raw input hashes, as-of preprocessing receipts, full user/pool/feature and mapping inventories, original-asset predictions, code/environment, timings and acceptance/scoring receipts. Keep user records, truth, feature rows and per-user results private. Share aggregates and safe source pins. LLM validity/fallback/operational denominators, single-attempt rules and cost/latency include failures, not only successful outputs.

## What Chen needs to confirm

1. May-only exploratory scope, source/dependency composition and exact reusable user/pool snapshot.
2. Primary claim/reference, LLM role and complete matched feature/prompt contract.
3. Which current private source/input receipts establish the bridge's historical provenance and private delivery location.

Once these are concrete, Yuqi can connect the CPU reader, seal/run the single development comparison and provide saved-output acceptance. User authorization to progress CPU work is already recorded; outstanding items are scientific/interface dependencies, not a request for repeated permission.

## Follow-up to Chen's PR #43 protocol proposal

Support the proposed primary direction: zero-shot history/sequence-aware LLM vs **restricted Latest Buy** on identical Recent-Buy50 and the same frozen user subset; Item-CF remains exploratory. The earlier options above are retained as history, not a frozen choice of CF as primary. Full-May CPU summaries and a smaller matched LLM subset must remain separate comparisons.

Input-only bridge, strict reconstruction validator and detailed candidate/feature manifest are now implemented/proposed in `docs/cpu-track-a-input-manifest-contract.md`; no actual real-data run occurred. The bridge does not call G0 snapshot or construct truth, and does not provide the old three-feature Control's category rows. That optional comparator requires its own compatible historical adapter.

**Window correction:** Chen's [2021-05-01, 2021-07-01) is 61 days, not 60. Original G0/G1 uses [2021-05-01, 2021-06-30), exactly 60 days. Keep the original as the compatibility proposal unless both explicitly freeze a changed window. The input bridge has no outcome-window parameter.

Features, exact sequence/truncation, primary contrast, outcome-blind sample size/rule, model/prompt and compute ceilings remain joint decisions. Proposed 200 users is not a frozen budget. No new baseline score, sample, method selection, inference authorization or real input artifact is claimed.

## 6 December confirmation and source readiness

Chen confirmed the original **[2021-05-01, 2021-06-30)** 60-day window; July 1 was a typo and is superseded. Primary comparator: restricted Latest Buy; Item-CF and existing Control are exploratory. Keep the bridge source/synthetic-only until joint prompt/selection/feature approval and execution-gate checks. The unapproved 200-user target remains provisional.

The three CPU reference adapters are now implemented and synthetically checked (40/40 unit tests; 360 additional pinned-source compatibility checks). See `docs/cpu-track-a-may-source-readiness-2026-12-06.md`. Actual May cohort/pools/features, real CPU results and LLM output validation are still outstanding; no real records were processed.
