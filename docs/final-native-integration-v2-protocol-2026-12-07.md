# Native integration v2 — review resolution and accepted design

7 December2026. **Design-level agreement; real execution remains unauthorized.**
This status update supersedes the pending-design wording in the b249dee handoff
snapshot for decisions explicitly accepted by [Yuqi's review](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/44#issuecomment-7479478237).
All37 files in that original snapshot, its allowlist and all prior synthetic
evidence remain unchanged. The new source is separately versioned under
individual/chenfengru/final_native_v2, preserving the original106 regressions.
This is not Prompt V3, a new decoder/ranker or permission to access real records.

## Defects reproduced before editing

Review target: b249dee00f3a9ef7e988faf232a699bdd58080a0; exact report at
3fd9e24411ee3f70e9894aea15623dc11a69b4fb, Git blob
55ec7810f89212d63a821284b2545e04e4d5488c.

- P1: first-slot generation_error plus worker error/exit1/confirmed termination
  still yields seven later accepted outcomes in the shipped eight-attempt fixture.
  Last-slot failure control retains seven prior accepted outcomes.
- P2: nonempty JSON with EOS and output_tokens=0 still yields accepted=true.

These are invented ledger mutations. No actual historical run is alleged to have
continued after failure or misreported generated-token count. New tests retain
the original reproductions and assert rejection through v2. Original synthetic
receipts are not upgraded/reconstructed with missing journal/native metadata.

## Accepted shared design dispositions

| Decision | Recorded status |
|---|---|
| Primary contrast | Constrained minus pool-restricted Latest Buy |
| Secondary contrasts | Free-form minus Latest Buy; Constrained minus Free-form |
| Primary estimand | All fixed users; zero system utility for invalid/unserved routes, outside unchanged strict scorer |
| Common-valid | Secondary success-selected diagnostic, explicit intersection/denominators; no-valid null |
| Truth | Binary relevance, full eligible truth IDCG; explicit empty-truth zero; missing truth is an error |
| Main cohort selection | Fixed outcome-blind200 warm users, V1 hash sampler seed20261208 |
| Pilot | First20 users of that same frozen sample; no outcome/prompt-success replacement |
| Calls | One Free-form and one Constrained attempt/user; max400 total including pilot40 |
| Batches | Ten sequential20-user/40-slot batches; same frozen user/order/pool/prompt bindings |
| Time budget | Max600s loading+generation per worker, max6000 cumulative worker seconds |
| Recovery | No fallback, automatic retry, prediction repair or replacement after operational failure |
| Uncertainty | Proposed10,000 paired fixed-user bootstrap resamples, seed20261209; no objection in review |

May is exposed development: cutoff2021-05-01 and confirmed target
[2021-05-01,2021-06-30),60 days. All methods use identical authenticated Recent-Buy50
and user sample; Item-CF/three-feature Control remain exploratory. No causal
sequence-effect, fresh-holdout or official-improvement claim is implied.

Exports explicitly use the estimand label
fixed_cohort_system_utility_at_10_zero_invalid_or_unserved and
design_accepted_invented_preview_not_real_evaluation. A failure's zero utility is
not ordinary nDCG of an invalid recommendation list or a valid official submission.
The old strict validator remains unchanged and receives valid rankings only.
All operational/not-started/unconfirmed counts and service denominators remain
visible; aborted users are not silently excluded.

For bootstrap, resample entire fixed user indices with all methods, status-zero
utilities and empty-truth indicators paired. Primary all-user draws always retain
their fixed-size denominator. A secondary nonempty-only draw with zero such users
is **null**, never zero and never redrawn. Report defined/null draw counts and
fraction. If all draws are null, interval is null; otherwise calculate the
prespecified percentile interval on defined draws and label its conditional
diagnostic scope. Do not use this diagnostic to select methods/users. No real
bootstrap/scoring has executed in this task.

## Frozen stopping and phase semantics for producer review

Before startup, independently seal full fixed plan, run/attempt IDs and phase
specification. Execute one worker and one attempt at a time in the declared order,
with a parent journal using contiguous monotonic event ordinals. Wall-clock
timestamps alone cannot establish execution order. The first operational attempt
failure, worker startup/load/abnormal exit, timeout or unconfirmed termination
stops the current worker and all subsequent batches. Confirm cleanup/exit and
retain available partial evidence. No new worker launches after any such failure,
including a confirmed prior-worker failure. All suffix slots stay not_started.
Earlier confirmed valid outputs are preserved; an unconfirmed worker's outputs
remain unserved. Ordinary completed invalid Free-form is a model-output failure,
not an operational abort trigger.

Pilot boundary is a planned administrative pause after the exact first40 slots
and confirmed successful worker exit, with no operational failure. The remaining
360 slots retain planned identity/not_started metadata; they are pending, not
an operational abort. A pilot pause is not the final cohort scoring artifact.
Separately authorized continuation may reuse only the unchanged sealed pilot
prefix under the same plan/model/prompt/configuration; no rerunning/replacement
of failed or unfavorable outputs and no method tuning. Before continuation,
review the receipt link/prefix equality and actual authorization. Pilot failures
cannot be relabeled as planned pauses or silently resumed.

The new source verifies a terminal ledger's declared serial prefix/suffix,
worker/attempt event coverage, native status and phase declaration. It does not
prove that an executor omitted no calls. The actual producer/executor and its
event persistence/termination wiring are not implemented or approved here.

## Remaining minimal executor implementation plan — no real command yet

1. **Authenticated preparation:** separately authorize actual May input access,
   including whether full CSV hashing/decoding may physically encounter future
   bytes. Use pinned #43 input-only read/reconstruction against independently
   trusted source/cohort/universe hashes; seal new ordered pools/features/full
   candidate history, reference sidecar and the exact200/20 selection. Produce
   the separately reviewed reconstruction attestation only after an actual
   validate_bundle call; a valid:true/hash alone is not provenance.
2. **Native producer:** retain frozen V1/constraint/parser/runtime bytes; validate
   authentic rendered profiles against actual parent and child token IDs, map
   aliases once and save actual last-token ID, EOS kind/finish, generated count
   (MLX-LM n+1 including EOS), raw/partial text, timings, allocator/process data,
   source/environment and process exit evidence. Keep unavailable metadata null;
   do not enrich historical receipts retrospectively.
3. **Atomic pre-start persistence:** write a no-overwrite private run directory,
   full plan, independently sealed phase/config/input spec and parent worker_start
   before launching; write attempt_start before generation. Same-directory atomic
   replace with flush/fsync and reviewed durability behavior. Record terminal
   events/failure receipts even when load/startup returns no child response.
   Persistence failure itself must prevent further calls and remain reportable.
4. **Supervision:** monotonic600s worker deadline covers loading and generation;
   track cumulative6000 worker seconds, including elapsed failed workers. Record
   termination/kill escalation and independently confirm exit. Cleanup grace is
   separate telemetry, never additional inference budget. Latch global stop on
   every operational failure; do not launch a replacement or later batch. Preserve
   complete terminal plan with a not_started suffix, and test the actual supervisor
   with fake processes before any real pilot. Current code is acceptance-only.
5. **Pilot/continuation:** separately authorize the bounded20-user pilot. Seal its
  40 slots and planned-boundary receipt; no labels or method changes. Later
   continuation requires an explicitly authorized spec linking that exact pilot
   receipt and unchanged event/attempt prefix, never400+40 calls. Review how
   phase receipts and monotonic ordinals are chained before implementing resume.
6. **Sealing and independent review:** seal a strict file allowlist/inventory of
   inputs/config/prompt profiles, attempt journal, native receipts/statuses and
   original-asset outputs; never include weights/credentials/truth. Run v2 native
   acceptance independently and preserve all failures/denominators. Only then,
   after separate scoring/label authorization, use the fixed estimand and
   predeclared uncertainty plan. Keep per-user records/scores private; publish
   only approved aggregates/source pins.

Design acceptance and repository publication permission are distinct from source
data, model execution and evaluation-label permissions. No such permissions are
granted by this correction. No real execution CLI is supplied. Keep PR#44 Draft;
prepare a normal audited fast-forward after explicit publication approval, no
new PR, force push, merge, training or further prompt/decoder work.
