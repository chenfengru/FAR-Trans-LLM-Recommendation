# Native integration corrections v2 — independent review follow-up

This is **native acceptance v2**, not Prompt V2 or a new decoding method. The
frozen V1 prompt, compact-distinct-c01-c50-v1 constraint, parser, model/tokenizer,
generation settings, v1 native implementation and original evidence stay byte-exact.
Real identifiers remain blocked by the unchanged v1 input guard. No real-input
executor, model invocation, label reader or scoring authorization is provided.

Read before editing: Yuqi's exact [review report at 3fd9e244](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/blob/3fd9e24411ee3f70e9894aea15623dc11a69b4fb/docs/pr44-independent-review-2026-12-07.md)
and [comment 7479478237](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/44#issuecomment-7479478237).
Review target is b249dee00f3a9ef7e988faf232a699bdd58080a0; both counterexamples
were reproduced against its clean, unchanged source before implementation.

## Reproduced defects and separate correction

P1: first attempted generation marked generation_error, worker error/exit1 with
confirmed termination, all seven later starts after the failure: v1 accepts seven
later outputs. Last-attempt failure positive control retains seven earlier outputs.
This demonstrates a validation gap, not undocumented actual model execution.

P2: change only a valid nonempty JSON/EOS fixture's output_tokens to0: v1 accepts
it. No original run is alleged to contain this mismatch.

The v2 ledger is explicit: `native-paired-terminal-ledger-v2`, including unchanged
attempt/config/input fields plus execution_spec, events and completion. Unknown or
v1-only schemas fail. There is no retrospective event/token reconstruction. Outer
bytes are externally sealed; a separately trusted **pre-start execution-spec hash**
binds phase/plan/limits, so an operator cannot relabel a failure as a pilot pause
using only a terminal receipt. Structural projection reuses v1's strict checks:
attempts/config/worker fields are unchanged; raw text and native metadata are never
repaired. Both original/projection hashes are identified, not conflated.

## Global serial execution and stopping

The source-only `execution_spec()` seals full plan identity, frozen config and
the exact pilot/full phase. The proposed producer must persist it independently
before startup. A pilot phase permits only the first40 slots; a full phase permits
the complete fixed plan. Twenty-user batches and alternating within-pair order
remain the existing V1 plan, with one attempt per arm/user. Small invented fixtures
test the same logic; the accepted real design is fixed at200 users, not those fixtures.

An ordered parent journal has contiguous integer sequence numbers and exactly:

- worker_start / worker_end, worker identity, null attempt identity;
- attempt_start / attempt_end, worker and planned attempt identities.

Each event has only sequence, kind, worker_id and attempt_id. Workers follow plan
order with no overlap/replacement; attempts form a serialized prefix, with one
active attempt and complete start/end accounting. Timestamps remain available but
do not establish order. The first operational attempt failure latches a global
stop; only cleanup/worker_end can follow. Worker failure/timeout/unconfirmed exit
also latches stop even when it occurs before the first attempt or after a completed
batch. All remaining slots/current worker/later batches must be not_started and
retain planned identity/null unavailable generation metadata. An ordinary completed
invalid Free-form output is not an operational failure and does not trigger stop.

Completion is explicitly completed, operational_abort (with matching first failure
event ordinal) or pilot_boundary. Pilot boundary requires the exact predeclared
40-slot prefix, successful worker termination and zero operational failure. An
unexplained partial run, phase overrun or relabeled failure is rejected. Planned
pilot boundary is **not a final fixed-cohort scoring run**; scoring preview refuses
it. No automatic continuation, replacement, retries or fallback are implemented.

Earlier completed outputs remain accepted when their own evidence/worker exit are
confirmed. Outputs of an unconfirmed worker remain unserved; prior confirmed
batches survive. Independent acceptance checks declared events and terminal native
evidence; it cannot prove that an executor omitted no calls. Actual producer
wiring, append-only atomic receipts/process evidence and independent review remain
necessary. Do not fabricate events for old synthetic receipts.

## Pinned generated-token semantics

Installed MLX-LM0.31.3 generate.py SHA-256 remains
270778ad53eaca55a8533d82e6752660fe5d2605c4aa0879b48a50a91f69345f.
Its stream_generate enumerates sampled tokens and final GenerationResponse reports
generation_tokens=n+1, including the terminal EOS even though EOS is not added to
detokenized text. The extra logits-processor lookahead is not a second output EOS.

Completed generation therefore requires a positive count; nonempty generated
text plus observed EOS requires at least one content token and one EOS (count>=2).
The frozen<=256 upper limit stays intact. EOS-only empty invalid Free-form with
count1 can truthfully complete and remain unserved; zero/null counts can remain
truthful on operational failure, while not_started metadata remains null. These
are consistency lower bounds, not a reconstruction of actual generated token IDs
or a claim that canonical re-encoding equals the generated token sequence.

## Accepted design, still no execution permission

The versioned `status_scoring.py` explicitly labels exported **system utility**:
fixed_cohort_system_utility_at_10_zero_invalid_or_unserved. It keeps failure zeros
outside the unchanged byte-pinned strict scorer, preserves full eligible truth in
IDCG and explicit empty-truth zeros, and exports all three prespecified contrasts.
Common-valid remains secondary/success-selected, null with no intersection. The
old v1 pending-policy preview remains a historical version; v2 records Yuqi's
design-level acceptance, not actual data/model/label permission.

The accepted design/remaining executor plan is in
`docs/final-native-integration-v2-protocol-2026-12-07.md`. Proposed bootstrap:
10,000 paired fixed-user resamples, seed20261209; nonempty-only zero-denominator
draws are null, never redrawn. Report defined/null counts and conditional interval
scope; all-null gives null interval. The helper only tests this null convention;
no bootstrap experiment or real scoring has run.

## Model-free tests

Retain the complete106 existing regressions and add the v2 review-fix suite:

```sh
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1
export FAR_TRANS_REVIEWED_TRACK_A_SOURCE="<reviewed-source-root>/individual/xiayuqi/cpu_track_a"
python -B -m unittest individual.chenfengru.final_native_v2.test_review_fixes -v
```

The exact two-file #43 source dependency is unchanged at4f24637. No download,
installation, Unix resource shim, real input/truth or model call occurs in this
new pure integration suite. The original complete Mac suite still includes
platform-specific tests; Yuqi's Windows37/37 is not claimed to reproduce all106.

Actual local Mac verification before commit: **135/135 PASS** (106 unchanged +
29 targeted regressions), 9.242 seconds. Includes an invented200-user/400-slot
abort fixture preserving all320 later slots as not_started. No real model calls,
source CSV/labels, inference or original receipt rewrites.
