# Session 3 independent evidence and policy review

**23 November 2026. Static review / handoff verification only. No scientific acceptance or execution approval granted.**

## Pinned materials and evidence levels

- PR #17 `feb1385b2ab2d63321d9b0e1493d5eb1f3eda1f7`, including Chen's
  [full-envelope request](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/17#issuecomment-7084633380).
- PR #18 `b8482abff60492c0104164309efed70e91349e43`, latest discussion/review and
  the original 15-method Mac suite. Native implementation is pinned to `b268b8f`;
  evaluator core remains `9a29335`. This review edits no executable implementation.
- PR #23 `5c01d8b198b8370c6a9850a90cf94a4445ef6b79`, dependent on PR #18.
  [Exact test-only source](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/blob/5c01d8b198b8370c6a9850a90cf94a4445ef6b79/hw3/tests/test_pr18_native_contract.py).
  Git blob `25c35b9e8c280548b739d74201b953f21e27375e`, raw published SHA-256
  `a92811918a0c2a5edd2b360fc38c459ebf860ce6c86927d554c9299456808d89`.
- PR #24 `2537e81d2939c26d49d4e39e110c228badd2dd0f`, April300 candidate.
- PR #25 `758c538b52aefdae125d3d763a675135a5582fea`, dependent authorization-only v2 amendment.

**Independently checked now:** original Windows envelope integrity and private
release download (separate PR #17 report); static source/method enumeration and
the crosswalk below; current policy documents/validator source and public decision
records. No Mac tests, model run, source builder, authorization launcher, real
truth adapter or real score calculation was executed. Previously completed Windows
tests were not repeated for this documentation-only review.

**Teammate-reported:** PR #23 describes 12/12 integration passes on Mac Python
3.10.11 and 3.12.12 against evaluator b8482ab; the older 140/140 combined result
used evaluator 9a29335. PR #25 describes 28 amendment tests and 122 full-suite
passes on both runtimes. These are local execution reports, not our independent
reruns or proof that the 15-method driver ran.

**Pending:** original 15-method driver logs/receipt, full saved-artifact review,
recipient verification of the newly delivered Windows envelope, strict source
and cross-platform comparator receipt, and user decisions on scientific acceptance.
No original 15-driver receipt was accessible in the checked PRs, release list or
local handoff outputs. This does not assert it cannot exist on Chen's machine.

## Original 15-method acceptance suite: exact identifiers

The b8482ab suite `hw3/tests/test_native_journal_recovery.py` has the following
15 methods. Its locally observed source-byte SHA-256 is
`98039cb3d9b146529c7854511bfa6754dcf771d339f9ecb9aaa18f1daa4cd04e`.
These identifiers define the crosswalk, not a passing-test claim.

| ID | Exact method / distinguishing assertion |
| --- | --- |
| M1 | `test_saved_status_matrix_actual_native_exports_match_independent_reader` — 15 status cases; independent full saved-native reader; expected 30 records |
| M2 | `test_completed_execute_resume_starts_no_worker_and_changes_no_artifact` — completed `execute` does not construct a worker |
| M3 | `test_worker_error_timeout_valid_text_abort_then_only_unreserved_resume` — forced timeout/transport failure with valid-looking retained text; abort then exact unreserved resume |
| M4 | `test_startup_failure_reserves_nothing_and_keeps_original_startup_evidence` — startup failure, zero reservations, later completion with prior evidence preserved |
| M5 | `test_reserved_complete_terminal_is_uncertain_and_never_regenerated` — uncertain reservation keeps terminal bytes but becomes error/Control |
| M6 | `test_reserved_before_dispatch_consumes_slot_without_inventing_raw_spool` — absent raw file remains absent |
| M7 | `test_partial_torn_spool_bytes_survive_recovery` — torn-tail bytes preserved |
| M8 | `test_before_reservation_publication_dispatches_nothing_and_can_resume` — failure before publication, no dispatch |
| M9 | `test_after_durable_reservation_or_seal_replay_never_duplicates_attempt` — after durable publication/before memory update |
| M10 | `test_interrupted_final_export_resumes_without_generation` — finish export from sealed attempts only |
| M11 | `test_real_producer_lock_blocks_recovery_before_any_spool_read` — real lock blocks read/seal |
| M12 | `test_duplicate_reservation_and_old_attempt_identity_are_rejected` — no duplicate reservations or old-slot reuse |
| M13 | `test_saved_missing_duplicate_pair_copies_rejected_before_truth_or_scores` — saved-derived missing/duplicate copies reject before truth/scoring |
| M14 | `test_unstopped_producer_exception_leaves_pending_without_read_or_seal` — cannot read/seal while shutdown unconfirmed |
| M15 | `test_checksum_bound_reader_rejects_tampered_copy_without_touching_original` — trusted inventory + independent reader, tamper only a separate copy |

## PR #23: individual 12-to-15 crosswalk

The 12 methods are statically present, not independently executed here. A row
means **assertion overlap**, not equivalence, full M-ID coverage or a pass of the
original method. Native replay plus calls to independent strict checks is useful
evidence; it is not the same as running `audit_saved_native`.

Static validation checked all 12 row names and all 15 M-ID names against the
actual Python ASTs, Git blob/raw source hashes, both published protocol/policy
document digests, blank execution-template fields and local documentation links.
It imported/executed neither reviewed native tests nor the authorization validator.

| PR #23 exact method | Related original methods | Static coverage and remaining distinction |
| --- | --- | --- |
| `test_A_stop_eos` | M1 | Normal EOS/strict JSON. Does not cover the full status matrix or independent saved-native reader. |
| `test_B_malformed_duplicate_out_of_pool` | M1 | Three strict-invalid output categories after normal completion; not empty/no-token or unknown-finish cases. |
| `test_C_length_complete` | M1 | Complete JSON with length/no-EOS is raw-valid/native-incomplete. Length coinciding with EOS is not explicit. |
| `test_D_length_partial` | M1 | Partial length-cutoff JSON falls back; no torn-write recovery. |
| `test_E_stop_without_eos` | M1 | Both complete and partial stop-without-EOS text; still not all 15 matrix observations. |
| `test_F_error_with_strict_text` | M1; related to M3 | Direct returned result with an explicit worker error, despite parseable text. Does not itself inject parent WorkerFailure, abort, then resume only unreserved routes. |
| `test_G_hard_timeout_and_partial_spool` | Partial M3; related to M7 | Actual watchdog with a spawned fake worker, partial spool and confirmed process exit, then resume. Strong complementary coverage; not valid-looking full text under forced timeout or a torn spool tail. |
| `test_H_interrupted_with_terminal_spool` | M5 | Reserved full terminal becomes an error on recovery, not regenerated; terminal and parent-error evidence checked. |
| `test_I_startup_failure_and_unreserved_arm` | Partial M4/M13 | Startup failure, no reservations/complete export, missing records rejected by `validate_attempts`. No later startup-recovery completion; no duplicate-pair negative test or explicit before-truth/scoring trap. |
| `test_J_resume_preserves_sealed_bytes` | Partial M2; related to M9 | Existing sealed attempt and completed `drive` resume preserve non-lock file bytes. Does not assert completed `execute` avoids worker construction, or inject a crash immediately after reservation/seal publication. |
| `test_K_alias_shaped_control` | M1 fallback; related to M3 | Guards the native decoder against being called on error fallback and checks independent asset-space ranking. Valuable namespace-collision coverage, not all recovery paths. |
| `test_L_tampered_hash_identity_spool_and_mapping` | Partial M15; identity checks related to M12 | Wrong result identity, input/mapping pins and modified spool reject. Not a duplicate/old reservation test, and does not run the independent checksum-bound reader on a separate tampered copy; its temporary fixture spool is intentionally modified. |

### Coverage that cannot be inferred from the 12/140 counts

- M1's explicit empty-output/no-token, unknown-finish and length+EOS cases are
  not explicit methods/cases in the new 12-test patch. The full independent
  saved-native event/spool/inventory audit is not called there.
- M6, M7's torn-tail condition, M8, M9's exact crash boundary, M10, M11, M12's
  reservation rejection and M14 remain distinct requirements not demonstrated by
  this patch alone. Older main tests may cover related behavior, but their exact
  IDs/logs must be supplied before assigning acceptance credit.
- M13's duplicate-pair and before-truth/scoring assertions and M15's separate-copy
  independent reader check are not replaced by general native replay or aggregate
  passing counts.

**Conclusion:** PR #23 is a useful test-only integration contribution and adds
real fake-worker watchdog coverage complementary to the original suite. It is
not evidence for “15/15 passed.” Neither its reported 12 nor the earlier reported
140 should be relabeled as the original 15-driver receipt. Static review grants
no production-code, policy or scientific approval.

## Missing evidence request (no unnecessary reruns)

[Specific original-receipt/log request posted on PR #18](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/18#issuecomment-7100129165).

First request an **existing** original driver receipt/logs; do not ask Chen to
repeat a completed run merely because its artifacts were not attached. Required:

1. `receipt.json` with separately communicated SHA-256, full `test-log.txt`, exact
   test IDs, failure/error/skip counts, command and environment (Python build,
   macOS/architecture, hash seed, offline flags).
2. Native b268b8f, evaluator core 9a29335, updated PR #18 test/reader source pins,
   Git blobs/raw byte hashes, and any test-only patch/fixture changes. Distinguish
   the older 140-test composition from the newer 12-test b8482ab composition.
3. Complete ignored per-case inputs, contracts/bundles, journal events, raw spools,
   native/normalized exports, and inventories, including expected-incomplete
   negative cases. No user/asset records or per-user hashes in public comments.
4. Actual driver success without skipped acceptance methods, or an honest
   failed/unexecuted result. A synthetic callback run does not measure real MLX
   exceptional finish observations or certify hardware power-loss durability.

Only if the original receipt does not exist should the prepared model-free Mac
driver be run against the pinned implementations. Do not install compatibility
environments, load models or use real labels for this acceptance work. Current
independent execution evidence remains the previously run Windows **43 passes /
15 explicit skips per runtime**; those tests were not repeated this review.

PR #23 defaults to temporary fixtures removed by cleanup. Its optional
`HW3_SYNTHETIC_CONTRACT_EVIDENCE` output records hashes, not a retained complete
raw folder. Missing original logs/bytes must be reported as missing; a new run
would be new evidence, never a reconstructed original receipt.

## PR #24 versus #25: experiment policy versus authorization

Reviewed protocol candidate SHA-256:
`e7fc91710a4fb889490847b9573927492a43ac274fa1b12f1b914a81f0bd132f`.
Reviewed v2 authorization-policy SHA-256:
`09cec7e637cae9664a0fd0c6eb106cb71361e7c42c0c1b40a5f891db6834a70d`.

| Subject | PR #24 candidate | PR #25 v2 proposal / independent disposition |
| --- | --- | --- |
| Native vs raw validity | Returned = stop+EOS without error. Complete strict JSON may be valid under length/stop-without-EOS. | Experiment rule unchanged. Native completion is not raw validity; actual exceptional receipt remains pending. |
| Errors/timeouts/uncertain completion | Invalid even with valid-looking text. Control is original asset-ID Top10; no second inverse map. | Unchanged. Separate operational failures from JSON/ID-binding format errors; do not attribute hardware failures causally to aliases. |
| Recovery | Stop; confirm producer exit/lock; verify seals; separately authorize same-run resume. Only unreserved slots dispatch; uncertain reserved slot seals once as error. | Unchanged. V2 launcher is fresh-run-only; it does not itself authorize resume. No automatic retry/repair or sealed-slot regeneration. |
| Denominator | All 300 users / 600 A0+A1 slots accounted for before paired analysis; no fabricated missing records or shrinking users. | Unchanged. Keep failures/fallbacks. Truth access follows complete sealed predictions and a separate authorization. |
| Cohorts/endpoints | March development separate; limited April historical holdout; no pooling/April-driven tuning. Research raw-invalidity exact McNemar alpha .05; course all-user fallback nDCG; bootstrap B=10000/seed=20261121 exploratory. | Unchanged. Historical exposure and non-equivalence limitations remain. |
| V1 execution workflow | Private original launcher requires team/instructor/execution/provenance references. | V2 replaces authorization only: Chen is sole local historical-April execution authorizer; Yuqi/team review optional for execution. It does not imply Yuqi's scientific acceptance. |
| Instructor scope | Original checklist requests confirmation. Later guidance comment reports no objection to historical use excluding official final/hidden outcomes. | Uses truthfully typed **user-reported guidance**, not invented written April approval. Must stop if scope cannot be established or an applicable course rule requires approval. This review does not adjudicate those facts. |
| Provenance | Strict receipt or explicitly accepted limitation. Chen accepts aggregate-only limitation for April only. | Policy explicitly records `strict_windows_comparator_passed=false`. A permission/waiver does not change source-byte mismatches into verified strict parity. |
| Actual permission | Not supplied by the candidate or old provenance comment. | Still **NO-GO** until a later, distinct Chen PR #24 execution comment binds both digests and exactly 600 slots; template execution reference/value are blank. No authorization is supplied by this review. |

Static inspection of v2 `verify_authorization` confirms author/account/PR reference
checks, pinned guidance/provenance body hashes, distinct references, exact execution
text/digests and a later execution timestamp. No validator/launcher was executed
here, and this is not a full runtime/security certification of the launcher or
private packet. The 28 amendment/122 HW3 pass counts remain Chen-reported.

The reviewed v2 policy currently pins the aggregate-only disposition and strict
parity=false. If a later strict receipt changes that factual disposition, version
the policy truthfully with new reviewed digests; do not silently flip a field or
reuse an old authorization against changed evidence.

## Three decisions that must not be conflated

1. **Execution permission:** under proposed v2, a genuine scoped Chen decision
   and validated launch record. It does not grant April truth access or official
   final-data permission. Draft code/authority to authorize is not the decision.
2. **Strict cross-platform verification:** a complete original-envelope/source-map
   comparison and actual passing receipt. The Windows envelope is now privately
   delivered with independent round-trip integrity checks, but receiver verification
   and the strict comparator remain pending. Aggregate agreement is a separate level.
3. **Yuqi's scientific acceptance:** user-owned evaluation of methodology,
   provenance limitations and claims. Chen's limited-provenance acceptance and
   optional-review execution workflow cannot sign this on Yuqi's behalf. **No such
   acceptance or unresolved-policy approval is recorded by this document.**

The current candidate is **April300 × A0/A1 = 600 slots**, not the earlier **820**
combined March/April/repeatability proposal. March is development-only and reported
already analyzed; this review reads no March outcome files and reuses no real scores.
The official final benchmark remains excluded. No teammate branch/source was
modified, PR merged, model loaded, new label inspected or real score calculated.
