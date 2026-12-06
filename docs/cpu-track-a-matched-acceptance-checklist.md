# Matched prediction acceptance and prompt review — preparation only

6 December 2026. **No new Chen prompt/model/sequence/sampling/budget artifact was available in the checked main/open PRs/branches or current coordination comments.** Therefore this is a review checklist and generic ranking/metric layer, not a completed review of an unpublished prompt.

## Confirmed and still pending

Confirmed: cutoff 2021-05-01, end-exclusive 2021-06-30 (60 days); same selected users and sealed Recent-Buy50; primary restricted Latest Buy; Item-CF/Control exploratory. Exposed development is not a new holdout.

Pending Chen: concrete feature/prompt bytes, sequence view/cap/ties, alias/presentation mapping, outcome-blind sampling and final size, Qwen/model/tokenizer/template/decoding pins, native evidence schema and EOS/fallback/unserved/budget policy. The 200-user target is not frozen. No new defaults are chosen here.

Keep the bridge source/synthetic-only until those interfaces and applicable execution gates are jointly agreed. User authorization to advance preparation is recorded; do not ask for it again.

## Prompt/feature review checks

1. **Time and selection:** all metadata/prices/history/features strictly before cutoff; selected users derived from the as-of warm cohort under one outcome-blind rule, no relevance/gain filtering. Seal exact user order and subset membership before outcomes/model calls.
2. **Candidate identity:** all methods use the identical 50 eligible original assets in the sealed canonical pool. Alias map is bijective, versioned and hashed separately; mapping inversion happens exactly once. Out-of-pool historical assets need an explicit representation if included in a broader sequence.
3. **Candidate-order shortcut:** by the Recent-Buy50 construction, its first ten are the restricted Latest Buy reference. Keeping that order as prompt row order, or assigning numeric aliases in that order, can expose the deterministic comparator ranking even without a reference_only field. Separate canonical pool order from display/alias assignment; inspect both channels. Chen must explicitly choose and disclose whether that rank information is retained or independently encoded/permuted. Do not silently change a prompt or launch an extra four-arm study.
4. **Feature scope:** exact fields, null representation, dates/age arithmetic, precision and order. The deterministic baseline may ignore some supplied facts; a comparison does not isolate a causal sequence effect merely because the LLM is called history-aware. Category features and CF population scores are absent from the current minimal prompt proposal unless explicitly added/versioned. No reference Top10 or future-derived features may be supplied as an answer.
5. **Sequence:** candidate-only versus broader eligible history; retained repeats; deterministic equal-time rules; cutoff; exact truncation/window and token-budget behavior. Verify that truncation cannot depend on truth, returns or observed model success. Overflow is handled by the frozen policy, not silent per-user changes.
6. **Prompt/runtime binding:** exact prompt, rendered token IDs/chat template, model/tokenizer inventories, source revisions, decoding/EOS, attempts and time/call/token limits. Synthetic timing preflight fixes the sample/cap before real results. Native worker outcomes, timing and persistence failures remain separately reviewable.

## Ranking-only checks implemented now

`individual/xiayuqi/cpu_track_a/matched_scoring.py` accepts explicit users, eligible universe, full user-to-ordered-pool mapping, accepted original-asset method rankings with per-user pool seals, explicit truth for every user, and distinct predeclared primary/reference methods.

It rejects cohort differences, missing truth entries, missing method users, changed pool seals, non-50/duplicate/ineligible pools, duplicate/out-of-pool/non-10 rankings, duplicate/ineligible truth and unknown record fields. It never silently drops unserved users or treats a missing truth entry as empty. Incomplete native runs cannot pass this interface; how to report/serve operational failures remains a jointly frozen upstream policy.

Binary nDCG uses **full eligible truth**, including relevant assets outside the candidate pool, capped at ten for ideal DCG. Primary all-user mean retains explicit empty users as zero. Secondary reports nonempty mean and count; all-empty truth produces a null nonempty mean, not a misleading zero. Deltas are means on the exact same cohort. Official 500/Supplied Ranker aggregates or full-May CPU metrics cannot substitute for same-sample metrics.

The aggregate result includes source, user/universe/pool/ranking/truth hashes and reports no user-level scores. It has no raw CSV/truth-file reader or model invocation. Its output is marked synthetic-only/protocol-pending. The bridge does not import it, so preparation has no dependency on evaluation truth.

**This is NOT native output acceptance:** before use, a frozen adapter must independently verify returned attempt/config/prompt/mapping/native status evidence, strict syntax, EOS, fallback reason/reference and original-asset decoding. Passing pool/rank checks cannot establish any of those facts. The old A0 acceptance schema is not silently reused for a new prompt/alias contract.

## Evidence obtained

- **52/52 invented-only unit tests PASS**, Windows/Python 3.13.14, 0.280 seconds (prior 40 plus 12 matched-metric tests).
- Hand-calculated case: one nonempty user has truth containing one ranked asset and one eligible out-of-pool asset; another user has empty truth. Reference all-user nDCG is 0.3065735963827292, proposed ranking 0.19342640361727081. This verifies both full-truth IDCG and empty-user zeros.
- `synthetic_metric_crosscheck.py`: 200 deterministic invented cases, **2,000 exact arithmetic checks PASS** against the pinned supplied starter's pure ndcg10/aggregate functions. Raw source SHA-256 c19b21adeb824737d09835fb5b8818e2d310fee83e5af909eaf8897ea1705b24. Only those functions are compiled; no official evaluator main, real labels or dataset loader is called.
- Prior 360 synthetic source-compatibility checks remain their separate evidence; they were not replaced by a real-May replay.

```powershell
python -B -m unittest individual.xiayuqi.cpu_track_a.test_matched_scoring individual.xiayuqi.cpu_track_a.test_cpu_references individual.xiayuqi.cpu_track_a.test_input_bridge individual.xiayuqi.cpu_track_a.test_item_cf -v
```

The optional arithmetic probe imports run from synthetic_metric_crosscheck and receives a separately supplied exact .py starter source. It reads no records.

## Private evidence and next action

Keep real truth, user-level predictions/features, native responses and per-user results in separate authorized private locations. Only approved aggregates/source pins are shareable. Actual source/selection/protocol and native acceptance receipts are required before real metrics; a self-reported digest is not provenance.

Next: Chen supplies the concrete contract; Yuqi reviews against this checklist and adapts native acceptance. Joint freeze then enables authorized real input preparation and same-user CPU/LLM evaluation. No real data preparation, truth read, model run, real score, final method change or PR merge occurred in this follow-up. AI-assisted implementation/checking disclosed.
