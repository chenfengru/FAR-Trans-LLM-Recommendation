# HW3 Qwen preflight — check-only, no model generation

**Status: draft engineering gate. This preflight module has no generation path.** It prepares and validates the exact A0/A1 prompt/asset binding and an offline tokenizer/model snapshot check. It performs **zero** MLX generation calls, creates **no** run directory, and never reads relevance labels. The separate draft [paired runner and journal](RUNNER.md) adds opt-in execution; it has only synthetic/fake-worker evidence.

## Why two Python runtimes?

- **Historical candidate generation:** CPython **3.10.11**, fresh `PYTHONHASHSEED=0`, unchanged instructor CBF retrieval (PR #17 Windows cross-version finding). Freeze/source-verify ordered candidates and three historical features first. Full cross-platform parity still needs the pinned private `selections.json`.
- **Qwen inference preflight / planned MLX worker:** HW2's reference inference environment is CPython **3.12.12**, `mlx==0.32.4`, `mlx-lm==0.32.2`, `transformers==5.23.0`, `tokenizers==0.23.3`. Do **not** force the MLX model environment to 3.10.11 merely because candidate generation uses it.
- **Identity comparison:** A0/A1 change only the alias bindings. Both arms use the same frozen asset order, features, numeric values, original Control Top-10 and model configuration.

## Implemented checks

`hw3/inference/check_only.py` accepts checksum-pinned *PR #19 private historical input files*, from one March or April window:

- `inputs.json` and `settings-preimage.json` with byte hashes
- `provenance.json` from PR #19, also separately byte-hash pinned (includes the exact A1 permutation seed)

It checks canonical input/settings/protocol provenance, then independently rebuilds **every** user/A0/A1 alias mapping and prompt text using the merged ID-Swap functions. It also independently recomputes the original asset-ID Control, rejects all reordered/changed features, demands the exact provenance-pinned A1 seed, and refuses altered prompt instructions or output suffix.

The model side verifies the **actual local** unchanged HW2 `frozen_phase1b.json`, planned model/config/settings inventory, selected installed core dependency versions, **all checkpoint files including weights by SHA-256**, local Qwen tokenizer and `qwen_chat_template.jinja`, EOS, the source bytes for a separately supplied planned runner file, and exact input token budget (`len(tokens) + 512 <= 8192`) for **both arms/all users**. It renders with `AutoTokenizer.apply_chat_template`, but **does not load `mlx_lm`, the Qwen model or model weights into memory**. Full on-disk weight hashing may require substantial file I/O.

**Important limitation:** `settings["runner_source_sha256"]` confirms the bytes of the caller-supplied `--runner-source`, but does **not** attest that an eventual generation process ran those bytes. The actual HW3 worker/journal must be implemented, separately tested, and attest its executable configuration/source. For this preparatory check, a source file pin is only a planned code identity, never permission to run Qwen.

## Tests (synthetic only)

Run after fetching this PR in an isolated worktree:

```sh
PYTHONHASHSEED=0 python3 -B -m unittest discover -s hw3/tests -p 'test_qwen_preflight.py' -v
PYTHONHASHSEED=0 python3 -B -m unittest discover -s hw3/tests -p 'test_*.py' -v
```

Tests use fake user/asset IDs, a fake tokenizer and synthetic inventory files; **no real model files, MLX, future transaction labels or real prompts are opened**. Synthetic CLI checks cover file/provenance pins, exact A1 seed, offline/runtime/package/EOS rejection, aggregate-only output and no file writes. Tokenization explicitly sets `truncation=False`; 7,680 input tokens plus 512 reserved tokens pass, while 7,681 inputs fail the 8,192-token budget.

Mac validation passed on CPython **3.10.11 and 3.12.12**: **18 preflight methods, 47 total HW3 methods**. This is synthetic evidence only; real tokenizer/model-inventory and settings-attestation checks remain pending. On failure, preserve the original private outputs and frozen HW2 files.

## Later local offline check-only command

The PR #19 inputs and real settings preimage must **already** be verified. In the pinned HW2 Qwen Python **3.12.12** environment, not the 3.10 data-generator process:

```sh
env PYTHONHASHSEED=0 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
  python3.12 -B -m hw3.inference.check_only \
    --inputs /absolute/ignored/hw3/inputs.json \
    --inputs-sha256 <actual-file-sha256> \
    --settings-preimage /absolute/ignored/hw3/settings-preimage.json \
    --settings-preimage-sha256 <actual-file-sha256> \
    --input-provenance /absolute/ignored/hw3/provenance.json \
    --input-provenance-sha256 <actual-file-sha256> \
    --runner-source /absolute/path/to/pinned-proposed-runner.py \
    --model-dir /absolute/path/to/local-pinned-Qwen-model
```

Placeholders must be replaced by verified **real** file paths/hashes; do not invent a model/settings preimage or point to a different model revision. The draft paired runner is implemented separately but has not been exercised on Qwen; genuine execution attestation is still pending. `--runner-source` can pin a preparatory source for a **development-only** check, but this must not be described as proof of actual execution.

On PASS, stdout contains only aggregate counts, SHA-256s, Python/package versions, min/max token lengths, and `generation_calls=0`. No private user IDs, per-user hashes, prompts or asset mappings appear in stdout; no output directory is created.

## Non-goals and blockers

- The separate paired runner implements a draft worker/journal and proposed PR #18 attempts projection. Actual A0/A1 Qwen execution and native finish-reason attestation remain untested. Never infer a native completion status from JSON syntax alone.
- No future labels/truth, nDCG, McNemar or Bootstrap are executed in this code. Yuqi owns the independent evaluator in draft PR #18.
- PR #17 private Mac↔Windows selection handoff is still blocked on the exact source `selections.json`. The statistical plan and March/April split are not frozen by this PR.
- Existing HW2 frozen artifacts and Yuqi's source are read-only. The untracked local `hw2/inference/run_worker_canary.py` must be preserved.
