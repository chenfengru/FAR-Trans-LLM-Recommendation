# Minimal executor infrastructure — LOCAL ONLY, fake execution permitted

Stage A published Native V2 commit76fea59f4c4dd6c6a9bd802cb2d2b2ce027e0c7f to
existing Draft PR#44 by a normal fast-forward. An independent fresh Git fetch
verified all seven new blobs, the37 earlier files unchanged and all46 other
remote branches unchanged. Approved correction allowlist SHA-256:
85f1915143de349af3a6eafd47f93347fafb501560c28e0943fd203ceeef0e3b.

This package is separate Stage B preparation, **not approved for publication or
real execution**. No real inputs, future labels, model inference, official
scoring, training, merge or new prompt/decoder work occurred. All published
method/Native V2 files and original evidence remain unchanged.

## Implemented execution path

1. inputs.py uses the exact pinned #43 four-file reader and reconstruction APIs.
   Explicit external source/receipt/cohort/universe/bundle/manifest/selected-user
   pins are checked before accepting the prepared context. The200-user V1 hash
   sample is reconstructed from the entire as-of warm population, seed20261208.
   Native V2's existing invented-ID guard is still applied. These synthetic
   receipts are test inputs, not an attestation of any real source file.
2. The parent renderer derives separate exact prompt/template/token-ID hashes.
   An actual offline-tokenizer implementation is supplied and independently
   exercised without loading weights. FakeRenderer is explicitly an invented
   stand-in, not tokenizer measurement. The child independently re-renders its
   inputs and checks prompt/mapping/token/config bindings before generation.
3. Store creates a new private0700 directory only; it refuses overwrite. INITIAL,
   immutable context/trust, RUN, full400-slot PLAN and both predeclared phase specs
   are persisted before startup. Every worker_start and attempt_start is atomically
   persisted before the corresponding launch/call. Flush/fsync, same-directory
   rename and directory fsync provide the Mac durability seam; an unavailable
   persistence layer blocks further calls rather than claiming receipt success.
4. The producer turns actual stream events into last-token ID, EOS kind, finish
   reason, generation_tokens, raw/partial output, timing and constraint-state
   evidence. It does not derive EOS from JSON. It uses the unchanged strict
   parser and frozen constraint completion checks. Intermediate text/token state
   is checkpointed. Primary generation exceptions survive secondary cleanup
   errors. Memory/constraint telemetry is a separate sealed worker sidecar.
5. ProcessFakeDriver exercises the actual subprocess boundary: a parent monotonic
   deadline covers startup/load/generation; wait timeout escalates terminate then
   kill and checks poll/wait exit confirmation. Only one worker exists at a time.
   Normal per-worker deadline600s, total6000 worker seconds; cleanup time is
   separately reported and is not additional inference time. Budget overrun,
   missing response, nonzero exit, timeout, or inconsistent prefix stops globally.
   No replacement worker is launched even after a confirmed operational failure.
6. Parent terminalizes an interrupted in-flight attempt only after confirmed
   child exit, preserving the last durable partial text and known metadata;
   absent output tokens remain null. Native V2 validates every completed prefix
   before another batch can launch, and the final400-slot terminal ledger before
   sealing. Earlier confirmed valid outputs survive; all remaining slots retain
   planned identity and not_started state. Completed invalid Free-form is not an
   operational abort. There is no retry/fallback/repair/sample replacement.
7. Pilot executes exactly first40 slots/first20 users, then seals pilot_boundary.
   Explicit continuation requires an independently supplied pilot inventory hash,
   byte-exact pilot checkpoint/budget/context/plan and an unused one-shot marker.
   It starts batch001, not000, and preserves the exact first40 attempts/events.
   Ten batches total400 slots, including the pilot40. Aborts, crashes, changed
   checkpoints, stale operator locks and consumed continuation markers cannot
   auto-resume. Full sealing checks the pilot prefix again and includes the
   continuation link. Locks are not automatically stolen after process death.
8. Each immutable phase seal contains original-asset accepted-only CSV rows,
   complete native ledger/acceptance/accounting, immutable input/trust/plan/run
   files, budget, and a strictly allowlisted byte-exact worker artifact set.
   INVENTORY hashes/sizes bind all payloads and the full seal links the prior
   pilot inventory. Unknown worker files/symlinks are refused. Inventory self-hash
   is supplied externally; it is not recursively embedded. CSV syntax is
   method,user_id,rank,ISIN, but the seal explicitly says synthetic_only=true and
   official_submission=false. Invalid/unserved routes have no fabricated CSV
   ranks; their full plan/status remains available for the agreed zero-utility
   analysis after separate scoring authorization. No evaluator is called here.

## Actual model backend code versus current authorization

MlxEngine contains the pinned load/render/stream implementation using frozen
System+User, enable_thinking=False, temperature0/seed0, input8192/output256,
prefill2048, fresh cache/Processor state, kv_bits/max_kv_size=None, tokenizer/model
revision/config/source/package pins and EOS151645. Vocabulary is reused per
loaded worker as in the frozen implementation. No legal-logit or ranking rule
is changed. The actual MLX path has **not** been executed/tested with weights.

Its constructor, load and stream all encounter a deliberately closed authorization
gate before model discovery/import/load. The worker CLI exposes fake only. The
real-input entrypoint also refuses before I/O. There is no environment variable,
approved:true flag, relabeling of real identifiers, or permission implied by an
external digest. Native V2 still rejects real IDs. This is intentionally not an
executable real-cohort command; do not activate it by patching a guard.

Before a real run, a separately reviewed authorization/real-input acceptance
contract must coexist with (not remove or bypass) those existing invented-only
guards, and authenticate the exact May source/cohort/pool/prompt/profile pins.
The current preparation is complete for fake-worker lifecycle review, not a
claim of production readiness or real Native V2 interface acceptance.

MLX-LM0.31.3's pinned generate.py reports final generation_tokens=n+1, counting
the terminal EOS which is omitted from detokenized text. The producer applies the
same Native V2 consistency rules before proceeding: positive completed counts,
nonempty content+EOS count>=2, limit256. Operational zero/null metadata is kept
truthfully; no old receipts acquire invented events/tokens. Fake output/token/
allocator evidence is labeled simulation (memory null), never actual model
compliance or recommendation quality. Real count/state fidelity still requires
an authorized native run after review, not a claim from fake tests.

## Tests and limits

```sh
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HF_DATASETS_OFFLINE=1
export PYTHONDONTWRITEBYTECODE=1
export FAR_TRANS_REVIEWED_TRACK_A_SOURCE="<reviewed-source-root>/individual/xiayuqi/cpu_track_a"
python -B -m unittest individual.chenfengru.final_executor_v1.test_executor -v
```

Tests use invented sources and fake workers only, plus existing offline tokenizer
files for CPU rendering. They cover the complete400-slot lifecycle and untouched
pilot seal; failures at startup/load/generation/abnormal exit/deadline; confirmed
terminate/kill escalation and unconfirmed exit blocking; pre-start persistence
failure; actual four-file byte pins; source/profile/config drift; zero generation
counts; normal invalid Free-form continuation; tamper/no-retry/lock/overwrite
refusal; and explicit gates before real input/model I/O. The original135 tests
remain required. Mac directory-fsync/process tests are not claimed independently
verified on Windows. The separate InlineFakeDriver has no model/process and is
only a deterministic lifecycle test harness, not a hard-timeout production path.

## Remaining gates and known limitations

- Independent review of this local-only source and fake/process receipts; no
  publication is authorized by Stage B. Re-review Native V2 publication separately.
- Actual May source access authorization, including complete CSV hashing/decoding
  that can physically encounter future bytes, or authenticated pre-cutoff exports.
- Owner/team review of real-input acceptance and verifiable execution capability,
  actual data/source/selection/pool/profile seals and the actual MLX producer path.
  Existing April300/A0 permissions and repository write access do not grant these.
- Separately authorize the20-user score-free operational pilot; review its actual
  native/process receipts before explicitly authorizing continuation. Pilot outputs
  cannot select/tune the method or replace sampled users. No label access until
  final predictions/status/inventory are sealed and scoring permission is granted.
- Host/filesystem/process failure may prevent a final receipt. Such failure stops
  the run; no final success/quality claim is allowed. Unconfirmed termination emits
  BLOCKED and withholds prediction sealing because a live writer may still mutate
  checkpoints. Killed parents leave locks; there is no automatic crash recovery.
- A sealed declared journal cannot prove that a compromised executor omitted no
  calls. Actual producer/source/environment/process and independent review remain
  necessary. Weight identity is directory/config/tokenizer/size based, not a hash
  of all model weights. No new method or real recommendation-quality result exists.
