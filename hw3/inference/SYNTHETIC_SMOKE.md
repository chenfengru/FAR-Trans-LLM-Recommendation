# One-user, two-arm synthetic REAL-MLX diagnostic — draft

**Scope:** One invented user, exactly 50 invented assets, two real Qwen MLX
generation attempts (A0 and A1), and append-only private evidence under the
still-Draft PR #21 runner. This is an API/integration diagnostic, NOT an
approved FAR-Trans result, a real development/holdout evaluation, or agreement
on the native→normalized validity policy. **No real generations have been run.**

## Why a separate guard?

PR #21's \`--execute\` intentionally supports all users in its pinned input.
To avoid accidentally generating a March100/April300 cohort during a smoke
test, this wrapper refuses *every* input other than the fixed fixture:
- one and only one \`SYN-USER-MLX-SMOKE-001\`
- ordered candidate assets exactly \`SYN-ASSET-001\` to \`SYN-ASSET-050\`
- an identical sorted 50-asset eligible universe and only A0/A1 arms
- PR #19 provenance with exactly one user, 50 rows and explicit
  \`contains_labels=false\` and \`contains_model_attempts=false\`
- PR #21's real source/model/runtime/settings verification and exact
  A1 provenance seed, original Control and 8,192-token limit

The wrapper additionally adds its own source SHA-256 to the journal/worker
source-byte recheck and binds an explicit diagnostic-only scope into the run
contract. It installs the same label-access audit hook as PR #21; it has no
dataset/label access code.

## First do a dry run (default)

In a new local worktree at this PR's exact commit, use the already installed
CPython 3.12.12 Qwen environment. Prepare PR #19 schema-compatible *private*
\`inputs.json\`, \`settings-preimage.json\` and \`provenance.json\` with the
invented IDs above, the real model inventory/hash and true
\`hw3/inference/paired_runner.py\` SHA-256. The fixture may be constructed
with \`assemble_inputs\` using synthetic feature rows; do not load
transactions.csv, real customer IDs, any holdout truth, or production manifests.

**Important:** The normalization/settings code must be pinned to this worktree.
The source \`paired_runner.py\` has its own \`runner_source_sha256\`; the separate
smoke wrapper is recorded in \`contract.source_sha256\`. Do not use placeholder
settings/asset pins for a real model run.

Use *fresh* CPython processes with offline flags:

\`\`\`bash
env PYTHONHASHSEED=0 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
  /absolute/path/to/verified/python3.12 -B -m hw3.inference.synthetic_smoke \
  --inputs /absolute/path/to/private/synthetic/inputs.json \
  --inputs-sha256 <actual-full-sha256> \
  --settings-preimage /absolute/path/to/private/synthetic/settings-preimage.json \
  --settings-preimage-sha256 <actual-full-sha256> \
  --input-provenance /absolute/path/to/private/synthetic/provenance.json \
  --input-provenance-sha256 <actual-full-sha256> \
  --model-dir /absolute/path/to/pinned/Qwen2.5-7B-Instruct-4bit
\`\`\`

Expected output: \`mode=synthetic-check-only\`, \`generation_calls=0\`,
\`model_loaded=false\`, exactly two paired prompts and no private IDs/raw text
in stdout. Keep this audit output in a *new*, ignored report directory.
Check all existing protected files and no-network/no-label rules again before
any generation. Do **not** run if this dry run does not pass.

## Separate explicit two-generation invocation (only after dry-run PASS)

**This command really loads Qwen and generates tokens.** Only use it with
an explicitly approved synthetic-only fixture and existing worker safeguards.
It is not a way to bypass PR #21 review or authorize a real cohort.

Use the **identical input/model/pin arguments as above**, plus:

\`\`\`bash
--execute-synthetic-pair \
--acknowledge I_APPROVE_TWO_SYNTHETIC_MLX_ATTEMPTS \
--run-dir outputs/hw3/synthetic-mlx-smoke-unique-id
\`\`\`

Use one *new*, Git-ignored \`outputs/\` directory only, leave at least 5 GiB
free, and use a separate process. Do not silently increase token count,
deadline, attempts, model revision, or context size. On a worker error,
timeout, journal refusal or user interrupt, **stop**; never restart with a
fresh run to make a failing case look successful. PR #21 only allows an
explicitly controlled resume of the **same** run after examining the sealed
status; do not do that automatically for this diagnostic.

## Private evidence & acceptance questions

Inspect (privately) the immutable \`run.json\`, \`bundles.json\`,
\`worker-sessions/\`, \`events/\`, \`raw/\`, \`attempts-native.json\`, and
\`attempts-normalized.json\` only if all two routes have been sealed.
Compare observed MLX \`finish_reason\`, \`terminal_token_id\`,
\`terminal_token_is_eos\`, generated token/text fragments, input token SHA,
producer startup and per-arm status. Independently verify both raw/native
records against the PR #18 proposal, without looking at future truth.

The public report should contain only:
- environment, source/config/model/fixture *aggregate* digests;
- startup/finish status, counts of native-complete, raw-valid and fallback
  with an explicit **provisional** label;
- whether both A0/A1 were durably recorded, and whether replay/no-retry checks
  passed, plus any error categories (no raw text or user/asset IDs);
- protected-file checks, zero network/dataset reads and total generation count.

Do not publish private model paths, per-user data or raw prompts. Even though
this fixture is synthetic, retain full raw generation evidence under ignored
outputs. Never calculate real nDCG, raw-invalidity hypothesis tests or report
a leaderboard effect. A **synthetic smoke PASS only validates the two-attempt
MLX integration**, not the PR #17 data parity or Yuqi's PR #18 statistical
policy. Do not merge PR #21 or this dependent PR merely because a smoke passes.

## Test status & dependencies

The new \`test_synthetic_smoke.py\` exercises an allowed synthetic fixture,
forbidden real/cross-cohort IDs, arm/order mismatches, incomplete provenance,
default no-generation, explicit double opt-in, fake dispatch and aggregate-only
summaries. Tests have been **authored but not executed** in the Mac worktree.
Run all of them under both Python 3.10.11 and 3.12.12, without real MLX,
then run the entire HW3 suite and verify the diffs before trying the real
model. Update the PR after validation.

This is a **dependent Draft PR targeting PR #21's branch**, not \`main\`.
Yuqi's independent native-status review is still pending; preserve both
\`native_complete\` and provisional \`raw_valid\` rather than treating them
as interchangeable.
