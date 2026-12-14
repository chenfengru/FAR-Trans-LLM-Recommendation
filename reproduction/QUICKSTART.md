# Portable reproduction v1: two distinct modes

Run all commands from the repository root. Python 3.10+ is required.
Paths in angle brackets are user-supplied absolute paths; replace them, never copy
them literally. Outputs and their parent directories must be new/private. No
command in this document is a new permission to use data, train, infer or score.

## CPU verification profiles

Run `python -B -m reproduction.check_cpu` from the repository root with CPU
dependencies installed. Windows/Linux run the original suite. macOS lists
four Windows/Linux-only cases and runs 158 original tests plus four separate
checks for synthetic child completion, wall and memory limits, phase timeout,
and rejection of frozen July launch before output creation. The synthetic
monitor samples current child RSS via /bin/ps. It cannot certify OS peak RSS
or the historical initialization-failure receipt. The original unfiltered
suite remains platform-specific. Do not report the Mac profile as passing
all 162 original tests or as native July execution support.

## A. Start now: invented demo and saved-rank replay

These commands have actually passed on Windows/Python 3.13.14:

```text
python -B -m reproduction.run demo
python -B -m unittest reproduction.test_run reproduction.test_portable -v
python -B -m reproduction.cpu --help
python -B -m reproduction.llm --help
```

The demo has one invented user, ten rows and zero model/evaluator calls. The new
test suite exercises an invented raw-CSV -> features -> fake Booster prediction
-> accepted-list bundle -> H3 CSV chain. Fake fitting and fake prediction do not
establish LightGBM installation, native MLX execution or cold-start reproduction.

With separately authorized access to the already delivered final CSV:

```text
python -B -m reproduction.run verify --predictions <FINAL_CSV>
```

This checks bytes only; the fixed SHA-256 is
`847c202a71e7270baa0fd2fb8b30cd78b38cdf73f3c55eb507f49686b2bd6eac`.
For authorized saved-artifact replay, use the existing exact-pinned command:

```text
python -B -m reproduction.run replay --cpu-dir <ORIGINAL_CPU_RUN> --llm-rankings <ACCEPTED_RANKINGS_JSON> --output <NEW_CSV>
```

[Yuqi's saved-ranking replay](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/65#issuecomment-7680247751)
at `0be12a4` reproduced the 268,918-byte Official433 CSV from existing rankings.
No training, fresh inference or scoring was performed. Replay uses the exact frozen fusion bytes or an
in-memory CRLF-to-LF view that matches the already frozen expected hash. The
receipt records raw and executed source hashes explicitly. It never rewrites
the original source, changes a pin, evaluates truth or claims historical raw-byte
attestation. Output must match the frozen final CSV hash before creation.

## B. Fresh execution: implemented interfaces, not an execution receipt

Fresh raw-data runs require separate owner authorization, licensed data and the
appropriate environments. No real training, CPU prediction, tokenizer, LLM or
official scoring was executed while implementing these interfaces.

### CPU environment and input-only preparation

Use the recorded versions in `requirements-cpu.txt` in a separate environment:

```text
python -m venv .venv-cpu
```

Activate `.venv-cpu/Scripts/Activate.ps1` in Windows PowerShell, or
`source .venv-cpu/bin/activate` on macOS/Linux, then:

```text
python -m pip install -r reproduction/requirements-cpu.txt
```

Installation on a fresh machine was NOT attempted; these are primary recorded
versions, not a fully locked dependency graph. No silent version substitution.

The distributed `cpu-v1.json` SHA-256 is
`62f668b5bb42a81f56e0a6cbf8b2232cf1e37ddfdceb41fbc7f9af03e82ce16e`.
The following input-only command preserves exact official user order, original
Recent-Buy50 and the original ten feature definitions. It hashes all four raw
CSV files but projects only strict pre-cutoff events; no truth is constructed:

```text
python -B -m reproduction.cpu --config-sha256 62f668b5bb42a81f56e0a6cbf8b2232cf1e37ddfdceb41fbc7f9af03e82ce16e prepare --data-dir <RAW_LF_DATA> --cutoff 2021-09-01 --users-file <OFFICIAL_USERS_TXT> --users-sha256 eaf915bb84a1c9753164745544a62c3e555fbf45f992a9d002f6b4e84a8a000a --output <NEW_INPUT_DIR>
```

Preparation prints the new input inventory SHA-256. Retain that external pin.
For cached checkpoint prediction, supply the existing original Booster (no fit):

```text
python -B -m reproduction.cpu --config-sha256 62f668b5bb42a81f56e0a6cbf8b2232cf1e37ddfdceb41fbc7f9af03e82ce16e predict --inputs <INPUT_DIR> --input-pin <INPUT_INVENTORY_SHA256> --model <ORIGINAL_BOOSTER> --model-sha256 2d211d778b6da1d8209825a1e00d76156b79f9250e8f5a13027fbaeff9875d7e --output <NEW_CPU_RANKING_DIR>
```

Prediction enforces LightGBM 4.6.0, float32 features, 100 trees, four prediction
threads, original feature order and CPU-score/Recent-Buy50/ISIN ties. It exports
Full50, pools, users, universe and a sealed receipt; it does not call an evaluator.
Cross-platform floating-point or byte-identical fresh generation is not claimed.

### Optional authorized historical training (skip when loading the Booster)

Prepare March and May input directories using the preparation command without a
users file, with cutoffs `2021-03-01` and `2021-05-01`. The roster is then the full
as-of warm population; seal and retain each inventory hash. Then:

```text
python -B -m reproduction.cpu --config-sha256 62f668b5bb42a81f56e0a6cbf8b2232cf1e37ddfdceb41fbc7f9af03e82ce16e train --inputs <MARCH_INPUT_DIR> <MAY_INPUT_DIR> --input-pins <MARCH_INVENTORY_SHA256> <MAY_INVENTORY_SHA256> --data-dir <RAW_LF_DATA> --authorize-training --output <NEW_MODEL_DIR>
```

The flag is an operator acknowledgement, not evidence of permission. This fixed
operation accepts only March+May cutoffs and the original hyperparameters. Labels
are separately projected only for [March 1, April 30) and [May 1, June 30), each
60 days. All-zero training groups remain. There is no July model selection,
Official433 label access, refit/search or evaluation in this interface. The newly
trained model's hash must be explicitly supplied to a subsequent prediction.

### LLM: exact guarded Apple Silicon interface

Use a separate Apple Silicon macOS environment with `requirements-mlx.txt`.
Do not install MLX into the CPU environment or substitute CUDA/Linux backends.
Copy `mlx-v1.example.json` to `outputs/mlx.local.json` (create the ignored outputs directory first), a private config and set absolute interpreter,
frozen Git checkout, original input archive, model snapshot, preflight and new run
paths. Source must be the exact original #54 revision, not this integrated tree.
The model snapshot must retain the adapter's documented cache suffix. The new
dispatcher sets HOME in that child process only to expose the configured model
cache; system environment and historical modules are not edited.

Obtain the private config hash, then inspect the command without launching:

```text
python -c "import hashlib,pathlib; print(hashlib.sha256(pathlib.Path('outputs/mlx.local.json').read_bytes()).hexdigest())"
python -B -m reproduction.llm --config outputs/mlx.local.json --config-sha256 <PRIVATE_CONFIG_SHA256> --phase preflight
```

This prints argv, child environment, exact model/prompt/output contract and
prerequisite blockers. It performs no tokenizer or model calls. The same planning
interface supports `--phase full` and `--phase verify`.

An actually authorized launch additionally needs a NEW dispatcher authorization
and receipt directory:

```text
python -B -m reproduction.llm --config outputs/mlx.local.json --config-sha256 <PRIVATE_CONFIG_SHA256> --phase preflight --execute --authorization <NEW_DISPATCH_AUTH_JSON> --authorization-sha256 <DISPATCH_AUTH_SHA256> --receipts <NEW_DISPATCH_RECEIPT_DIR>
```

Authorization schema `portable-mlx-dispatch-authorization-v1` requires operation,
config_sha256, interface_sha256 (raw `reproduction/llm.py` hash), canonical
receipt_directory, actual owner_reference, independent review_reference and
input_access_reference. Operator must authenticate those references out of band.
A syntactically valid reference is not proof of consent. No sample is authority.
The `full` phase separately requires the unchanged native adapter's NEW one-use
permit, accepted profiles and exact archive. Historical permit54fef4d1... is
explicitly rejected. Native source/runtime/model/token checks, worker timeouts,
cumulative budget, EOS, uniqueness, stop-on-failure and no-retry policies remain
inside the original adapter. Do not bypass a failing guard to make a run proceed.

**Remaining Mac gate.** Run `python -B -m reproduction.byte_audit` on the
actual checkout before dispatch. All nine raw pins matched in a Linux check
of the repository bytes. A mismatch on another checkout needs a per-file
comparison with its Git blob and checkout settings. Do not normalize frozen
files. The native dispatcher still requires the exact historical checkout
and separate Mac validation. Its plan checks local prerequisites only.
A matching permit or inventory digest does not establish native acceptance.

Prediction compares all four source hashes in the sealed input bundle with
the selected CPU configuration before reading the model. If they differ,
locate the matching configuration and bundle before proceeding.

`VERIFICATION.json` records the historical #64 verification. Its source hashes
and test count describe that revision, not subsequent dispatcher changes.

### Accepted LLM outputs -> H3 -> CSV

Only after independent native evidence acceptance, use the original-asset
`rankings.json` (ten unique assets per user, exact pool hashes). This step does
not infer acceptance from the existence of a JSON file:

```text
python -B -m reproduction.bundle --cpu <CPU_RANKING_DIR> --cpu-inventory-sha256 <CPU_OUTPUT_INVENTORY_SHA256> --llm <ACCEPTED_RANKINGS_JSON> --llm-sha256 <ACCEPTED_RANKINGS_SHA256> --output <NEW_BUNDLE_JSON>
python -B -m reproduction.run assemble --bundle <BUNDLE_JSON> --sha256 <BUNDLE_SHA256> --variant H3 --output <NEW_CSV>
```

Bundle validation checks saved coverage/order/pools without an extra fusion.
Assembly preserves CPU top3 and uses exact original H3. Its generic output is
named `reusable_h3`, not an authorized replacement for the frozen final file.

## Evaluation is separate

The instructor evaluator command is recorded in the existing README. It is not
called by any portable preparation, prediction, dispatch, bundle or assembly
operation. The already accepted Official433 score remains 0.5075583081105258.
Do not rerun scoring for an acknowledgement or choose a replacement final model.
The learner/LLM actual execution and native acceptance gates remain separate.
