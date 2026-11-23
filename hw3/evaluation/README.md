# Independent Session 3 saved-output evaluator

**Draft evaluator contract, synthetic verification only.** This module is owned
by Yuqi and independent of Chen's alias/parser implementation and the preserved
Session 2 scorer. It does not read CSVs, rebuild candidates/features, run models,
or ingest a native inference journal. The CLI has only explicitly pinned saved
input files. Implemented metrics do not authorize real-label evaluation before
the team/instructor gates are satisfied.

## Current sources and integration boundary

Reviewed PR #14 `9674fde` (alias assignments, `feature_payload` and `prompt`), PR #16
`ef63dd5` (protocol and manifest), and PR #17 `feb1385` plus current discussions.
PR #14 reserves `hw3/evaluation/` for this work. Those PRs are not dependencies
of this branch, which starts from main `70a323e`; no teammate source is copied or
edited. The evaluator independently implements parsing, inverse mapping and metrics.

The following are **evaluator-owned normalized schemas**, not names for raw
backend finish reasons. Main at `b268b8f` now provides a proposed native Journal
exporter to this format; native-status/recovery policy and production handoff
acceptance remain open. This CLI does not itself produce that native projection.
A handoff must preserve all original artifacts
and their checksums; never retag or replace a native hash to fit this contract.
Programmatic API: `evaluate(inputs, attempts, truth, *, bootstrap_seed=20261121,
bootstrap_resamples=10000) -> (summary, per_user)` in
`hw3.evaluation.independent_eval`. Statistical defaults are **proposed for review**;
see the [statistical analysis plan](../../docs/session3-statistical-analysis-plan.md).

## Normalized inputs

Three JSON documents are required. Unknown/missing fields, duplicate JSON keys,
NaN/Infinity and inconsistent bindings are rejected. Canonical JSON means UTF-8,
sorted keys, compact separators, no nonfinite numbers, one final LF. The CLI pins
the **actual file bytes** independently; `inputs_sha256` below binds the canonical
normalized input object, which can differ from the byte hash if a file is pretty-printed.

### `hw3-independent-inputs-v1`

Top-level fields are exactly `schema`, `protocol`, `users`.

| Field | Meaning/check |
| --- | --- |
| `protocol.protocol_hash` | Full lowercase SHA-256 from the approved source protocol, used as an opaque pairing pin. The normalized subset cannot independently recompute a native full-protocol hash; native verification remains an adapter/handoff duty. |
| `protocol.cutoff`, `end_exclusive` | Exact ISO dates, positive `[cutoff,end)` interval. No dates are inferred from outcomes. |
| `protocol.users` | Unique ordered string IDs. An explicitly empty cohort returns undefined metrics/statistics, not a valid completed experiment or permission to drop planned users. |
| `protocol.eligible_assets` | Unique sorted string IDs; shared universe, not just the candidate pool. |
| `protocol.candidate_count`, `k`, `exclude_seen` | Exactly integer 50, integer 10, and false (repeat purchases allowed). |
| `users` | Frozen rows in the exact `protocol.users` order, with fields below. |

Each frozen user has exactly:

- `user_id`, `candidate_ids`: original ordered list of 50 unique eligible assets.
- `feature_rows`: 50 dictionaries, each with exactly `candidate_id`,
  `prior_asset_buys`, `category_affinity`, `normalized_popularity`. Counts are
  uncapped nonnegative integers (not booleans); ratios are finite numbers in
  [0,1], already quantized to six decimals. No rounding or recomputation occurs.
- `control_asset_ids`: the frozen Control's ten unique candidate **asset IDs**,
  already in final order. Its generation/formula is not rerun here. Shared once
  per user, so both arms use exactly this same fallback.
- `arms`: exactly `A0` and `A1`; each arm has the following six fields:

| Arm field | Meaning/check |
| --- | --- |
| `candidate_ids` | Exactly the frozen ordered 50 asset IDs, not an unordered membership match. |
| `aliases_by_position` | A bijection of C01..C50 over those unchanged positions. A0 is identity; A1 must be nonidentity with the same vocabulary. No seed is inferred/regenerated. |
| `mapping_sha256` | Independently checked PR #14 recipe: SHA-256 of compact sorted-key UTF-8 JSON `{"candidate_ids": [...], "aliases_by_position": [...]}`, **without** final LF. |
| `settings_sha256` | Opaque producer-supplied model/template/decoding pin; same across both arms and all users. Native preimage/recipe remains unresolved, so equality is checked but not claimed as proof of actual model/runtime identity. |
| `feature_payload` | PR #14-compatible text: nonempty instruction prefix, one `Rows:\n` marker, then one complete JSON array of 50 `[alias,count,affinity,popularity]` rows. Every position and numerical value must match the frozen features; no rounding/sorting. |
| `prompt` | The complete pre-chat-template prompt must begin with that exact payload. Its suffix and the payload's instruction prefix must be identical across arms/users. |

This validates supplied prompt structure/non-ID parity, not that these bytes were
actually sent to a tokenizer or that the inputs are historically correct. Full
rendered chat-template/system-message parity, source/protocol provenance and
pre-cutoff validity remain separate upstream checks. Numerical JSON types are
preserved in parity checks: `0` and `0.0` serialize differently.

### `hw3-independent-attempts-v1`

Top-level fields: `schema`, `protocol_hash`, `inputs_sha256`, `records`.
Pins must match the normalized inputs. Every record has exactly:

```text
user_id, arm, mapping_sha256, settings_sha256, status, raw_text
```

Records may arrive in any order, but must cover **exactly one record per frozen
user per arm**; duplicates, extra users/arms and absent records abort evaluation.
Binding hashes must match that user's arm. This is pairing by user, not line number.
Development repeated-A0 attempts do not enter the one-record-per-arm core analysis;
their normalization/selection must be agreed separately, never best-output selection.

`status` is an **evaluator-normalized observation**, not an invented native log code:

- `returned`: raw text string is present and independently strictly parsed.
- `truncated`: producer reports a generation cutoff; raw text may be partial or
  null. Independently parse it: a complete strict ten-alias array remains raw-valid
  even with this flag, rather than inventing a native stop-reason invalidity rule.
- `error`: explicit generation/transport failure; available raw text or null is retained.
- `missing`: explicit missing-output observation; raw text must be null.

Do not infer truncation from JSON syntax or fabricate a missing record automatically.
An incomplete string marked `returned` is `invalid_json`; mapping a native finish
reason to `truncated` requires a reviewed adapter. Unknown statuses abort evaluation.

Raw-valid means a single strict JSON **array** of exactly ten distinct strings
from that arm's presented aliases. Legal JSON outer whitespace is allowed; no
code fences, explanations, object wrappers, trailing values, repairs, stripping,
case/whitespace normalization, duplicate IDs or out-of-pool aliases are accepted.
Only raw-valid arrays are inverse-mapped. Invalid cases use the original Control
asset list directly—even if asset strings happen to look like C01..C50.

Normalized invalid categories, in precedence order: explicit `error`/`missing`;
JSON failure (`truncated` for that supplied flag, otherwise `invalid_json`);
`not_array`; `wrong_length`; `non_string`; `duplicate`; `out_of_pool`.
These are independent evaluator categories, not claims about native failure codes.
Invalidity's denominator includes explicit missing/error and unusable truncated outputs; this
is operational unusable-raw-output rate, not a claim that every record had a completed call.

### `hw3-independent-truth-v1`

Top-level fields: `schema`, `protocol_hash`, `inputs_sha256`, `users`.
Each row is exactly `{user_id, relevant_asset_ids}` in frozen user order.
Relevant assets are unique eligible asset IDs; empty arrays are allowed. Labels
outside the Top-50 remain in truth and the ideal DCG denominator. Ineligible or
duplicate labels abort rather than being silently filtered/deduplicated. Label
construction, future Buy deduplication and window filtering belong to a later
approved normalization stage. This code **has no native transaction/label-file
parser**; it consumes only the explicitly supplied normalized truth object.

## Metrics and populations

- **Raw invalidity:** invalid count / all frozen users, separately A0/A1, with
  independent category and fallback counts. A0→A1 transition counts are
  `valid_valid`, `valid_invalid`, `invalid_valid`, `invalid_invalid`; sum = N.
- **Both-raw-valid consistency only:** asset-level Overlap@10 = intersection/10;
  exact-order agreement compares inverse-mapped ordered asset lists. Report this
  subset's count/fraction. Neither fallback nor equal aliases qualifies as consistency evidence.
- **Fallback-inclusive purchase nDCG@10:** binary DCG using `1/log2(rank+1)`, ideal
  DCG over `min(10, eligible truth count)`. Empty truth scores zero in all-user mean.
  Separately report nonempty-truth count/mean. Both arms retain every frozen user.
- **A1−A0 paired descriptions:** each user's invalid indicator and nDCG difference;
  report n, mean difference and positive/negative/exact-zero counts. Pairing unit
  is the original user, once per window; do not pool repeated users/windows as
  independent observations. Overlap/agreement are symmetric, not directional deltas.
  Positive invalidity differences mean more failures in A1; positive nDCG differences
  mean higher fallback-inclusive utility in A1.
- Two-sided exact McNemar tests paired raw invalidity on **all users**, reporting
  the transition table, discordant counts, A1−A0 rate difference and p-value.
  Zero discordant pairs with N>0 give p=1; empty N=0 gives null p/difference/rates.
- Paired-user bootstrap gives mean A1−A0 nDCG and a 95% percentile interval, separately
  for all users and nonempty truth. Propose **seed 20261121, B=10,000**, linear
  percentiles at `(B−1)q`; every draw carries both arms and any Control fallback.
  Each call is one window; March development and April holdout must use separate
  calls/outputs. No pooling of windows or repeated-A0 diagnostics is implemented.
- `inferential_statistics.status = "implemented_proposal_not_frozen"` identifies
  this proposed analysis. Additional nDCG endpoint inference is **exploratory**;
  no multiplicity correction, BCa/studentized interval or bootstrap p-value is implemented.
  Nonsignificance does not establish equivalence; single-user/constant-data
  percentile intervals may be degenerate without establishing population certainty.
- Empty both-valid or nonempty-truth subsets have count 0 and **JSON null** mean/
  agreement/difference, never invented 0 or NaN. All-user means still include empty truth.

`summary.json` uses schema `hw3-independent-evaluation-summary-v2`; the normalized
input envelopes remain v1. The old v1 output files are not overwritten/retagged.
Summary/stdout contain aggregates, the exact window, statistical parameters,
file/canonical digests and the actual
evaluator Python/source hashes. `per_user.json` contains private classifications,
original normalized status, asset rankings, scores and paired differences. Internal floats are unrounded;
display course metrics to four decimals in reports. No native repair/retry counts
are inferred; the evaluator itself performs no repair or retry.

## Explicitly unresolved before native-run integration

1. Joint acceptance of the pinned native journal/spool/export behavior and actual
   backend finish/error observations. Their b268b8f source schema is now inspected;
   exceptional actual-Journal verification remains unexecuted here.
2. Native projection policy acceptance, file seals and native full-protocol verification;
   `settings_sha256` preimage/serialization and actual model/tokenizer/generation pins.
3. Native Control prediction file and proof it belongs to the same window/users/
   candidates; optional native claimed-validity/fallback cross-checks are not ingested yet.
4. Full chat-template/system prompt parity and actual prompt transmission evidence.
5. Approved real truth artifact/schema and split/runtime freeze; PR #17 Mac parity
   and joint runtime confirmation remain pending. No real future-label file was opened.
6. Joint approval of the proposed statistical parameters/endpoint roles; any
   expanded multiplicity strategy, failure-example selection and native timing/token tables.

This list is not filled with guessed event fields. Existing native files must not
be rewritten to look normalized. Preserve them and use a reviewed, hash-bound adapter.

## Synthetic commands and private outputs

From the repo root; Python 3.10+ and Git are sufficient:

```powershell
python -B -m unittest discover -s hw3/tests -p 'test_*.py' -v
python -B -m hw3.tests.synthetic_evaluator_fixture --output-dir outputs/synthetic-evaluator-inputs
python -B -m hw3.evaluation.independent_eval --inputs outputs/synthetic-evaluator-inputs/inputs.json --inputs-sha256 8066491c7a2c3327ee1e5da252d87ae99862e5ca0ecdec1b43df286c74946194 --attempts outputs/synthetic-evaluator-inputs/attempts.json --attempts-sha256 0a432c9457ee9dc417248c49e7c472e6bcbee2162539ffefc6541055faf4be85 --truth outputs/synthetic-evaluator-inputs/truth.json --truth-sha256 97dc19b1b74b1a96cee5eb8fd4b4ea43683815543fe4c631d03e41f237a51640 --bootstrap-seed 20261121 --bootstrap-resamples 10000 --output-dir outputs/synthetic-statistics-march
```

Choose new output names for a rerun. The above checksums are for the **fabricated
fixture only**, not usable pins for a real run. No `PYTHONHASHSEED` or A1 selection
is performed here: candidate/alias orders are supplied and never regenerated.
Interpreter seed 0, cohort seed 42 and proposed A1 permutation seed 3101 have
different upstream roles. Bootstrap seed **20261121** is a separate local
resampling RNG setting; none of these defaults freezes an experimental protocol.

Both outputs require a new resolved directory inside the worktree, verifiably
Git-ignored and untracked, including ancestor checks. Existing runs/targets cannot
be overwritten, writes are exclusive, and CLI failures redact input content/paths.
This evaluator's inside-worktree policy is intentionally narrower than PR #16's
documented explicit-external allowance; that allowance is not inherently a defect.
Do not put real artifacts in Git. Only code, synthetic fixtures/tests and sanitized
documentation belong in review. See [verification report](../../docs/session3-independent-evaluator.md).

## Exceptional-status / recovery follow-up

The [source-pinned status and recovery audit](../../docs/session3-native-status-recovery.md)
adds native Windows normalized-fixture checks and a **Mac-only actual Journal suite**.
Current observed full-suite result: **43 passed, 15 explicitly skipped/unexecuted**
on each of native Windows Python 3.10.11 and 3.13.14. No Journal/POSIX success is claimed.
Those runs set `HW3_NATIVE_ROOT` to the clean pinned checkout for the source-only
check; without that variable, that additional method is skipped, not passed.

`audit_saved_native.py` independently reads the pinned b268b8f native exports and
event/spool evidence without importing native persistence code. It requires a full
caller-pinned inventory and completed pairs, and calculates no recommendation metrics.
Positive auditing of actual Journal artifacts awaits Chen's Mac execution; only
negative incomplete/inventory checks were exercised on Windows. This is not a
general native adapter or authentication of a producer/model.

`python -B -m hw3.tests.run_native_status_audit --native-root ... --output-dir outputs/...`
must run on Mac. It refuses native Windows before artifact creation, never substitutes
locking/durability mocks, and preserves per-case synthetic evidence. Do not count
those Windows skips as passed actual-Journal tests or use them to close protocol gates.

The [23 November independent acceptance review](../../docs/session3-independent-acceptance-review.md)
maps every PR #23 method to this PR's 15-method suite and separates PR #24 experiment
policy from PR #25's proposed Chen-only execution workflow. It records no scientific
acceptance/approval. The reported 12-test integration run is not a 15-driver receipt.
