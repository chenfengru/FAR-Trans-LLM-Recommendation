# Native acceptance and status-scoring integration — review proposal

Source/invented-only. Synthetic method development is closed. This package has
no real-input CLI, inference worker, truth-file reader, data download or scoring
authorization. Real identifiers are rejected even when internal hashes match.
It reuses the unchanged V1 prompt/parser and constrained State; it implements
neither a new prompt nor a decoding/ranking method.

## Dependency and review boundary

Yuqi PR #43: `4f24637ab9ce45d14526eb31a39869bea795aa67`.
`team_api.py` accepts an explicit source directory with exactly reviewed
`input_bridge.py` and `matched_scoring.py` bytes, verifies both SHA-256 pins before
executing either, and loads their original interfaces in an isolated namespace.
There is no network lookup, implicit import of an unmerged checkout, copied
scoring implementation or modification of Yuqi's files. Tests fail when the
dependency is missing/changed. Dependency SHA-256 values:

- input_bridge.py: `bc7b0de4f2f8ce02516c35055029656be70b0227ed8067b0598d376c4dcb5b04`
- matched_scoring.py: `985aa9d24cc2bb02954c92798227a9e1dc22bd78884bc2458f035dff9bf6b4ad`

The upstream scorer is still strictly complete-ranking-only. Its source bytes,
full eligible-truth IDCG and explicit empty-truth zero behavior are unchanged.

## Input authentication proposal

`accept_inputs(bundle_bytes, profiles_bytes, reconstruction_bytes, InputTrust)`
requires independently delivered byte pins for the exact bundle, manifest,
source receipts, G0-compatible full cohort/universe, ordered selected users,
reconstruction attestation and rendered profiles. It verifies exact bridge
schema, content seals, source version, candidate eligibility/alignment, frozen
V1 record invariants and messages/mapping/display, and input-token bounds.
Mutable dictionaries are not retained as trusted state: Context holds immutable
bytes and is revalidated at each consumer boundary. Frozen method source hashes
and immutable runtime configuration bytes are checked separately.

The proposed `native-input-reconstruction-attestation-v1` must be produced only
after Yuqi reconstructs the bundle through the pinned `validate_bundle()` API.
It binds that validation to the independently delivered file/source/cohort pins.
It is **a new proposal**, not an assertion that the current bridge already emits
this sidecar. A self-supplied `valid:true` or digest is not authenticity or permission.
Human/source verification over a trusted channel remains mandatory. This adapter
does not reopen source CSVs, verify all weight bytes or prove actual model execution.

One independently rendered profile per user binds exact V1 prompt, template,
token IDs and input-token count; both arms must reference the identical profile.
There is no retokenization or adaptive truncation in this package. The future
producer must verify its actual worker tokens against the authenticated profile.

## Terminal ledger and independent acceptance

`plan(context, run_id)` provides one immutable pre-start route per user/arm and
deterministic attempt identity. Alternating within-pair order uses fixed sample
index; consecutive groups of 20 users share a bounded worker. Persist the plan
before process startup in a future separately reviewed executor.

`accept_evidence()` consumes externally byte-sealed
`native-paired-terminal-ledger-v1-proposed`. The exact envelope contains schema,
input/profile pins, frozen runtime config, run/plan identity, worker states and
all planned attempt slots. Unknown fields, extra/missing/reordered routes,
duplicate identities, wrong binding or fallback/retry/repair flags are rejected.
Attempt bindings include record, pool, feature, sequence, mapping, display,
prompt, rendered-token and runtime-config identities.

Workers record normal/error/timeout/not-started state, exit code, termination
confirmation and explicit failure reason. Attempts distinguish completion,
startup/load/generation errors, timeout, abnormal exit, input error and not-started.
Available partial raw text survives. Not-started slots retain planned identity
with unavailable generation metadata explicitly null. No replacement execution
is implemented; the eventual executor must enforce confirmed termination and
stop on operational failure without retrying.

Independent strict parsing and inverse projection happen once. A returned output
is served only when raw parsing succeeds, operational attempt status is completed,
native last token is pinned EOS151645, observation agrees, finish is stop and
worker termination is confirmed. Valid-looking operational partial output never
serves. Free-form EOS is `free_form_observed`; constrained EOS is
`constraint_enforced`, checked against supplied final state and independent replay
of the frozen compact language. No inference of EOS from JSON syntax is allowed.

This normalized ledger is not a retrospective converter for old synthetic
receipts. Existing receipts lack some proposed fields (e.g. explicit last-token
IDs/state snapshots). Do not reconstruct or invent them. A future executor must
emit actual native evidence and retain original worker/stream/process receipts,
timings/memory telemetry, file-byte inventory and source attestations separately.
Hashes cannot prove that unrecorded attempts never occurred; executor/source and
native evidence review are also needed.

## Pending status-aware scoring wrapper

`status_scoring.preview()` requires the exact policy bytes marked
`pending_team_approval` and refuses real identifiers/truth. It is an invented-only
arithmetic preview, not a way to approve or execute real scoring by changing a flag.

The wrapper first accepts native evidence, then calls the unchanged strict scorer
on the full valid baseline and on each explicitly labeled accepted LLM subset.
Every served ranking still passes the original strict ranking validator. It
assigns zero utility to invalid/unserved slots **outside** that validator and
retains the whole fixed cohort in its proposed primary denominator. It never
substitutes a baseline ranking or synthesizes an empty ranking. Complete truth
entries are required; missing truth is an error, not empty relevance.

Common-valid scoring calls the unchanged scorer on the intersection of valid
served users in both arms. It is secondary, with its own denominator; no intersection
returns null. Nonempty-truth means remain separately labeled/null when empty.
Per-user paired differences returned for tests/future private analysis must never
be committed for real users. The zero-utility policy and future scoring authority
remain pending joint agreement. No official metric is computed here.

## Model-free verification command

Provide a separately reviewed checkout/source directory for the two exact files.
This command uses invented in-memory historical records and invented relevance
sets only. It never calls read_sources(), a model or an official evaluator.

```sh
export FAR_TRANS_REVIEWED_TRACK_A_SOURCE="<reviewed-source-root>/individual/xiayuqi/cpu_track_a"
PYTHONDONTWRITEBYTECODE=1 python -B -m unittest \
  individual.chenfengru.final_native_v1.test_integration -v
```

Tests exercise the actual pinned bridge reconstruction, authenticating seams,
byte/profile/mapping/config drift, strict raw invalid cases, EOS independence,
operational failures, unconfirmed termination, full route accounting, unchanged
scorer refusal, full eligible IDCG including out-of-pool relevance, empty/missing
truth, pending policy, no-valid cases and nested 200/20 outcome-blind planning.

## Joint authorization and executor work still required

Approve the exact native/attestation schemas and input authenticity chain; jointly
accept zero-utility semantics; separately authorize May input preparation and the
20-user operational pilot; later authorize sealed-prediction scoring. Repository
write/push access grants none of these data/model/label permissions. Native producer,
atomic pre-start/failure receipt persistence, process supervision, sample/pool
acceptance, sealed output inventory and independent review remain integration
work. Do not remove the invented-only gate or fabricate a real-cohort command.
