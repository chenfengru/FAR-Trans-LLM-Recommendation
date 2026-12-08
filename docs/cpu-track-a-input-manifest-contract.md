# Candidate/feature manifest contract: input-only bridge v1

**Proposal for review, not a frozen experiment.** Implements Chen's PR #43 input-preparation request. All executable examples/tests use invented data. No real-data bridge invocation, manifest generation, label read or evaluation has occurred.

## Source and temporal boundary

`input_bridge.read_sources(paths, cutoff=..., expected_sha256=...)` requires precisely the four allowlisted CSV filenames and separately trusted full raw-byte SHA-256 pins. It verifies bytes before CSV decoding; duplicate headers, missing required fields, bad widths and invalid/offset timestamps fail. Timestamp convention is naive ISO day/datetime, matching the historical day cutoff; timezone conversion would require a new version.

The reader hashes/decodes complete source files. It necessarily sees CSV field strings while parsing, but checks only timestamp for out-of-window rows **before** projecting IDs/event types, converting transaction IDs/prices, deduplicating historical transactions, or building any event/cohort/feature. A claim that future bytes were never read would be false. No future row is retained in projected data. Discard counts are provenance only, never features or selection criteria.

Only historical transactions are exact-full-row deduplicated, then negative transaction IDs are removed, then projected to transactionID/customerID/ISIN/transactionType/timestamp. Distinct nonduplicate Buy rows remain distinct purchases. Sell rows do not contribute Buy history. Unknown historical transaction types fail rather than guess.

Eligibility: at least one asset metadata row strictly before cutoff and at least one strictly positive finite historical close. Warm users: an as-of profile and at least one historical Buy of an eligible asset. Popularity uses distinct historical buyers across the authorized population, including buyers without a profile, matching the reviewed G0 history/popularity semantics. Cohort is never conditioned on future activity/truth.

The API's `snapshot_inputs()` has no outcome-window argument or truth key. It does NOT import/call G0 `snapshot()`, evaluators or LLM execution. Projected-row and receipt keys are allowlisted; unknown fields fail. It returns historical counts/last buys/sequences for later adapters; its in-memory data is private.

## Compatibility and new seals

Reference sources are G0 #40 head fb73d3219462f6074e40c7853f66ac5f26e05765 and G1 #41 head 8b196d23a448b2c83c575fe6cdd88b2e26330813. This is a new independent bridge implementation, not a byte-identical copy or historical replay of those sources. No dependency pins are relaxed.

Optional externally trusted expected G0 cohort/universe digests are checked using G0's exact compact JSON encoding without newline. Any real claim of legacy May cohort/universe matching must supply these pins and expected source receipts; expected population values alone are insufficient.

Recent-Buy50: unique eligible historical Buys, latest **day** descending and original asset string ascending; fill by distinct-buyer popularity descending, original asset ascending, skip duplicates, stop at 50. Restricted Latest Buy uses exactly that pool with the same recency ordering and pool-restricted popularity fill to ten. Repeat recommendations are allowed.

Original G0/G1 aggregates have cohort/universe hashes but **no per-user ordered candidate seal**. This implementation computes a NEW ordered-pool seal. No equality to a nonexistent historical per-user seal or raw-data replay is asserted. Actual real-data compatibility remains to be verified after freeze.

## Per-candidate proposed features

| Field | Type and exact rule |
| --- | --- |
| asset_id | Original string, aligned positionally to the ordered candidate list |
| historical_buy_count | Nonnegative integer count of cleaned pre-cutoff eligible Buys |
| latest_buy_day | ISO YYYY-MM-DD or null if never bought |
| buy_age_days | Integer cutoff-day minus latest-Buy-day; null iff no latest Buy; minimum 1 |
| distinct_buyers | Nonnegative integer population distinct-buyer count; no normalization |

No category/profile text, prices, sales, returns, label counts or Item-CF score is included in this minimal proposal. Existing three-feature Control needs a separate reviewed category-affinity/normalization adapter if retained as an exploratory comparator; it cannot be computed by pretending these rows satisfy its old schema. Item-CF remains exploratory, not the primary LLM claim. An LLM-vs-CF matched-information claim requires a separately versioned exact CF-score/tie-information addition.

Proposed sequence view: **all** cleaned historical Buy events involving this user's fixed candidate pool; retains repeats, ordered by parsed naive timestamp, then original asset string, then numeric transaction ID. Timestamps serialize YYYY-MM-DDTHH:MM:SS.ffffff. Transaction IDs are tie-breaks only and are not delivered to the prompt. Equal-time tie order is deterministic bookkeeping, not observed causal order.

This is untruncated candidate-only history, NOT a claim of a complete investment sequence. History outside the pool is not in this view. Chen must propose token-feasible truncation/window and handling of out-of-pool events before freeze; any change gets a new feature/sequence version. No max-history length, truncation policy or 200-user sample is silently chosen here.

## Envelope, serialization and hash hierarchy

One in-memory JSON envelope has exactly `manifest`, `records`, `manifest_sha256`.

- Canonical v1 bytes: UTF-8 of json.dumps(sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False) plus **one LF**. Keys sorted; list order preserved; integer/null/date features; no floating-point feature or locale formatting. This is deliberately distinguished from the legacy G0 digest encoding.
- Manifest schema `track-a-recent-buy-inputs-v1`; status `proposal_not_prompt_ready`; cutoff, rules/versions, exact bridge-file SHA-256, source receipts, eligible/full-warm/selected original IDs, legacy-compatible cohort/universe hashes, and canonical-record-array hash.
- Each record has `payload` (user ID, ordered candidates, aligned features, candidate Buy sequence), separate `reference_only` with restricted Latest Buy Top10, payload hash, ordered-pool hash, feature hash, sequence hash.
- The full records hash seals **both** payload and reference outputs; the manifest hash seals that hash and all manifest fields. The wrapper's own hash is intentionally not recursive.
- Original IDs only; `alias_status=not_assigned`. Chen's future prompt adapter must separately bind original-to-alias mapping, candidate presentation, prompt bytes/rendered tokens and decoding policy. Do not send `reference_only` comparator rankings to the LLM.
- Selected-user order is explicit. Default is the full historical warm cohort. A supplied subset is marked as requiring a separately frozen outcome-blind selection rule. This bridge does not prove that a caller chose that subset without seeing outcomes.
- User/population data, manifest originals and digests containing identifiers stay in authorized private storage. Publish only source/aggregate receipts. Neither source headers nor machine paths/credentials are serialized.

A persisted package can encode the envelope as canonical `inputs.json`, with its entire-file SHA-256 delivered independently of the manifest pin. A trusted source/config/selection receipt and source revision are also required before actual handoff. No such real package has been generated by this work.

## Acceptance API and scope

`validate_bundle(bundle, data, source_receipts, cutoff=..., expected_manifest_sha256=..., selected_users=..., expected_cohort_sha256=..., expected_universe_sha256=...)` reconstructs from separately trusted historical inputs and compares the entire envelope, including exact field sets, candidate order, feature arithmetic, references and all hashes. Re-sealing malicious contents is insufficient. A self-supplied digest is not trusted evidence.

This validation proves reproducibility from the supplied historical records, NOT that arbitrary caller-provided records/receipts have authentic provenance. Real use must chain back to `read_sources()`, pinned source bytes, frozen selection/source config, a pinned bridge version and the agreed input-acceptance receipt. No future-label validation is part of this interface.

## Protocol discrepancy and joint decisions

Chen's coordination proposal calls [2021-05-01, 2021-07-01) a 60-day window; it is **61 days**. Original G0/G1 uses [2021-05-01, 2021-06-30), exactly **60 days**. The bridge only knows cutoff, so it avoids choosing a target window. For legacy compatibility the suggested evaluation default remains the original 60 days unless both explicitly choose and version a different protocol.

Primary direction supported: sequence/history-aware zero-shot Qwen3 reranking versus prespecified restricted Latest Buy on the exact same Recent-Buy50, with Item-CF exploratory. Not an accuracy claim or approved run. Jointly freeze window, prompt/sequence/feature scope, source pins, primary contrast, same-user cohort/sample rule, model/alias policy, synthetic preflight, call/token/time ceilings and scoring plan. A tentative 200-user sample is not yet a fixed budget. Compare LLM and CPU on exactly those users; full-10,178 CPU values are a separate exploratory summary.

## Verification

```powershell
python -B -m unittest individual.xiayuqi.cpu_track_a.test_input_bridge individual.xiayuqi.cpu_track_a.test_item_cf -v
```

32/32 synthetic tests passed on Windows/Python 3.13.14. Includes cutoff poison fields, source pins, exact dedup/negative order, repeats/sales, historical eligibility/cohort, population popularity, integer age, sequence ties, external pins, wrong pools/features, unknown-field/receipt rejection and independently reconstructed validation. No real CSV, truth, model, scoring or historical experiment was run.

## 6 December confirmed boundary and CPU sidecar

The date discrepancy above is resolved by Chen: **[2021-05-01, 2021-06-30)**, 60 days. July 1 is superseded. The bridge remains source/synthetic-only pending joint prompt, sampling and feature freeze; no actual May manifest has been generated.

`cpu_references.py` now supplies the separate source-pinned category/Control adapter and all three declared CPU references. It does not modify the minimal LLM feature payload or claim that Control category/CF information is available to the LLM. See the dated source-readiness report for exact source/quantization/tie semantics, 40 passing unit tests and 360 additional synthetic G0/G1 compatibility checks. No real-data parity is claimed from those checks.
