# Final synthetic integration (proposed-v1)

Synthetic-only integration for the December 1 pre-defense. No official Final scoring,
real users, labels, April300 artifacts, downloads or dataset readers are involved.
Run from the repository root. No dependency installation is required.

```sh
PY="$MLX_PYTHON"  # Set MLX_PYTHON locally to the existing MLX environment interpreter
$PY -m unittest discover -s final/inference/tests -v
$PY -m final.inference.smoke --backend fixture --diagnostic
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 $PY -m final.inference.smoke --backend mlx --timeout-seconds 180
# Optional two-generation display-order diagnostic:
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 $PY -m final.inference.smoke --backend mlx --diagnostic
```

Each run creates a unique ignored `final/inference/outputs/<run>/` containing
`receipt.json` and `synthetic_predictions_0.csv` (also `_1.csv` for diagnostics).
CSV header is exactly `method,user_id,rank,ISIN`, with ranks 1–10. SYN identifiers
are deliberately not real ISINs: this verifies serialization syntax only. Fixture
runs are labeled `synthetic_fixture`; model runs use `synthetic_qwen3_mlx`.

The proposed Request contains a synthetic user ID, ordered candidate identifiers,
aligned pre-cutoff feature rows, cutoff and an explicitly supplied full frozen
fallback permutation. This is not Yuqi's official interface. The toy schema permits
only candidate_id, as_of (ISO date), affinity and popularity. Features are invented.
The fallback is not exposed in the prompt. Invalid contracts fail before generation.

HW2's unchanged strict parser and format clarification are reused. Exactly ten
unique supplied strings and EOS completion are required. No fences, extraction,
repair, retries or copied objects are accepted. Invalid/incomplete generations use
the first ten entries of the frozen fallback and record the reason. Model startup
or generation exceptions fail the run with an error receipt; they do not masquerade
as successful predictions.

The isolated lazy MLX adapter follows HW2/HW3 greedy generation, seed and fresh cache
patterns. Each attempt uses a fresh macOS-compatible spawned process; the parent
never imports MLX. The configurable hard deadline covers child startup, model loading
and generation. On expiry the parent terminates, waits up to two seconds, then kills
and waits up to two more seconds. Cleanup grace is additional to the deadline.
Only a confirmed child exit allows reading its atomic evidence snapshot. An
unconfirmed termination poisons the executor and stops the run; no retries occur. Their frozen workers enforce historical protocols and are not repurposed.
The local Qwen3 snapshot is loaded with remote code disabled and offline flags;
its chat template is rendered with enable_thinking=False. The receipt records local
snapshot path/revision, template/config hashes, source hashes, Python/packages,
generation settings, git commit/dirty status, input/config/prompt fingerprints,
raw output, validity, fallback, EOS status and runtime. Requested and resolved model
paths are included in configuration identity. Tokenizer identity and EOS IDs are
recorded when loading succeeds. Source hashes include the reused HW2 helpers. Weights are not hashed;
revision provenance assumes the local snapshot has not been tampered with.

The controlled diagnostic shuffles display rows with seed 17 while retaining
identifier-feature bindings, user, instructions and frozen fallback. It reports
Top10 overlap and exact-order equality, including validity/fallback for each arm.
One permutation cannot establish feature use or robustness. Fixture diagnostics
exercise plumbing only. No relevance metrics or quality claims are produced.

Limitations: no full-cohort runner, retry/resume, quantization, official validation
or hardware-independent determinism guarantee. The worker snapshots cumulative
partial text after each yielded event; a forced kill can lose the current event.
Atomic receipts use flush/fsync and replacement, but cannot guarantee persistence
on disk failure, host power loss or a parent SIGKILL. Pre-cutoff
metadata is checked, but data lineage cannot be proved by a timestamp assertion.

Required next integration step: Yuqi must supply and confirm the official Final
protocol, permissible pre-cutoff data sources, candidate and user identifier schema,
feature definitions and cutoff semantics, frozen fallback order, and output method
name/validation requirements. Review a sanitized contract fixture and mapping before
adding any real-data adapter. Keep this runner synthetic-only until then.

Verified locally on November 28, 2026: Python 3.10.11, MLX 0.32.4,
MLX-LM 0.31.3, Transformers 5.20.2, macOS arm64. Seven unit tests passed;
the fixture permutation diagnostic completed. One successful offline Qwen3-4B
smoke returned ten distinct supplied IDs, EOS stop, raw-valid=true and
fallback=false (load 3.19 s; generation 4.49 s). The initial attempt failed because
this installed MLX-LM accepts trust_remote_code through tokenizer_config, not as
a top-level load argument; the adapter was corrected and its error receipt retained.
These results establish synthetic integration only, not recommendation quality.


Reliability receipts are created before Git/package discovery and updated atomically.
Each attempt is identified and persisted before spawn, including input/prompt/config
fingerprints, requested/resolved snapshot, start time, null unavailable generation
metadata and explicit fallback flags. Inputs are fingerprinted rather than copied
into the receipt. Worker snapshots preserve partial text and last observed EOS/finish
metadata. Loading, streaming, timeout, abnormal exit and missing-final-response
failures stop execution without CSV or fallback for the failed attempt. Completed
invalid/incomplete outputs retain the existing frozen-fallback policy. In a diagnostic
run, an earlier successful arm's CSV may remain when the second arm fails; the run
receipt remains authoritative. Discovery failures produce an error receipt; initial
storage failure raises immediately because no receipt can be guaranteed.

All receipts and worker snapshots are local ignored artifacts and may contain raw
text, local paths and environment details. Never upload them unredacted to a PR.
Only sanitized summaries belong in GitHub. Snapshot directory names are local
identity assertions; config/template hashes do not verify all weights or tokenizer
bytes. Generation latency includes per-event evidence writes; total elapsed time
also includes load and process lifecycle overhead.

Offline reliability tests use fake spawned workers and mocked MLX modules: startup,
load, partial stream, abnormal/empty exit, discovery, timeout with SIGTERM ignored
and confirmed SIGKILL, poisoned-executor refusal, fallback policy, snapshot binding,
chat-template/non-thinking/EOS and cleanup-error preservation. No real-data adapter
or new ranking behavior is introduced.


Verified November 29, 2026: the isolated offline Qwen3 smoke completed with EOS,
strict raw validity, no fallback and confirmed child exit code 0. Observed load
latency was 3.28 s, generation 4.42 s, and attempt lifecycle 8.96 s. Local receipt
contains full provenance; these timings are one synthetic run, not a benchmark.
The final offline suite passed 19 tests (the original seven plus twelve reliability
checks). Retained fake-worker evidence confirmed timeout -> terminate -> kill ->
exit -9 with fallback disabled, and partial-stream error -> confirmed exit with
partial text retained and fallback disabled. Both failed attempts produced receipts
and no prediction CSV.


## Startup boundary and local re-verification (29 November 2026)

The follow-up patch enforces `as_of < cutoff` in the synthetic contract and records
SHA-256 of **raw source bytes**, not JSON-fingerprinted decoded source text.
During `multiprocessing` spawn startup, the main thread uses a POSIX `SIGALRM`
wall-clock deadline. An interrupted startup without a published PID is treated
as **termination-unconfirmed**, poisoning the executor; no replacement worker
is launched. This is intentionally conservative: Python signal handlers cannot
recover from every possible uninterruptible native/OS operation. The startup
guard requires the main thread, POSIX `setitimer`, and no pre-existing active
`ITIMER_REAL` alarm; otherwise execution fails closed. It does not claim an
unconditionally hard real-time guarantee.

New regression tests cover equality at the cutoff, byte-accurate source hashes,
and startup deadline interruption/poisoning. **These follow-up changes were
published to the Draft PR without executing tests on the author's macOS system**;
re-run the complete offline suite and one synthetic MLX smoke before accepting.

## November 30 follow-up: Yuqi interface bridge and fail-closed startup

A non-timeout exception inside `process.start()` without a published PID is
now treated as **ambiguous startup**, not confirmed termination. The executor
is poisoned; it refuses any replacement worker. Only explicit `PreStartRefusal`
from known guard checks (before `process.start()`) is considered safe without
a child PID. A targeted regression covers the ambiguity.

Attempt receipts now distinguish `strict_raw_valid` (strict JSON and candidate
membership), `native_complete` (EOS/finish requirement), `method_accepted`,
`operational_failure`, and `fallback_used`. The legacy
`raw_output_valid` field still denotes method acceptance for compatibility;
**do not interpret it as syntax validity**. An operational failure remains
unserved with no CSV. Completion-but-invalid output uses frozen fallback.

`final/inference/three_feature_adapter.py` is a **separate synthetic-only,
proposed bridge**, not a change to the original 15-item toy runner.
It imports Yuqi's merged `individual/xiayuqi/final_integration/fixture.py`
and first validates the *entire* invented 5-user fixture, before preparing
50 exact ordered alias rows with all three reviewed features:
`prior_asset_buys`, `category_affinity`, `normalized_popularity`.
It never re-quantizes input rows, omits original IDs/Control from the prompt,
verifies alias bijection via Yuqi's module, and decodes accepted Top10 aliases
**once** to original synthetic assets. Fallback uses the untouched original
asset-space Control Top10. Completion without EOS remains syntactically valid
but is rejected by this prototype's method policy; operational failure is
unserved. These are not final official servicing decisions.

The adapter requires the already-merged PR #35 module to exist in the local
worktree. **Update/merge `origin/main` into `final/e2e-predefense` before
running its new integration tests.** Do not merge this Draft PR into main
yet. No official data, model run, or score is included in the adapter itself.

Run offline after incorporating main, from repository root:

```sh
PY="${MLX_PYTHON}"
PYTHONDONTWRITEBYTECODE=1 "$PY" -m unittest \
  individual.xiayuqi.final_integration.test_fixture -v
PYTHONDONTWRITEBYTECODE=1 "$PY" -m unittest discover \
  -s final/inference/tests -v
```

These November 30 changes were published through the GitHub connector, **not
executed on the author's Mac**. Do not claim test or model-pass evidence until
the full updated suite and synthetic MLX check have been run locally. This
bridge currently prepares/project results only; it is **not wired to an
automated multi-user model runner** or an official 500-user submission.

Child-side MLX progress snapshots now also include
`rendered_token_ids_sha256`, the SHA-256 of compact JSON of the actual integer
chat-template token IDs (UTF-8, no spaces). This **does not** cryptographically
verify tokenizer files or weight tensors. Raw prompts are not committed.

## November 30 — actual one-user Top50/three-feature synthetic MLX smoke

The new `three_feature_smoke.py` invokes Yuqi's **in-memory invented**
`make_fixture()`, validates all five synthetic fixture users and prepares only
user index 0. It sends its exact **three-feature Top50 alias prompt** to the
existing supervised `Executor` (which loads the local Qwen3 snapshot), projects
a completed strict Top10 alias response *once* to original synthetic asset IDs,
and writes `synthetic_top50_predictions.csv` plus an atomic `receipt.json`.
Operational failures stop without CSV, with a retained error receipt; invalid
but returned text or non-EOS completion uses the fixture-only original-ID
Control Top10, as documented. This is **not official Final inference** or
a recommendation-quality/held-out scoring experiment.

Run **only after the merged main containing Yuqi's fixture has been incorporated
into the local branch**. From repository root, using the existing MLX environment:

```sh
PY="/Users/chenfengru/Practical-DeepLearning/week09_llm/.venv-mlx/bin/python"
PYTHONDONTWRITEBYTECODE=1 "$PY" -m unittest discover -s final/inference/tests -v
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 "$PY" -m final.inference.three_feature_smoke --timeout-seconds 180
```

The runner prints the output path and attempt validation summary. Review its
`receipt.json` for `status`, `strict_raw_valid`, `native_complete`,
`method_accepted`, `fallback_used`, `exitcode`,
`rendered_token_ids_sha256` and `termination_confirmed`. Verify
`synthetic_top50_predictions.csv` contains ten unique **SYN_ASSET_** IDs.
A fallback is a completed *synthetic plumbing* run, not successful LLM ranking.

Only one synthetic user is enabled intentionally; five-user model execution
and all real user/asset bundles are out of scope. Native receipts contain raw
model output and local paths; keep ignored/private. Source revisions can only
be accepted after running the tests and smoke locally. The model executes
one load/one generation with the standard hard deadline; do not treat these
results as statistical ranking evidence.

## November 30 — five-user synthetic Top50 batch runner

`final/inference/five_user_smoke.py` runs all **five invented** Yuqi fixture
users sequentially using the already verified one-user pipeline and one
shared `Executor` instance. It does **not** load labels, actual FAR-Trans
users, or evaluation data; it performs zero scoring and no retries. Each
user gets an isolated `user_00` ... `user_04` directory with a complete
one-user receipt and CSV, and the batch has a durable `batch_receipt.json`.

A complete batch writes `synthetic_five_user_predictions.csv` with the exact
header, five distinct synthetic user IDs, 50 predictions (10 per user),
in-pool distinct original `SYN_ASSET_` IDs, and a combined file SHA-256.
Returned invalid JSON/absent EOS may be served using fixture-only original-ID
Control, but are recorded as `fallback_users`, **not** model acceptances.
An operational failure or invalid resulting CSV **stops the batch** and
retains a `partial_failed` receipt; it does not retry, continue dispatch,
or emit an official-looking combined file. Unknown process termination
poisons the shared executor.

Local Mac run — first update your branch safely using a normal merge if
your local merge of `main` created divergence (never reset --hard):

```sh
PY="/Users/chenfengru/Practical-DeepLearning/week09_llm/.venv-mlx/bin/python"
PYTHONDONTWRITEBYTECODE=1 "$PY" -m unittest individual.xiayuqi.final_integration.test_fixture -v
PYTHONDONTWRITEBYTECODE=1 "$PY" -m unittest discover -s final/inference/tests -v
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 "$PY" -m final.inference.five_user_smoke --timeout-seconds 180
```

Check `batch_receipt.json` for `status=completed`, `completed_users=5`,
`prediction_rows=50`, `accepted_users`, and `fallback_users`.
Each user's receipt still records native completion/EOS and generated tokens.
A completed batch with fallback is a **plumbing success only**; never
report all five as accepted by Qwen3 in that case.

The current five-user path uses the *invented* rotations/aliases, not official
candidate-policy decisions. No claim is made about 500-user execution or
nDCG performance. The latest five-user code was committed via GitHub and
requires the Mac regression suite and real MLX batch verification.

## November 30 — five-user batch operational-status correction

A real five-user MLX attempt after the original 39 offline tests stopped at
`single_user_operational_failure`. Source review found a **contract mismatch**:
the completed `three_feature_adapter.project()` path emitted
`operational_failure=None`, whereas `five_user_smoke.run()` deliberately
requires the explicit boolean `False` for successfully completed users. The
adapter now emits `False` for successful projected results, without weakening
the batch's fail-closed check. A regression now runs the **actual one-user
runner** (with a mocked executor) through all five batch positions and checks
the real per-user receipts. The prior failed batch's receipt must remain
untouched; use a fresh output directory for re-verification. The source-level
explanation does not replace checking the old child's recorded worker status.

**This follow-up code is committed but not yet retested on macOS.** After
synchronizing the feature branch, rerun the full offline suite before launching
a fresh five-user synthetic MLX batch. The previously passed 39-test suite
did not cover this real single-to-batch state boundary.
