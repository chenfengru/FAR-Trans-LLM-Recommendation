# April300 ID-Swap protocol freeze candidate

**Review pending.** This packet records the proposed protocol and the completed
historical-input and tokenizer checks. It grants no execution or truth-access
authorization. The cohort is a historical research split. Official course
benchmark status requires instructor confirmation.

## Preflight

| Gate | Result | Evidence |
| --- | --- | --- |
| Source-pinned April manifest | PASS | 300 original PR #15 users, zero overlap with March100, 763 eligible assets, 50 unique ordered candidates per user |
| Historical candidate and feature agreement | PASS | Independent builder and PR #16 agree on the ordered pools and serialized features for all 300 users, covering 15,000 rows |
| Window | PASS | Historical inputs use dates strictly before 2021-04-01. The proposed truth interval is 2021-04-01 inclusive through 2021-05-01 exclusive |
| Published Windows CPython 3.10.11 fingerprints | PASS | All four match the first published entry, covering ordered users, eligible assets, ordered Top50 pools and serialized features |
| Strict Windows provenance | BLOCKED | Original private Windows 3.10.11 run envelope and complete 12-file raw source map are outstanding. Known LF/CRLF differences remain recorded. The strict comparator has no passing receipt |
| Normalization and evaluator schema | PASS | CPython 3.10.11 with `PYTHONHASHSEED=0`. Pinned PR #18 independently accepted the 300 paired normalized inputs |
| March inference pin reuse and tokenizer preflight | PASS | CPython 3.12.12 on arm64; all ten snapshot file hashes and 39 package versions match March. EOS 151645, 600 same-row A0/A1 bindings, 967–1,431 input tokens plus 512 reserved against an 8,192-token limit |
| Model generation and truth access | BLOCKED | Zero model loads, generations and April outcome reads during preparation. Fresh execution and subsequent truth access each require authorization |

The [machine-readable specification](april300-protocol-freeze.json) records the
full SHA-256s and source revisions, including the model inventory, tokenizer,
chat template, settings, historical artifacts, normalized envelope and
aggregate prompt/token bindings. The private packet retains each slot's
mapping, feature, prompt, rendered text and token-ID digests. Private data
and approval records stay under Git-ignored `outputs/`.

## Inference contract

Use the same Qwen2.5-7B-Instruct-4bit revision as March,
`c26a38f6a37d0a51b4e9a1eb3026530fa35d9fed`, and the pinned native runner
`b268b8fa992795485dc4144a126ac2ca1587b350`. Dispatch in frozen cohort order,
A0 then A1 for each user. A0 binds `C01` through `C50` in original CBF order.
A1 uses exactly permutation seed **3101**. Both arms keep the identical
candidate positions, three numeric features and deterministic Control.
Keep this single seed and the March prompt and decoding contract fixed.

Plan exactly **600 slots**, **300 per arm**, with one durable reservation per
user-arm. Retain raw bytes, token fragments, EOS/finish status, errors,
timings, native and normalized records, and all seals. Disable repair,
automatic retries and cohort exclusions. Strict validity requires a complete
JSON array of ten distinct in-pool aliases and absence of an explicit error.
Returned status requires stop plus pinned EOS. Length or stop without EOS is
truncated and remains raw-valid if strict parsing succeeds. An explicit
error or uncertain completion is invalid. Inverse-map valid outputs to
asset IDs. For invalid sealed slots use the original asset-ID Control Top10.

**Explicit resume.** On an operational failure, stop and preserve the owned
run, logs and spool bytes. Confirm the old producer exited and its lock is
obtainable before inspecting or sealing uncertain raw spools. Verify the
contract, bundle identities, event chain and spool digests. After separate
resume authorization use the identical pinned native command and run
directory with `--execute --resume`. The journal seals any uncertain existing
reservation once as an error and dispatches only unreserved slots. A startup
failure reserves zero slots. Leave any unreserved slot pending and block
paired analysis until all 600 slots have a verified seal. Keep every failure
in the denominator once the export is complete.

## Analysis contract

- **Pre-March research question.** Can relabeling affect validity or decoded
  decisions with candidate positions and features fixed? Keep raw invalidity as
  the proposed research-primary endpoint. On all 300 paired users, report
  both arm counts/rates, the full 2×2 transition table, the discordant total,
  the paired A1-minus-A0 rate difference and two-sided exact McNemar at
  alpha 0.05, subject to approval. Report error, truncation and fallback
  counts separately from raw validity.
- **March-motivated exploratory emphasis.** Report asset Overlap@10 and
  exact ordered Top10 agreement after inverse mapping among both-raw-valid
  pairs. Report that denominator and its share of 300. With no both-valid
  pair, report the metrics as unavailable. A single alias permutation with
  fixed row positions supports a sensitivity description. March and April
  analyses remain separate, and March results do not trigger seed selection.
- **Course outcome.** Use the pinned independent evaluator
  `b8482abff60492c0104164309efed70e91349e43` on the complete saved export.
  Report fallback-inclusive nDCG@10 for both arms and A1 minus A0, with binary
  gain and IDCG from the full eligible truth. Include all 300 users, scoring
  empty truth as zero. Report the nonempty-truth subset separately with its
  realized denominator. Proposed uncertainty is an exploratory 95% paired
  user percentile bootstrap, B=10000, seed 20261121, using linear quantiles.
  Report sparse nonzero differences and treat intervals descriptively.
- **Baselines.** Use the same users, pre-cutoff history and eligible universe
  for unrestricted Starter Popularity, CBF, Latest Buy, and Latest Buy or
  Sell, plus each method limited to that user's frozen Top50. Preserve
  Starter score/tie and recency rules and constrain recency fill to the
  applicable universe. Score all eight against the full eligible truth with
  the same IDCG. No HW2 or March scores are reused.
- **Truth construction, under separate authorization.** Use the pinned
  source byte hashes, frozen 300 users and frozen 763 eligible assets.
  Apply Starter's ISO calendar day rule and full-row deduplication, exclude
  negative reconstructed transaction IDs, then retain distinct eligible
  `Buy` user–asset pairs in the half-open April interval. Retain repeat
  purchases and all empty-truth users. Check the April 1 and May 1 boundaries,
  eligibility, duplicates, repeat buys and deterministic digests on synthetic
  fixtures before any data access. Bind the saved truth to the protocol and
  normalized input hashes. Compute Top50 relevant-asset coverage (macro over
  nonempty users and micro over eligible relevant pairs) and the Top50 oracle
  using up to ten in-pool relevant assets against full eligible IDCG. Score
  the oracle zero for empty truth. Truth, coverage and oracle are evaluation
  outputs and have no input to inference.

The cohorts and outcome windows are disjoint between March and April. April
pre-cutoff inputs include March history, and earlier HW2 June histories may
contain April observations. There is no global access log establishing
untouched holdout status.

## Review and authorization

- [ ] Yuqi verifies aggregate/source pins, normalized input and native storage
  contract, and accepts the primary endpoint and abnormal-status accounting.
- [ ] Instructors confirm the research split, any official-course distinction,
  exposure wording, course baseline rules and planned interpretation.
- [ ] Record a strict Windows comparator receipt or the explicit acceptance
  of the outstanding aggregate-only provenance limitation.
- [ ] Record separate explicit authorization for the 600-call run on the
  local Metal-capable host. Bind the private authorization to the exact
  machine-spec SHA-256. The private launcher requires nonempty
  `team_approval_reference`, `instructor_approval_reference`,
  `execution_authorization_reference` and `provenance_decision_reference`,
  `protocol_spec_sha256`, `authorization` set to
  `APRIL300_600_CORE_CALLS_APPROVED`, and `provenance_decision` set to
  `strict_comparator_passed` or
  `aggregate_only_limitation_explicitly_accepted`. Archive the actual
  underlying approvals locally. The launcher checks their recorded references;
  reviewers must verify the approvals themselves.
- [ ] After a complete export, separately approve truth access and verify
  the truth and baseline adapters on synthetic fixtures before evaluation.
