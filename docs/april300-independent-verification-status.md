# April300 independent verification — handoff/access gates open

**24 November 2026. Status: source/synthetic checks completed; actual April artifact and score replay BLOCKED.**

This is not a repetition of the April experiment, an acceptance of local claims,
or permission to use official final data. No inference or real-label read occurred.

## Records and exact versions reviewed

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

## What changed since the earlier review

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

## Private bundle and access scope

No complete April prediction/scoring bundle was accessible in the release list or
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

## Independent checks actually executed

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

## Source-review findings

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

## Pending independent acceptance / next allowed work

1. Obtain a complete private April bundle, original checksums, cross-platform and
   specific 15-test evidence; confirm private-transfer and recipient access scope.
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

**This report is not a PASS of April artifact verification or real scoring, scientific
acceptance, student personal arithmetic verification, authorization expansion or a
PR merge.** The meaningful changes are this dated evidence ledger and the source-pinned
synthetic renderer regression; a new Draft PR is appropriate for their review.
AI assistance and all unexecuted checks are disclosed.
