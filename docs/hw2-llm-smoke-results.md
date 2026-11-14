# Phase 1: actual three-user MLX smoke test

Status: completed; the frozen configuration is NOT ready for a full cohort run.
This supersedes the earlier disk-blocked checkpoint in hw2-llm-phase1-review.md.
No future labels were inspected and no real nDCG or Starter evaluation was run.

## Environment and unchanged configuration

Branch: feature/chenfengru-hw2-llm-reranking. HEAD remains
80f81170376fb7e588baa2cac569b005a465eff7. No commit, push or merge.

The project, existing model snapshot and isolated environment are on the same
actual volume, /System/Volumes/Data (/dev/disk3s5). It had about 16 GiB free
before resuming, exceeding the unchanged 5 GiB pre-load guard. Nothing was
deleted, reinstalled or redownloaded. Last available space: 15389671424 bytes
(14.33 GiB); available space can change with other system activity.

Hardware: Apple M4 Pro, 24 GiB unified memory. Python 3.12.12 isolated in
.local/llm-venv. MLX-LM 0.32.2, MLX/MLX-Metal 0.32.4, Transformers 5.23.0.
All 38 resolved inference distributions and wheel hashes are in
hw2/inference/requirements-mlx-py312-macos.lock. Full installed package versions
are also recorded in the private frozen-run-contract.json. pip check exited 0.

Model: mlx-community/Qwen2.5-7B-Instruct-4bit.
Revision: c26a38f6a37d0a51b4e9a1eb3026530fa35d9fed.
Weight SHA-256:
86110f368236b53cf4c2336f991a85703b17bcc60bb75f292b4002ec0219f071.
All ten existing snapshot files were hash-checked before load; no download occurred.

Chat template SHA-256: cd8e9439f0570856fd70470bf8889ebd8b5d1107207f67a5efb46e342330527f.
The actual pinned tokenizer chat template was applied with a user message and
add_generation_prompt=True. The rendered prompt and template are saved locally.
No profile, asset name, future truth, deterministic score or extra ranking signal
was supplied. Prompt instructions were NOT changed after observing outputs.

Frozen manifest SHA-256:
fa5649afdf938ebb3a68447cc7e9fe4027c11df3ee1c3fb9b41cca25b7901be6.
Protocol SHA-256:
50efd4aeb415ba6f0c66dd0793a7c2033cdc32a42b86b58eebbca3e81eaf3417.
The preflight checked all 100 ordered CBF pools and all 5,000 feature rows.
Payload parity was independently checked again for the three attempted users.

## Predetermined selection and actual attempts

Exactly three users: manifest indices 0, 1 and 2, in frozen cohort order.
This selection was declared and recorded before inference, and independently
matched the earlier smoke-preflight.json. It is neither random nor selected by
quality. There was one generation per user, no retries, no synthetic generation
substituted for a real response, and no changes between attempts.

Greedy argmax decoding, temperature 0, seed 0, batch size 1, 512-token maximum,
prefill step 2048, fresh unquantized KV cache for every user, no logits processors,
no draft model/adapters. Offline local loading with remote-code trust disabled.

| Selected user ordinal | Input tokens | Generated tokens | MLX prompt seconds | MLX generation seconds | Wall inference seconds | Raw output |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 1382 | 512 | 4.289171 | 9.157716 | 14.010507 | truncated; invalid |
| 2 | 1356 | 512 | 3.340667 | 9.114451 | 12.466480 | truncated; invalid |
| 3 | 1546 | 512 | 3.821353 | 9.304760 | 13.137674 | truncated; invalid |


All three finish reasons were length. All 512 generated tokens in each attempt
were non-EOS tokens. MLX prompt time includes first-token processing; generation
time is reconstructed from the backend's token-count/throughput measurements.
These backend scopes and wall time are not identical. Time to first streamed
response was 4.842271,
3.341712, and
3.822683 seconds respectively.

Independent strict JSON/candidate validation rejected all three raw completions.
They did not provide complete valid JSON arrays of ten distinct allowed IDs.
No repairs were applied. Counts: 3 attempts, 0 valid raw outputs, 3 truncation/
validation failures, 0 generation exceptions/timeouts, 0 repairs, 3 explicitly
logged deterministic-control fallbacks. Each fallback was independently checked
against the same frozen rows and produced ten distinct permitted candidate IDs.
Fallback validity must not be reported as successful LLM output validity.

## Measured resources

Model loaded successfully in 1.203398834 seconds
(after imports and file verification). Active/peak MLX memory immediately after
load: 4287507464 bytes. Peak MLX allocation across
attempts: 5195498600 bytes
(5.195 GB,
4.839 GiB).
Process maximum RSS: 1516142592 bytes. RSS and
MLX allocation have different accounting scopes; do not add them or interpret
RSS alone as total unified-memory use.

Three-user inference loop: 39.641906833 seconds, including
local input/result journaling and cache cleanup, excluding model load and
preflight/import overhead. These are measured smoke timings, not projected
100-user or per-method evaluation runtimes.

## Actual command and checks

The following process exited 0. That means the smoke workflow completed and
logged its invalid outputs; it does NOT mean three valid LLM rankings were obtained.

```sh
PYTHONHASHSEED=0 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 .local/llm-venv/bin/python hw2/inference/run_smoke.py \
  --baseline outputs/hw2/chen_baseline_seed0_a \
  --manifest outputs/hw2/chen_manifest_seed0_pr9/manifest.json \
  --prompt-source outputs/hw2/pr9-source-71c4a59/feature_prompt.py \
  --model .local/models/qwen25-7b-instruct-4bit/c26a38f6a37d0a51b4e9a1eb3026530fa35d9fed \
  --model-inventory outputs/hw2/llm_phase1_environment/model-inventory.json \
  --output-dir outputs/hw2/chen_llm_smoke_phase1
```

Post-run independent checks verified: exactly three attempt files, the predeclared
selection, raw output rejection, fallback IDs, feature transmission parity and
source hashes matching the pre-generation contract. No raw user identifiers or
responses are copied into this document. All 78 original saved output/Starter
files matched their pre-task hashes. The adapter's evaluation-file access guard
remained active; post-run validation also used that guard and read no labels.

Regression check: PYTHONHASHSEED=0 .local/llm-venv/bin/python -m unittest discover
-s hw2/tests -q: 36 passed in 0.146 s, exit 0. git diff --check exited 0.
Dependency check passed, exit 0. The unchanged instructor suite previously passed
58 tests during Phase 1 setup; no new instructor changes required a repeat run.

## Local artifacts and next approval

Private directory: outputs/hw2/chen_llm_smoke_phase1/.
It contains selection.json, model-load.json, frozen-run-contract.json,
chat-template.txt, input-0/1/2.json, attempt-0/1/2.json, smoke-summary.json and
smoke-verification.json. Input/attempt files include real routing identifiers,
rendered prompts, raw responses and token IDs. Keep these ignored and local.

The runtime/model combination is usable on this Mac, and disk headroom is now
sufficient. The current completion configuration is not ready for full inference:
0 of 3 raw outputs met the required schema. Do not automatically change the
prompt, raise the token cap, repair outputs, or rerun these users. Any proposed
formatting/truncation investigation should use synthetic inputs first and be
separately approved/frozen before another cohort run, without evaluation labels.
The full-run driver, robust external timeout/resume handling and evaluation
integration remain outside this limited smoke test.

No 100-user inference, Starter evaluation, quality comparison, commit, push or
merge occurred. Actual tool calls and results remain in the native Codex session.
