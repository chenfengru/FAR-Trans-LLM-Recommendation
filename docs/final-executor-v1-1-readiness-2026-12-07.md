# Executor v1.1 — two review corrections and final input contract

Read Yuqi's exact review comment7489045945 against7f3d22a before editing.
Native V2's accepted P1/P2 corrections and all frozen inference code are unchanged.
These are minimal executor corrections, not a recovery framework or method change.

Reproduced on unchanged Mac source: a factory created a harmless sleeping Python
child then raised before returning its handle; supervision falsely reported
termination_confirmed=true while that child was alive. The diagnostic child was
explicitly terminated/waited in finally. Separately, a genuine valid pilot seal
plus FAILURE.json still reached the continuation hook. No model calls occurred.

runner.EXECUTOR_REVISION is executor-v1.1-startup-and-blocked-latch. A controlled,
side-effect-free preflight refusal before the launch factory is entered establishes
no launch by this driver. Any exception after factory entry without a handle is
ambiguous, including ordinary OSError; it never establishes termination. Known
handles retain terminate/kill/wait confirmation. Supervision preserves factory
entry, startup classification, known PID (null when unavailable), exit/reason and
termination actions. Unknown processes are never guessed, killed or replaced.
The existing unconfirmed branch emits BLOCKED, starts no further workers and
withholds final prediction sealing. No automatic retry or recovery is introduced.

Continuation now checks FAILURE.json and BLOCKED.json under the operator lock,
before validating/consuming the pilot continuation. Presence of either marker,
including a dangling symlink, refuses continuation. A valid historical pilot is
preserved but is not authority to resume a blocked run. Late post-seal persistence
failure is covered. Ordinary one-shot continuation remains tested in the existing
157-method suite. The previous startup test now uses the explicit preflight seam;
its old no-handle OSError assumption is intentionally superseded, not retained.

## Real-input contract: route must be explicitly authorized

**Route A is preferred only if the applicable data owner explicitly authorizes
full-file SHA-256 hashing and CSV decoding of all four source tables.** Joint
agreement alone or repository write access cannot substitute for that permission.
Yuqi uses a separate pinned input-only process over byte-verified LF sources;
timestamp gating precedes future ID/numeric/event conversion. Physical future
bytes/CSV strings are encountered, but only strict pre-cutoff rows are retained.
No truth construction, evaluator, relevance filtering or label-reader path is used.

Otherwise **Route B**: an independently authorized exporter supplies authenticated
pre-cutoff copies of all four tables. Preserve every column and historical duplicate
row so the existing dedup/negative-ID preprocessing is unchanged. Record original
and export hashes, exact filtering rule, exporter source/version and authenticated
original-to-export provenance. Export hashes differ from full-source hashes:
version the acceptance adapter and never assert raw-byte equality or mix routes.

Before either route, jointly record the exact permitted filenames, population,
operations, cutoff2021-05-01, route/version, owner authorization reference and
private handoff. Full as-of population supplies eligibility/popularity/CF statistics;
fixed200 users use seed20261208, first20 nested pilot. Prior10178/764 counts are
historical expectations, not freshly verified populations. Yuqi must actually call
pinned validate_bundle against independently trusted inputs before attesting;
seal G0-compatible cohort/universe and NEW ordered pools/features/full candidate
histories, selection and pilot. Independently deliver source/receipt/bundle/manifest/
cohort/universe/sample/reconstruction pins. Chen independently verifies these and
binds mapping/display/prompt/template/token profiles. Only outcome-free selected
inputs reach inference; category/CF references and later truth stay separate.

Remaining permissions: data-owner route/access authorization; joint real-input
acceptance contract without bypassing invented-only guards; independent executor
re-review; separately approved bounded MLX backend verification if needed; explicit
score-free40-call pilot; sealed-prefix verification and separate continuation;
final400-slot prediction sealing/native acceptance before separate label/scoring
permission. Budget remains400 calls including pilot40, ten20-user batches,
600s/worker and6000 cumulative worker seconds. No real records have been opened.

Publication plan: one audited normal fast-forward to existing Draft PR#44 after
explicit publication approval; no new PR, force push or merge. No Windows rewrite,
real execution command, model inference, scoring or new methods are supplied.
