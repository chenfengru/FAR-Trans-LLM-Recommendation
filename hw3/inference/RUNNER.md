# Paired MLX runner and attempt journal — draft, synthetic validation only

`paired_runner.py` defaults to **check-only**. The real MLX worker is invoked only
with explicit `--execute`; this implementation has not been run with Qwen.
No CSVs, future truth, baseline outcomes or evaluation metrics are inputs.
This draft does not approve a split, certify holdout independence or freeze a protocol.

## Inputs and runtime

Use CPython **3.10.11 / PYTHONHASHSEED=0** only to produce historical CBF inputs.
The runner consumes the existing checksum-pinned PR #19 normalized inputs,
settings preimage and provenance; it never regenerates candidates or features.
Both arms retain the exact original asset order, numeric features and shared
asset-ID Control. Their aliases and prompt text must reproduce PR #19's exact
provenance seed, not merely any nonidentity permutation.

Inference preflight requires the existing **3.12.12** Qwen environment and frozen
HW2 model/inventory/settings/template. The supplied settings preimage must pin
the actual `paired_runner.py` SHA-256 as `runner_source_sha256`; placeholder pins
or the old preparatory source are refused. All generation JSON types must match
the frozen settings exactly. Source hashes cover the runner, worker, journal,
transitive local prompt/parser/scorer/interface sources, frozen config and template.
The run contract retains the full installed distribution/version map, core
version pins, Python build/platform, input/provenance byte pins and model inventory.
Worker startup rechecks code bytes, packages, model files and runtime before load,
then checks the actual loaded template/EOS/greedy sampler. Startup/device evidence
and native error details stay private. Hashes/versions are provenance on a trusted
local checkout, not a signed software supply chain or hermetic sandbox.

Read-only default (replace every placeholder with independently verified pins):

```sh
env PYTHONHASHSEED=0 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
  /absolute/path/to/pinned/python3.12 -B -m hw3.inference.paired_runner \
  --inputs /absolute/ignored/inputs.json --inputs-sha256 <actual-sha256> \
  --settings-preimage /absolute/ignored/settings-preimage.json \
  --settings-preimage-sha256 <actual-sha256> \
  --input-provenance /absolute/ignored/provenance.json \
  --input-provenance-sha256 <actual-sha256> \
  --model-dir /absolute/path/to/pinned/local/model
```

This hashes checkpoint files and loads only the local tokenizer, validates every
prompt with `truncation=False`, and prints aggregate counts/hashes. It does not
create a journal or import/load an MLX model. The 8,192-token working budget
includes 512 reserved generation tokens. No rows/candidates are truncated.

Actual execution is separate, requires all outstanding protocol/parity/model gates,
and is not authorized by the draft or its tests. The same command would additionally
require `--execute --run-dir outputs/<new-private-run>`; an existing directory is
refused unless **explicitly** resumed with `--execute --resume`. Run destinations
must be inside this worktree's Git-ignored outputs. Never point at HW2 outputs.
Resume requires an existing owned run/bundle seal, and both fresh execution and
resume require five GiB free, retaining HW2's conservative disk guard.

## Attempt lifecycle and restart

- Fixed order: each frozen user, A0 then A1. Exactly one **durable reservation**
  per user-arm per run; `attempt_number=1`. Startup failure reserves no slot.
- Each reservation is fsynced before dispatch. Only tokens, identity and raw
  spool path are sent to the producer, never original IDs, features or Control.
- A persistent spawned worker uses a fresh unquantized cache and seed 0 for
  every arm. No repair, automatic retry or additional development attempt exists.
- Parent timeout covers the **entire IPC exchange**, including blocked send or
  partial receive. At the configured 120 seconds it terminates the producer;
  TERM/KILL shutdown waits are bounded separately. The producer must be dead
  before reading/sealing partial output. Synthetic workers exercise this boundary.
- Parent and producer have distinct OS locks. If the parent dies with a reserved
  attempt, explicit resume refuses while the old producer holds its lock.
  After the producer is confirmed stopped, that reservation is sealed as
  `interrupted_completion_unknown_no_retry`, even if a terminal spool survived.
  It is never generated again. If termination cannot be confirmed, no spool is
  read/sealed; stop and inspect the private PID/session evidence.
- Timeouts, worker loss and transport errors preserve available text/token IDs,
  native errors/stats and parent failure details, seal one failure, then stop.
  Unreserved arms remain unattempted until explicit resume; missing rows are not
  invented. Completed resumes do not start a worker or generate again.

## Private files and integrity

`run.json` and `bundles.json` seal settings, normalized provenance, source hashes,
ordered attempt identities, rendered prompts and exact token IDs. Keep them private.
`events/000000.json`, etc. are no-clobber canonical hash-chain records, one durable
reservation/seal per attempt followed by completion. Replay recomputes outcomes
from frozen bundles and verifies every sealed raw spool's length/SHA-256.

`raw/000000.jsonl`, etc. are exclusive, fsynced streams of identity/hash-linked
start (including the worker's actual request-token checksum), text/token fragments
and terminal metadata. The actual token checksum must match its reserved bundle.
EOS claims are checked against
the pinned EOS IDs and final observed token. A torn final line is retained byte
for byte, counted as damaged, and never repaired. Modified complete lines,
foreign spools, gaps, symlinked artifacts or altered results fail closed.
`worker-sessions/` retains successful startup attestation or startup errors.

After all routes are sealed, immutable `attempts-native.json` retains the full
native record including raw text, finish reason/EOS, identity, operational status,
strict validity, fallback and source/spool lineage. A separate
`attempts-normalized.json` projects exactly PR #18's proposed attempts envelope.
It contains no truth and computes no metrics. Partial runs cannot export a
complete envelope. Exports are compared on resume and never overwritten.

No-clobber publication/fsync and flock are adapted/reused from unchanged HW2.
This provides single-writer/crash integrity, not protection against malicious
rewriting of an entire unkeyed hash chain or deleting all artifacts. Preserve
backups and communicate final contract/native/export checksums independently.

## Native versus evaluator validity

This draft explicitly follows **PR #18** for the normalized status projection:

| Observation | Status | Strict ten-alias output |
| --- | --- | --- |
| Stop with pinned EOS, no error | `returned` | Parse independently; invalid uses Control |
| Token limit, or stop without EOS | `truncated` | Complete strict JSON remains raw-valid; partial/invalid uses Control |
| Explicit worker/transport error, timeout, unknown native completion or interrupted reservation | `error` | Retain text but always use Control |

`native_complete` is separate from `raw_valid`. This **differs from HW2's strict
EOS-only success gate**, without changing HW2. Error handling never inverse-maps
Control, even if actual asset strings look like C01..C50. The projection is a
proposed native adapter requiring Yuqi's review, not a claim that native finish
semantics have already been measured on MLX. Complete truncated JSON and an
operational error with complete text are distinct tested cases.

## Tests and limits

```sh
PYTHONHASHSEED=0 python3 -B -m unittest discover -s hw3/tests -p test_paired_runner.py -v
PYTHONHASHSEED=0 python3 -B -m unittest discover -s hw3/tests -p 'test_*.py' -v
```

Tests use invented users/assets/settings, fake tokenizers, in-process fake clients
and spawned **fake** workers. They exercise partial text, errors/timeouts, blocked
IPC, startup failure, wrong identity, crash/interruption, orphan locks, one-shot
reservation, idempotency, immutable exports, strict fallback, source/input pins,
and hash/symlink corruption. They never invoke `model_worker`, load weights or
inspect real labels. Cross-runtime tests validate software behavior; they do not
replace the outstanding PR #17 private Mac/Windows input handoff.

Mac verification: **37 new methods**, **84 total HW3 methods**, all passed under
CPython **3.10.11 and 3.12.12**, fresh `PYTHONHASHSEED=0`. Guarded full-suite runs
forbade real model-framework/Transformers imports, including in spawned children.
Synthetic input, bundle and render-plan digests matched across runtimes. A separate
four-record synthetic projection passed PR #18's pinned `checks.validate_inputs`,
`validate_attempts` and independent validity/inverse-mapping checks at
`9a29335f909beaa9f93e5751957097928de7c2e0`. No truth/evaluation function was called.

Remaining gates: original selections/complete Windows parity bundle, genuine
PR #19 model/source/settings pins, real tokenizer-only preflight, independent
native-adapter/finish-reason review, later explicitly authorized model execution,
and team/instructor approval. No real execution or evaluation evidence is claimed.
