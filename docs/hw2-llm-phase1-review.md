> Historical checkpoint: disk headroom was later restored and the approved three-user test completed. See [actual smoke results](hw2-llm-smoke-results.md). The blocked status below describes the earlier setup attempt.

# Phase 1 review: setup complete, real inference waiting for disk headroom

Branch: feature/chenfengru-hw2-llm-reranking. Base remains
80f81170376fb7e588baa2cac569b005a465eff7. No commit, push or merge.

## Actual status

The isolated environment, pinned snapshot and inference adapter are prepared.
The real three-user smoke generation has NOT run. Model load has NOT been
attempted, and no real output tokens, inference memory measurements, model
latencies or output-validity results are available. Do not interpret synthetic
parser tests as model inference. The frozen configuration is not yet verified
ready for a full run.

At the last recorded check, free disk was 2,445,791,232 bytes (about 2.28 GiB).
The adapter requires 5 GiB free before loading the model to retain headroom for
runtime paging and system operation. This is an implementation resource guard,
not an external approval policy. Disk initially showed about 13 GiB free.
No existing models/caches were deleted. Free approximately 3–5 GiB and recheck
before resuming; no reinstall or second weight download is needed.

## Installed and verified

- Dedicated .local/llm-venv, Python 3.12.12, isolated from baseline Python 3.10.11.
- MLX-LM 0.32.2, MLX/MLX-Metal 0.32.4, Transformers 5.23.0.
- 38 inference distributions resolved, installed and recorded with exact wheel
  SHA-256 values in hw2/inference/requirements-mlx-py312-macos.lock.
- Full installed versions including bootstrap pip are saved privately in
  outputs/hw2/llm_phase1_environment/pip-freeze-all.txt; resolver artifacts and
  wheel URLs/hashes are in pip-install-report.json. pip check exited 0.
- Imports and basic synchronized Metal arithmetic passed on Apple M4 Pro.
  Device memory: 25,769,803,776 bytes; recommended GPU working set:
  19,069,665,280 bytes. These are hardware limits, not model memory measurements.
- The approved snapshot is stored once under .local/models/qwen25-7b-instruct-4bit/
  c26a38f6a37d0a51b4e9a1eb3026530fa35d9fed. Ten files, 4,295,888,342 bytes total.
- Repository: mlx-community/Qwen2.5-7B-Instruct-4bit. Revision:
  c26a38f6a37d0a51b4e9a1eb3026530fa35d9fed.
- Weight SHA-256:
  86110f368236b53cf4c2336f991a85703b17bcc60bb75f292b4002ec0219f071.
  Every file was verified against the pinned Hub metadata: LFS SHA-256 or Git
  blob identity. model-inventory.json records all ten file hashes.
- The download had a read timeout near completion and automatically resumed the
  same partial file; final hashes passed. This is a download event, not an LLM
  inference failure or retry. No duplicate model snapshot was fetched.
- The original download verifier used a whole-file buffer for hashing. It was
  corrected to streaming 4 MiB chunks for subsequent use. Do not infer model
  inference memory usage from setup/download activity.

## Adapter and input isolation

hw2/inference/run_smoke.py exposes only a three-user smoke path. The selection
is exactly manifest indices 0, 1 and 2, in cohort order; not random and not
chosen from labels or quality scores. Selection was declared before inference
and recorded privately in smoke-preflight.json.

The actual frozen-manifest preflight passed: 100 ordered pools and 5,000 feature
rows, strict scoring schema/quantization, original cohort order and exact
transmission of Yuqi's four columns (candidate ID plus three numeric features).
No source feature recomputation or additional ranking signals were introduced.

Manifest SHA-256:
fa5649afdf938ebb3a68447cc7e9fe4027c11df3ee1c3fb9b41cca25b7901be6.
Protocol SHA-256:
50efd4aeb415ba6f0c66dd0793a7c2033cdc32a42b86b58eebbca3e81eaf3417.
Contexts SHA-256:
dec2d41c4ff52072b4f548102c102f0aacc743466204ccdf627f58f90e75427d.

Yuqi's unchanged prompt source SHA-256:
068edab61bdd6f9eb3bf10d926a8f690321bfdd8c1df043e06b04d2c8c19694b.

Before future generation, the adapter applies the pinned tokenizer's actual
chat template, stores its hash and the rendered prompts privately, then writes
an exclusive-create run contract. It uses greedy decoding, max 512 tokens,
MLX/Python seed 0, serial generation and a fresh unquantized KV cache per user.
There is no prompt repair/tuning or generation retry. The strict parser rejects
fences/commentary, wrong types, duplicates, out-of-pool IDs, bad counts and
incomplete JSON. Invalid generations are separately marked failed and use an
explicit deterministic-control fallback based only on the same feature rows.

An open-event guard blocks transactions.csv, predictions.csv, per_user.csv,
metrics.json and saved evaluation examples/summaries. No real future purchase
labels were loaded, no cohort nDCG was calculated and no Starter evaluation run
was invoked. Source/previous-output preservation checks only hash file bytes.

## Actual checks and commands

All completed with exit 0:

```sh
/opt/homebrew/bin/python3.12 -m venv .local/llm-venv
.local/llm-venv/bin/python -m pip install --no-cache-dir --report <private-resolver-report> mlx-lm==0.32.2 mlx==0.32.4
.local/llm-venv/bin/python -m pip check
PYTHONHASHSEED=0 .local/llm-venv/bin/python -m unittest discover -s hw2/tests -q
PYTHONHASHSEED=0 python3 -m unittest discover -s third_party/teacher_far_trans -v
git diff --check
```

The last HW2 suite: 36 tests passed in 0.145 s (includes 13 new smoke tests).
Unchanged instructor suite: 58 passed in 0.626 s. Tests use synthetic fixtures;
no synthetic responses are reported as real model generations. The real-input
preflight was a separate no-inference call to load_inputs, with evaluation-file
access blocked. Isolated MLX import/Metal arithmetic and download verification
also exited 0. All 78 previously saved output/Starter files matched their
pre-task hashes, and deterministic ranking/instructor tracked files are unchanged.

## Resume command, NOT executed yet

After enough disk space is available, use the existing environment and snapshot:

```sh
PYTHONHASHSEED=0 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 .local/llm-venv/bin/python hw2/inference/run_smoke.py \
  --baseline outputs/hw2/chen_baseline_seed0_a \
  --manifest outputs/hw2/chen_manifest_seed0_pr9/manifest.json \
  --prompt-source outputs/hw2/pr9-source-71c4a59/feature_prompt.py \
  --model .local/models/qwen25-7b-instruct-4bit/c26a38f6a37d0a51b4e9a1eb3026530fa35d9fed \
  --model-inventory outputs/hw2/llm_phase1_environment/model-inventory.json \
  --output-dir outputs/hw2/chen_llm_smoke_phase1
```

The adapter will retain load/memory statistics, input and output token counts,
backend prompt/prefill and generation timings, first-response and wall timings,
raw completions, parsing decisions and fallback records. Raw routing identifiers,
prompts and responses stay in ignored outputs. Backend prompt timing includes
first-token work; backend generation counts can include the terminal EOS token.
The deadline is checked at streaming token boundaries, not enforced by an
external process watchdog. Full-run timeout/resume/evaluation hardening remains
future work even if all three smoke outputs validate.

## Review scope and remaining limitations

New source: download_model.py, output_validation.py, run_smoke.py, dependency
lock and test_llm_smoke.py. Documentation: original LLM plan plus this review.
No approved deterministic-control source was changed. No full-run driver or
100-user evaluation was implemented or executed in Phase 1.

Model/tokenizer loading compatibility remains untested until resource headroom
is restored. A successful basic Metal test is not proof the complete model loads
or produces valid rankings. No quality conclusion, personal student verification
or team-policy agreement is claimed. The native Codex session retains the actual
setup commands, failures/retry and test results for submission.
