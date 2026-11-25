# April300 independent verification — permitted subset verified; full replay pending

**Updated 25 November 2026. Status: label-free evidence subset verified and fixed renderer accepted synthetically; complete user-level prediction and label-bearing scoring replay PENDING.**

This is not a repetition of the April experiment, an acceptance of local claims,
or permission to use official final data. No inference or real-label read occurred.

## 25 November follow-up — independent acceptance of delivered scope

Read the latest bodies, comments and reviews on #26, #28, #30 and #32. #26 is
now merged at `39bea3b000a4685fba045630f655b357deaca6fc`, with final source
head `ccf7585512b366372ca28ceed66996ae8300fef3`; #28 is merged at
`7c42014833e80fd84c1cb3e47809065670f1f75d` with its original head unchanged.
#32 remains open at `6c556d09b64ea32af6371b46ed5ea979aec5e569`; its README-only
status summary attributes local results and preserves independent-replay limits.
These repository state changes do not constitute independent result acceptance.
This follow-up updates the existing #30 branch without rebasing or changing
frozen artifacts. The 24 November source review and expected-failure record below
remain historical evidence, explicitly separate from the new acceptance.

### Package integrity and safe extraction — PASS for the delivered subset

Downloaded both assets from the authenticated
[label-free evidence Release](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/releases/tag/april300-independent-verification-label-free-2026-11-25-v1)
after confirming the repository is private and this account has collaborator access.

| Asset | Bytes | Independently computed SHA-256 |
| --- | ---: | --- |
| `april300-package-a-label-free-subset.zip` | 461950 | `6121c4bf7ba85aa3583217a1f2cc4016458ce0f42b2c6f4c478f140063592c28` |
| `april300-package-a.SHA256SUMS` | 75102 | `791474ff907c5a96c554c8017df930227148264a4fe6257d202628473d25c05f` |

The external inventory is byte-identical to the ZIP's `SHA256SUMS`. Its **425
payload files** exactly cover the archive, apart from `SHA256SUMS` itself:
**426 regular files, 1,762,032 uncompressed bytes**. Every payload digest was
verified before extraction and again from the extracted bytes, with exact file-set
equality. Pre-extraction checks excluded unsafe absolute/drive/traversal names, Windows reserved
names/alternate streams, links/special files, duplicate or case-colliding paths,
file/directory collisions and encryption; extraction had explicit count/size bounds.
The destination was fresh, existing files were never overwritten, and no archive
content was executed. Downloads, originals and receiver audit/test receipts are
retained under Git-ignored `.local/april300-label-free-20261125-verification/`.

### Original 15-test Mac evidence — verified artifacts, not test re-execution

- Original receipt SHA-256 is
  `a5fa6042897ecfe393e46384197599d9eadb76082e7a72568103ae8c03688033`;
  original log SHA-256 is
  `037ce3d30c17b76c79246d851cb924232a9ffe32a4a639a35ad0ebc573917541`.
  Both match the previously communicated pins and package inventory.
- The receipt's **410-entry** `artifact_sha256` map exactly matches all retained
  files below `native-mac-synthetic/`, excluding `receipt.json` itself. The log
  records **15 tests, OK**; all 15 unique method IDs match the AST of the pinned
  `ActualJournalRecoveryTests` source and their retained test directories.
- Receipt environment: Mac arm64, CPython **3.10.11**, `PYTHONHASHSEED=0`,
  zero failures/errors/skips. It records synthetic callbacks/stub tokenizer,
  no loaded model frameworks, zero model generations, no real labels and no
  recommendation scores. This is the specific 15-test driver, not PR23's 12 tests.
- Verified **28 source pins against immutable Git object bytes**: 21 native files
  at `b268b8fa992795485dc4144a126ac2ca1587b350`, three evaluator-core files at
  `9a29335f909beaa9f93e5751957097928de7c2e0`, and four audit/driver/support/test
  files at the original review base `b7a9f833e794fd98f23d79130efad27a609ab583`.
  The native/core blob IDs and raw SHA-256 values match. Receiver reader source
  was checked against those pins (Windows checkout newline differences were
  normalized in memory only for that receiver-source check; no originals changed).
- Used the independent saved-native reader on **synthetic saved artifacts only**:
  **16 completed runs accepted**, totaling **90 records, 88 spools, 61 raw-valid,
  63 native-complete and 29 original asset-ID Control fallbacks**. The retained
  tampered copy was rejected against its original run's pinned inventory, and the
  retained incomplete run was rejected for missing native exports. Original hashes
  were unchanged before/after this read-only audit.

The exact historical methods, all in
`hw3.tests.test_native_journal_recovery.ActualJournalRecoveryTests`, are:

```text
test_after_durable_reservation_or_seal_replay_never_duplicates_attempt
test_before_reservation_publication_dispatches_nothing_and_can_resume
test_checksum_bound_reader_rejects_tampered_copy_without_touching_original
test_completed_execute_resume_starts_no_worker_and_changes_no_artifact
test_duplicate_reservation_and_old_attempt_identity_are_rejected
test_interrupted_final_export_resumes_without_generation
test_partial_torn_spool_bytes_survive_recovery
test_real_producer_lock_blocks_recovery_before_any_spool_read
test_reserved_before_dispatch_consumes_slot_without_inventing_raw_spool
test_reserved_complete_terminal_is_uncertain_and_never_regenerated
test_saved_missing_duplicate_pair_copies_rejected_before_truth_or_scores
test_saved_status_matrix_actual_native_exports_match_independent_reader
test_startup_failure_reserves_nothing_and_keeps_original_startup_evidence
test_unstopped_producer_exception_leaves_pending_without_read_or_seal
test_worker_error_timeout_valid_text_abort_then_only_unreserved_resume
```

This verifies delivery, byte integrity, source/test identity and saved-synthetic
consistency. **The original Mac suite was not re-executed**, and no native
locking/durability/OS-kill certification or actual-model abnormal-generation claim
follows from the read-only audit.

### Cross-platform evidence — strict refusal retained; functional receipt verified

Verified `strict-command-summary.json`, `strict.exit-code`, stdout and stderr.
Exit code is **2**, stdout is exactly
`Comparison refused: Run pin mismatch: source_code_sha256`, stderr is empty,
and the summary records no comparator output. The comparator source hash matches
the immutable reviewed source. The saved source-byte summary reports **5 exact,
7 LF/CRLF-only, 0 unexplained** differences. Its referenced original source audit
and full strict-command receipt are hash references, not delivered underlying files.
Thus **strict raw-source parity did not pass**, and was not rerun here.

The separately inventoried `ordered-payload-receipt.json` has SHA-256
`2e74172e65289fbbe42f7f0b9fe937c63d1bb65bcd1e6fa807a55d904a0990bf`.
Checked its March **100/100** and April **300/300** accounting separately:
matching ordered users, eligible universes, ordered pools, serialized features and
all four cohort fingerprints; **5,000 + 15,000** ordered feature rows, with zero
recorded membership/order/feature/binary64 retrieval differences. It explicitly
records `strict_comparison_passed=false` and `raw_csvs_opened=false`.
The receipt and its internal consistency are now independently verified artifacts;
the **underlying 400 user-level saved payloads are not in this package**, so their
comparison remains the producer's saved result, not an independently repeated
400-user comparison. March and April were not pooled for inference or scoring.

### Renderer fix — independently executed fixed-version acceptance

The [fix record](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/26#issuecomment-7160466716)
identifies renderer commit `013cc1dbb8a0a4cad862f827afba7618efbbab26`
and test commit **`ccf7585512b366372ca28ceed66996ae8300fef3`**. Reviewed that
diff from the defective head: optional numbers/rates retain an explicit undefined
display, no-shared-assets movement is described as undefined, and defined metrics
keep their numerical precision. Metrics and original experiment files are unchanged.

Created a separate clean detached worktree at the exact fixed head and executed
the following command **once per existing interpreter**, each in a fresh process:

```powershell
$env:PYTHONHASHSEED='0'
python -B -m unittest -v hw3.tests.test_april300_label_free
```

| Existing interpreter | Fixed-head result | Retained receiver log SHA-256 |
| --- | --- | --- |
| CPython 3.10.11 | **21 passed; 0 failures/errors/skips** | `ed2027404a8d20e08ef0f7def96ab5b40cc43062b8b5d15f442702cb124738d9` |
| CPython 3.13.14 | **21 passed; 0 failures/errors/skips** | `8cd8b33b168e18ede0bf3a4a47290e05a2884e6afdf5d05d25b8cc5f096b3ca1` |

Both runs include `test_report_handles_zero_both_raw_valid_users`,
`test_report_handles_valid_but_disjoint_top_tens` and
`test_report_preserves_defined_metric_precision`. Source checkout was clean
before/after. **The renderer fix is accepted for this synthetic scope.** The original
`individual/xiayuqi/hw3/test_april_results_review.py` is unchanged and still pins
defective `89b409f`; its historical expected failure is neither removed nor counted
as fixed-head acceptance. The earlier 41 portable passes per interpreter remain
their own dated record; no unrelated suites were rerun for this follow-up.

### Scope update and remaining gates

The [new owner authorization](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/28#issuecomment-7160753109)
conditionally extends the original local-only scope to Yuqi's one-time historical
April300 handoff via a verified-private Release. It **does not attest that course
and dataset permissions for sensitive transfer have already been established**.
The delivered subset's README explicitly withholds original user-level inputs,
maps, rankings, spools, journals and truth. Those permissions and complete delivery
remain pending; no label-bearing access is accepted by this report.

Verified the frozen protocol JSON digest
`e7fc91710a4fb889490847b9573927492a43ac274fa1b12f1b914a81f0bd132f`,
the original #26 aggregate/report/test-log digests and analysis source pins.
`per_user_private.json` is referenced by the original integrity receipt but correctly
absent from this subset. The original aggregate files are now received and hashed;
their claims about the **real** 1,825-file inventory, 1,201-event journal, 600 slots,
1,392 pre-resume files and original interruption remain producer-audit claims until
the underlying permitted bytes can be independently checked.

**Accepted:** package integrity/completeness for this 425-file subset, original
15-test evidence and saved-synthetic audit, strict-refusal/functional receipts at
their stated evidence level, and the fixed renderer's 21-test runs on both interpreters.
**Pending:** complete user-level prediction/operational replay, independent 400-user
payload comparison, label-bearing transfer permissions, truth construction and
12-method real scoring. No real scores were calculated, no models run, no compatibility
environment installed and no PR merged by this verification.

## Initial review record — 24 November 2026

The sections below retain the earlier review and its then-unavailable evidence.
The follow-up above supersedes missing-artifact, access-scope and renderer status
only for the specifically delivered and tested scope.

### Records and exact versions originally reviewed

| Record | Reviewed version / role |
| --- | --- |
| [PR #24](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/24) | `2537e81d2939c26d49d4e39e110c228badd2dd0f`, protocol and later inference completion records |
| [PR #25](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/25) | `758c538b52aefdae125d3d763a675135a5582fea`, inference authorization only |
| [PR #26](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/26) | `89b409f337ab9c0330a6a7f8be27db9610bbca20`, five-file label-free implementation/tests/methodology |
| [PR #27](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/27) | `91dec484efb37c639189513741c853e58262f5ab`, eleven-file synthetic accuracy/baseline/truth/coverage pipeline and report draft |
| [PR #28](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/28) | `23858ae682e0ec2dc5984ea39f8ad9ac3ee4d476`, four-file separately authorized historical scoring entry point/report/tests; exact parent is PR #27 |
| PR #29 | `0966db310839fa447d45be3e973b54d86db7669f`, later post-hoc exploratory extension; excluded from this review/replay |

The new review branch starts at main `b7a9f833e794fd98f23d79130efad27a609ab583`.
Separate detached worktrees were used for source review and portable tests;
teammate source/branches and existing local work were not edited. No compatibility
environment was installed or invoked. #26 is a separate draft against main;
#28 is stacked on #27. The historical scorer pins its exact parent, so moving it
to another composition/rebased main cannot be presumed valid without re-audit.

Evidence-limited COMMENT reviews were published on the pinned heads:
[PR #26](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/26#pullrequestreview-6044024732),
[PR #27](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/27#pullrequestreview-6044024738),
and [PR #28](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/28#pullrequestreview-6044025130).

## Initial provenance updates

- Chen issued a [standalone 600-slot inference decision](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/24#issuecomment-7103330674),
  followed by [prediction completion evidence](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/24#issuecomment-7110403730).
- Chen reports 600 sealed slots / all 300 user pairs, 599 raw-valid/native-complete
  outputs and one A1 low-battery operational error with original Control fallback.
  Resume reportedly dispatched only 140 unreserved slots, preserving 1,392 prior
  hashes and the final 1,825-entry inventory. These are **producer-reported here**.
- The [dated provenance/test update](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/24#issuecomment-7103020865)
  reports receipt of the original Windows envelope, strict comparator **exit 2** on
  seven LF/CRLF raw-source differences, separate functional saved-payload equality
  for 100+300 users, and recovery of the **specific 15/15 Mac driver receipt** with
  410 files. This supersedes the earlier missing-receipt wording, but the private
  artifacts have not been independently downloaded/verified in this task.
- A [separate historical scoring decision](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/27#issuecomment-7111799152)
  now exists for Chen's local Mac/Codex. #28 reports that historical scoring is
  completed. Old prediction-stage statements saying truth/scoring is not yet
  authorized are dated phase records, not the current status of Chen's local run.

## Initial private bundle and access-scope findings

At the initial review, no complete April prediction/scoring bundle was accessible in the release list or
available local handoff folders. The releases contained only the original selection
file, original Windows historical-input envelope and older HW2 handoff. None is the
April A0/A1/native-log/truth/baseline/scoring packet. Local evaluator outputs contain
only prior synthetic examples. No April artifact was downloaded or extracted, and
no checksum/receipt-only metadata was substituted for the missing bytes.

One [complete handoff request was posted on PR #28](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/28#issuecomment-7138545490).
It asks for frozen inputs/maps/Control/candidate-order/A0/A1 predictions, native
logs/seals/interruption evidence, 12-method baselines/scoring inputs and outputs,
configuration/source/environment receipts, full checksum inventories, the strict
and functional cross-platform evidence, and the original 15-test Mac artifacts.
No model weights or official final data are requested.

**Scope is an independent gate.** The recorded #27 decision authorizes a local
Mac/Codex operation, not this reviewer's cross-host access, and expressly excludes
uploading sensitive raw/user-level data/truth to GitHub. Therefore a new explicit
private-transfer/recipient/historical-April-use statement must reconcile that
restriction **before a label-bearing private Release is uploaded or read**. If
part of the request cannot be shared under the confirmed scope, it must be listed
as missing, not inferred/filled. Repository read permission is not label-use scope.

The request separates label-free and label-bearing partitions. On a future allowed
delivery, first verify the authenticated release/external archive digest, use a fresh
ignored destination, reject path traversal/absolute/drive paths, links and duplicate
or case-colliding entries, bound extraction size, and verify inventories without
overwriting original downloads. Keep labels unopened until scope is confirmed.
No extraction-success claim is made here: there is no April archive to extract yet.

## Initial independent checks actually executed

Only invented fixtures were used. The detached source revisions were unchanged.

| Suite | Native Windows CPython 3.10.11 | Native Windows CPython 3.13.14 |
| --- | ---: | ---: |
| PR #26 `test_april300_label_free` | **18 passed** | **18 passed** |
| PR #27 baseline tests | **8 passed** | **8 passed** |
| PR #27 truth-adapter tests | **8 passed** | **8 passed** |
| PR #27 coverage/oracle tests | **7 passed** | **7 passed** |
| New pinned renderer regression | **1 expected failure** | **1 expected failure** |

Thus **41 portable tests passed per interpreter**, with one separately recorded
expected-failure regression. The regression is not an acceptance pass. The PR27
full accuracy handoff and PR28 entry-point modules import POSIX `fcntl`; those
integration/lock/authorized-entry-point suites were **not executed on Windows**.
No filesystem/persistence mocks, model calls, compatibility installs or historical
data reads were substituted to make them pass.

Commands used from the appropriate detached source worktrees:

```powershell
$env:PYTHONHASHSEED='0'
# PR26 89b409f:
python -B -m unittest -v hw3.tests.test_april300_label_free
# PR28 23858ae, using unchanged PR27 portable adapters:
python -B -m unittest -v hw3.tests.test_april300_baselines hw3.tests.test_april300_truth_adapter hw3.tests.test_april300_coverage
# This review branch; exact clean PR26 checkout required:
$env:APRIL_LABEL_FREE_REVIEW_ROOT='PATH/TO/CLEAN/89b409f-CHECKOUT'
python -B -m unittest discover -s individual/xiayuqi/hw3 -p test_april_results_review.py -v
```

The same commands were executed with the existing exact Python 3.10.11 executable;
the default `python` was 3.13.14. No experiment, model preflight, actual saved-run
analysis CLI or authorization/scoring launcher was rerun.

## Initial source-review findings

### PR #26 — label-free audit

Source consistently validates paired users, source/file pins, raw spool/event
inventory and recovery slot 459, then joins native operational evidence with
independent strict parsing. All 300 enter validity; consistency filters only
both-raw-valid pairs. Explicit errors use the original asset-ID Control. Shared
asset movement is conditional on being shared, not a measure for dropped/entered
assets or independent token-level inference. Added tests passed synthetically.

**Reproduced defect:** `analyze` correctly returns null overlap/position/movement
means when the both-valid subset is empty, but `chinese_report` uses unconditional
float formatting (`:.6f`/`:.3f`) for these fields and raises `TypeError` on None.
The pinned synthetic regression expects successful undefined-value rendering and
is marked `expectedFailure`. This does not invalidate a reported actual subset
of 299, but the renderer needs null-safe formatting and a regression before
general acceptance. Teammate sources were not fixed/edited here.

Actual original 600-slot audit remains blocked on the private bundle. Source
inspection and 18 synthetic passes do not independently verify real rankings,
McNemar, histograms, 1,825 files or resume evidence.

### PR #27 — accuracy semantics

The source and 23 portable passes support original Starter ISO-day/full-row-dedup/
negative-ID/Buy-eligibility/repeat rules, full eligible truth including out-of-pool
positives, fixed cohort order and empty users. Baselines use pre-cutoff history and
the full CBF profile before constraining the scored universe, original tie/recency
rules and in-scope popularity fill. The misleadingly named Latest Buy or Sell
retains the original Starter's all-retained-event-kind behavior, including Transfer.

All 12 methods are named explicitly. Utility retains the full cohort/fallbacks;
both-valid consistency and nonempty truth have different masks. IDCG is full truth;
the Top50 oracle bounds only the eight candidate-constrained methods, not the four
unrestricted baselines. Unrestricted Latest Buy exceeding a Top50 oracle is not
an implementation violation. The A0-Control comparison is information-matched;
richer Starter references are not claimed information-identical. Planned inference
remains paired A1−A0 B=10000/seed=20261121, with exploratory interpretation.

`april300_accuracy_handoff.py` imports fcntl; its 9 integration tests and full
12-method demo were not run here. Its synthetic/verify-only CLI is distinct from
the real-data gate. Its in-memory `evaluate_accuracy` assumes its caller has
authorized truth access and verified the complete saved evidence; it is not a
standalone provenance or permission check.

### PR #28 — historical scoring gate

Static review verifies a separate exact #27 authorization reference, account,
timestamp and body-digest check; exact PR27 parent; Mac Python3.10.11/offline/seed0;
clean source and synthetic-attestation gates; sealed predictions before the first
CSV grant; four raw CSV hashes before label construction; full 300/763 scope;
preserved fallback; and pre/post source/prediction/CSV rechecks. No validator,
launcher, model inventory or private actual attestation was executed/read here.

The code is tied to the original registered-worktree layout, source/data provenance,
POSIX read locks and ownership. It should not be silently bypassed to replay on a
new Windows extraction path. A subsequent independent portable replay needs its own
explicitly allowed immutable-archive/pinned-consumer context, without claiming
the original Mac entry point ran. Positive deployed-gate correctness and actual
receipt/log/file integrity remain unverified until the authorized private packet.

**Handoff restriction:** its source permission is still local to Chen's Mac and
contains the GitHub-upload exclusion; a private repo is not automatically an
exception. Clarify before sharing historical truth, rather than silently broadening
the original comment or changing its pinned body digest.

## Reported April results — NOT independently recomputed here

These are quoted from [Chen's PR28 source-review/report](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/28#issuecomment-7112340965),
not inferred from downloaded artifacts or accepted as a verified result:

- Full prediction cohort 300 / 600 slots; 299 both-raw-valid pairs; one original
  interrupted A1 Control fallback. Label-free asset overlap approximately .323411,
  one exact-order agreement, no observed alias-format failure claimed.
- Historical scoring reports 48 nonempty / 252 empty-truth users. All-user means:
  matched Control .0578, candidate order .0573, A0 .0262, A1 .0190.
- Reported A0-Control mean −.03160; A1−A0 mean −.00724 with exploratory all-user
  95% interval [−.01944,+.00406]. These values are **producer reports only**.
  Do not turn ranking sensitivity into demonstrated utility degradation/equivalence.
- Reported one fallback belongs to an empty-truth user; that per-user fact was
  not inspected/verified here. Never drop or replace the user on that basis.
- Strict cross-platform comparator reportedly exited 2 on source-byte pins; the
  separate functional 400-user saved-payload check reportedly matched. Original
  15-test Mac receipt reportedly exists; full artifacts are requested, not rerun.

The negative A0-v-Control result must remain visible if independent replay confirms
it. Additional contrasts or uncertainty beyond the frozen plan remain exploratory;
PR #29 is deliberately deferred rather than used to choose better parameters.

## Pending complete independent acceptance / next allowed work

1. Obtain the remaining permitted complete user-level April bundle and original
   checksums; confirm sensitive-transfer permissions under the conditional owner
   scope. The delivered subset, original 15-test artifacts and comparison receipts
   are verified as described in the follow-up; underlying comparison payloads remain absent.
2. Verify originals/seals/authorization/source versions first. Audit label-free
   raw validity, fallback and ranking consistency before opening any historical truth.
3. Only under confirmed historical-April access, independently reconstruct/validate
   labels where permitted and recompute all 12 methods' nDCG, raw validity/McNemar,
   both-valid consistency and the specified paired bootstrap, retaining all 300,
   empty truth and original fallbacks. If only normalized truth is shared, disclose
   that source-level truth reconstruction remains unavailable.
4. Compare at full precision with explicit tolerance/rounding rules, preserve original
   bytes and all discrepancy evidence. No inference rerun, failed-slot replacement,
   parameter/seed tuning or official final-data access.

**This report is not a PASS of complete real-April artifact verification or real scoring, scientific
acceptance, student personal arithmetic verification, authorization expansion or a
PR merge.** PR #30 records the initial source-pinned expected failure and the separate
25 November delivered-subset/fixed-renderer acceptance, retaining the remaining gates.
AI assistance and all unexecuted checks are disclosed.
