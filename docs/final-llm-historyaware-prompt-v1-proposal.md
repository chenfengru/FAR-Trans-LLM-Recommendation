# Track B: history-aware Qwen3 Prompt Contract v1 (proposal)

**Date:** 6 December 2026  
**Status:** SOURCE AND SYNTHETIC TESTS ONLY. This is not a frozen/authorized historical experiment, a Qwen inference run, or a claim of accuracy gain.  
**Dependency:** Yuqi's Draft PR #43, CPU input bridge schema track-a-recent-buy-inputs-v1. The source module intentionally does not import unmerged PR #43; source records must first be verified against a separately trusted May input manifest and source/protocol receipt.

## 1. Target question and fixed comparison concept

Can a zero-shot history-aware Qwen3-4B reranker add top-ten recommendation value versus a prespecified deterministic pool-restricted Latest Buy baseline, on exactly the same users and Recent-Buy50 candidate assets, at an acceptable inference cost?

- **Cutoff:** May 1, 2021. Evaluation window proposed for joint freeze: May 1 to June 30, **end exclusive**: 60 days, consistent with G0/G1. June 30 labels are excluded.
- **Primary method/reference:** history-aware zero-shot Qwen3 reranking versus pool-restricted Latest Buy. Item-CF and the existing three-feature Control remain exploratory references.
- **Development status:** May has been exposed. It is not a fresh holdout. Prior official September–October test labels must not enter any new prompt/model/sample tuning or fine-tuning.
- **Claim boundary:** The LLM consumes additional candidate-only sequence details (counts, timestamps, buys), while restricted Latest Buy uses its deterministic recency/popularity rule. A performance difference is an incremental *recipe* comparison, not a pure causal attribution to LLM architecture or sequences alone. A no-sequence or strictly information-matched LLM ablation would require a separately agreed budget.

## 2. Source-only record contract

Accept one record with exactly these keys: payload, reference_only, sha256, ordered_pool_sha256, features_sha256, sequence_sha256.

Payload must contain: user_id; ordered_candidates (50 unique original assets); aligned features; candidate_buy_sequence (all pre-cutoff candidate-only purchases). Each feature row has asset_id, historical_buy_count, latest_buy_day, buy_age_days, distinct_buyers. Each sequence event has only asset_id and a naive ISO timestamp with explicit microseconds.

The module checks internal Yuqi-compatible canonical LF-JSON hashes; no extra or future-label keys; 50 unique candidate assets; exact feature alignment; integer and date consistency; full candidate sequence counts/last days; chronological pre-cutoff events; strict reference_only separation. It never uses the reference Top10 as a prompt field. Internal record integrity is **not proof** of raw-source authenticity; Yuqi's external source receipt and full manifest acceptance remain required before any real handoff.

## 3. No candidate-order answer shortcut

**Critical:** the canonical Recent-Buy50 first ten items equal restricted Latest Buy's Top10. Consequently canonical row order or position-derived C01…C50 labels would leak the baseline answer through input presentation.

- Canonical pool, original IDs, candidate membership and reference rankings remain unchanged in sealed private input/evaluation files.
- Alias assignment: 50 original IDs are sorted by a SHA256 key using a domain-separated *independent-alias* seed plus user/asset identifiers; aliases C01…C50 follow that hash order.
- Display order: the same 50 original IDs are independently sorted by a different *independent-display* SHA256 domain and seed. Neither process accesses canonical indices, reference rankings, future truth, or model predictions.
- Proposed synthetic-only seeds: display 20261206, alias 20261207. These defaults are **not final real-data settings**. Store separate canonical-pool, alias-map, display and prompt-message hashes; future tokenizer/rendered-token hashes must be sealed separately by the actual model adapter.
- Every sequence asset maps to the fixed alias. Strict JSON Top10 parsing inverse-maps exactly once into the original eligible assets; no invalid or unexpected IDs are accepted.
- Legitimate historical recency remains available as a feature. Independent presentation suppresses the *unintended positional shortcut*; it does not prove that the model is free of position bias. No 2x2 ID × position experiment is implied.

## 4. Features, history, output

The model receives **only** two chat messages: immutable system instruction plus a stable compact JSON user message.

Per-candidate data: alias, historical Buy count, latest Buy day (or null), integer age in days (or null), pre-cutoff distinct historical buying users. No original customer/asset IDs, category/profile, returns, suitability, news, risk estimates, future labels or Item-CF scores.

History view: all pre-cutoff Buy events for the 50 candidates, retaining repeats, ordered oldest-to-newest with deterministic equal-time bookkeeping. Transmit the **last 20 events** from that candidate-only sequence and disclose the full candidate-event count and whether truncation occurred. The 20-event ceiling is a **proposed engineering cap**, not validated by Qwen tokenizer or MLX performance; a final prompt/overflow policy must be frozen before real data.

Instruction: use supplied facts only, allow repeat recommendations, ignore input order/alias numbering, return exactly one complete JSON array of 10 distinct supplied aliases. Parser reuses main's strict hw2.inference.output_validation.parse_ranking and returns original IDs after one inverse map.

**Important acceptance limit:** strict JSON syntax and membership validation are NOT model-native EOS/finish reason, attempt, checkpoint, fallback, unserved-user, rendering or operational acceptance. The prior Draft PR #34 Qwen synthetic worker must be reviewed and adapted independently for this exact prompt. Do not silently adopt old official A0 output policies.

## 5. Sampling, evaluation, and compute gates

An outcome-blind hash sampler selects an explicit n from the complete pre-cutoff warm cohort, independent of input order. The proposed seed 20261208 and **target n=200** remain pending exact synthetic-only tokenizer/MLX speed/format preflight and team freeze **before** real outputs or truth inspection.

A 10,178-user full-May CPU exploratory summary is separate from LLM matched-subsample evaluation. Primary all-user binary nDCG@10 must compare identical sampled users, with empty truth retained; secondary nonempty mean and sample counts, full-truth candidate coverage, raw-valid/EOS/fallback/unserved, tokens/calls/latency and cost evidence. Never compare a CPU full-cohort average against an LLM sampled-cohort average as a matched intervention.

Need joint decisions before any execution: external manifest and selected-user pins, exact seeds and event cap, model/tokenizer/checkpoint/chat-template and rendered-token hashes, max prompt/completion tokens, deterministic decoding and native EOS, timeout/attempt semantics, invalid-response fallback and operational failure policy, logging, authorizations and final evaluation access.

## 6. Actual tests and review request

Source: individual/chenfengru/final_llm_v1/prompt_contract.py  
Tests: individual/chenfengru/final_llm_v1/test_prompt_contract.py  

From repository root:

    python -B -m unittest individual.chenfengru.final_llm_v1.test_prompt_contract -v

**Evidence:** The exact uploaded Python module and 14-test file were run locally in a separate standard-library synthetic test directory, using a local test-only copy of main's strict parse helper. **14/14 invented-only tests passed**, checking no reference/IDs in prompt, hashes, permutation independence, counts/dates, 20-event truncation, cutoff poison, strict completion and outcome-blind deterministic sample. The GitHub uploaded files were verified byte-for-byte against the locally tested versions via Git blob SHAs. This is **not** a full repository CI run, not the combined PR #43 bridge test, not a Qwen/MLX smoke, and not a real-data test.

**Yuqi review requested:** verify that this v1 contract matches the new input-only PR #43 records, especially sequence count/date consistency, private manifest handoff, candidate/alias/display hashes, no unintended reference leakage, and native acceptance requirements. **No May real-data preparation/scoring, model calls, merged PRs or modification of April300/A0/G0/G1 are requested by this document.** AI-assisted implementation and disclosure recorded.


## 7. Offline synthetic Qwen3 preflight — commands and interpretation (6 Dec)

Source: individual/chenfengru/final_llm_v1/preflight.py
Mock/stdlib tests: individual/chenfengru/final_llm_v1/test_preflight.py

**Cannot be executed on this assistant's Linux host as a genuine Apple MLX run.** The author's Mac with its locally cached Qwen3-4B snapshot is required. This addition prepares an explicit, one-attempt synthetic model preflight, and it has NOT completed the Mac execution gate. GitHub-side publication is not independent test execution.

From the local FAR-Trans repository root, avoid altering your working tree by creating a separate worktree:

    git fetch origin feature/chen-final-historyaware-prompt-v1
    git worktree add --detach ../far-trans-qwen-preflight origin/feature/chen-final-historyaware-prompt-v1
    cd ../far-trans-qwen-preflight

    PY="$HOME/Practical-DeepLearning/week09_llm/.venv-mlx/bin/python"
    MODEL="$HOME/.cache/huggingface/hub/models--Qwen--Qwen3-4B/snapshots/1cfa9a7208912126459214e8b04321603b3df60c"
    test -x "$PY" && test -f "$MODEL/config.json" || { echo "Local MLX Python or offline Qwen snapshot missing"; exit 1; }

    # Source/synthetic contract tests; no model.
    PYTHONDONTWRITEBYTECODE=1 "$PY" -m unittest \
      individual.chenfengru.final_llm_v1.test_prompt_contract \
      individual.chenfengru.final_llm_v1.test_preflight -v

    # Phase 1 — only fake inputs; standard library; emits hashes and byte size.
    PYTHONDONTWRITEBYTECODE=1 "$PY" -m individual.chenfengru.final_llm_v1.preflight \
      --phase contract

    # Phase 2 — offline local tokenizer only, TWO role messages, thinking disabled.
    HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1 \
      "$PY" -m individual.chenfengru.final_llm_v1.preflight \
      --phase tokens --model "$MODEL" --max-input-tokens 8192

    # Phase 3 — opt-in, exactly ONE real Qwen generation on invented assets.
    # Only after phase 2 passes. A child timeout never retries automatically.
    HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1 \
      "$PY" -m individual.chenfengru.final_llm_v1.preflight \
      --phase mlx --model "$MODEL" --max-input-tokens 8192 \
      --max-output-tokens 256 --timeout-seconds 180

The script uses a single **invented user**, 50 **invented assets**, 60 fabricated Buy events of which the last 20 are shown. It has **no CLI option to read real datasets, labels or private user files**. Offline environment flags and local-files-only tokenizer loading prevent automatic Hugging Face downloads; if the specified model snapshot is absent, STOP and report that blocker rather than downloading a different checkpoint.

Phase tokens does **not** load weights. It renders the exact [system, user] messages with the local Qwen tokenizer and enable_thinking=False, reports actual input_tokens and rendered_token_ids_sha256, and fails if the input exceeds the proposed 8192-token engineering guardrail. Token limits and 20-event cap are **preflight assumptions**, not frozen experiment decisions.

Phase mlx first repeats the tokenizer gate, then starts one supervised child using the same two-message template with thinking disabled, greedy sampling, max 256 new tokens and 180-second ceiling. The child rejects token-ID drift from the parent and records actual EOS/finish reason, strict syntax, model call acceptance, generation tokens, elapsed loading/generation seconds and macOS peak RSS (where supported). Timeout or nonzero child exit is an operational failure **with no accepted prediction and no fallback**, not a successful synthetic test. Complete returned but invalid JSON is separately not accepted. The summary returns exit code **0 only when one generation is natively complete and strictly valid**. A local synthetic-only JSON receipt lives under a freshly created OS temp directory (receipt_dir). Never upload raw user data or model files.

**Pass criteria before any real-data request:**
1. Local tests pass; both chat roles unchanged and Qwen thinking disabled.
2. Actual tokenizer renders the two messages; token count within the stated guardrail; child and parent token hashes match.
3. Exactly one generated JSON list of **10 unique C01–C50 aliases**, native EOS stop, one-time inverse mapping, no fallback/operational error.
4. Save local exact Python/package versions, config/chat-template/token IDs hashes and measured load/generation time. Weights are not cryptographically attested by this preflight; local cached snapshot identity remains provisional.
5. Owner and Yuqi independently review compatibility between the tokenized two-role contract and the still-Draft #43 input manifest/native acceptance adapter.

**Not covered:** full May user cohort, any labels, stochastic repeatability, actual production fallback, multi-user memory scaling, the final 200-user call/time budget, official Final CSV, and any accuracy improvement. This preflight does **not** unlock the prior #32/#39 data/execution gates by itself.


## 8. Pinned official Qwen3-4B MLX 4-bit synthetic generation trial (6 Dec)

**Choice:** Official Qwen MLX quantization repository, not a third-party conversion: `Qwen/Qwen3-4B-MLX-4bit`, **immutable revision** `52a5ab34fa604bc8af6d3ce0cac0cab10b7eb495` (official verified commit, tokenizer_config.json updated with Qwen3 non-thinking switch). The public model repository lists ~2.15 GB of model+tokenizer files (one model.safetensors ~2.14 GB). The owner has 24GB unified memory, but sufficient available disk/RAM is still a local precondition, not an observed successful inference.

Source references:
- https://huggingface.co/Qwen/Qwen3-4B-MLX-4bit/tree/main
- https://huggingface.co/Qwen/Qwen3-4B-MLX-4bit/commit/52a5ab34fa604bc8af6d3ce0cac0cab10b7eb495

Do NOT reuse the previously reported original Qwen3-4B `input_tokens=2546` or chat-template SHA as if they were measured for this quantized checkpoint. Token counts and template/token hashes must be recorded anew from its **own** tokenizer. Quantized vs unquantized are distinct method configs.

**Run from the existing detached `far-trans-qwen-preflight` worktree on the user's Mac:**

```bash
PY="$HOME/Practical-DeepLearning/week09_llm/.venv-mlx/bin/python"

"$PY" - <<'PY'
from pathlib import Path
import hashlib, json, shutil
from huggingface_hub import snapshot_download

repo = "Qwen/Qwen3-4B-MLX-4bit"
rev = "52a5ab34fa604bc8af6d3ce0cac0cab10b7eb495"
free_gib = shutil.disk_usage(Path.home()).free / (1024**3)
print(f"Available disk: {free_gib:.2f} GiB")
if free_gib < 5:
    raise SystemExit("Insufficient disk headroom (<5 GiB); no download attempted")
path = Path(snapshot_download(
    repo_id=repo, revision=rev,
    allow_patterns=["config.json", "model.safetensors", "model.safetensors.index.json",
                    "tokenizer.json", "tokenizer_config.json", "vocab.json", "merges.txt",
                    "special_tokens_map.json", "added_tokens.json", "*.jinja"],
    max_workers=2,
))
config = json.loads((path / "config.json").read_text())
q = config.get("quantization") or config.get("quantization_config") or {}
bits = q.get("bits")
if bits != 4:
    raise SystemExit(f"Quantization config not verified as 4-bit: {q!r}")
weights = list(path.glob("*.safetensors"))
if not weights or any(p.stat().st_size == 0 for p in weights):
    raise SystemExit("Missing or empty local MLX weight file")
print("Local pinned snapshot:", path)
print("Quantization:", q)
print("Weights:", [(p.name, p.stat().st_size) for p in weights])
print("config_sha256:", hashlib.sha256((path/"config.json").read_bytes()).hexdigest())
PY

MODEL="$HOME/.cache/huggingface/hub/models--Qwen--Qwen3-4B-MLX-4bit/snapshots/52a5ab34fa604bc8af6d3ce0cac0cab10b7eb495"

HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 "$PY" -B \
  -m individual.chenfengru.final_llm_v1.preflight \
  --phase tokens --model "$MODEL" --max-input-tokens 8192

HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 "$PY" -B \
  -m individual.chenfengru.final_llm_v1.preflight \
  --phase mlx --model "$MODEL" --max-input-tokens 8192 \
  --max-output-tokens 256 --timeout-seconds 180
```

The user should run the **tokenizer command first** and only run the generation command after it passes, so an unexpected quantized model tokenizer/template difference is caught without allocating weights. This is a fixed **single synthetic attempt**. The parent starts one timeout-supervised child; tokenizer SHA/IDs must match child before generation; failed timeouts do not retry or auto-fallback. Local receipt under a fresh OS temp directory, no user-level May/official records. A syntactically complete JSON Top10 **without native EOS stop** still fails model acceptance.

**Pending observations before the team can freeze a method:** real quantized tokenizer input_tokens, full chat template/token ID hash, exact checkpoint config and quantization settings, MLX-LM version, verified model/native EOS, strict JSON Top10, original-asset inverse mapping, latency, max memory observation and owner source/manifest execution gates. All remain unknown until the Mac user supplies the actual run receipt. Qwen's model guidance suggests non-greedy decoding for non-thinking mode, whereas this engineering preflight deliberately keeps the existing deterministic greedy setting; this is a design constraint, not evidence that greedy is quality-optimal.


## 9. Eight-case synthetic-only stability and resource stress (6 Dec)

Source: individual/chenfengru/final_llm_v1/synthetic_stress.py and test_synthetic_stress.py.

**Why:** The first actual Mac synthetic Qwen3-4B-MLX-4bit one-user generation was accepted (strict JSON Top10, native EOS true, 2546 input tokens, 42 generated tokens, 1.95s load, 5.00s generation). This **one sample** does not determine operational reliability, variability across prompts, memory stability or a valid 200-user budget.

**Exactly eight invented-only cases:** 0, 1, 5, 19, 20, 21, 60 and 300 candidate Buy events per invented user. The transmitted sequence is capped at last 20; 0 is an explicit synthetic edge control, **not** a claim that the real warm cohort contains cold users. Full source events remain invented, validated prior to truncation, and no real May source is read.

**A single supervised child process** loads the pinned official 4-bit model once and issues one deterministic, independent model generation per invented user, with a new KV cache and no cross-user conversation/history. Parent validates all eight exact System+User rendered token ID hashes prior to launching child; the child validates the exact same per-user tokens against its loaded model tokenizer. No retries, fallback, model download, real scoring, retraining or artifact publication. Results are saved as **local-only synthetic receipts**, including each raw synthetic output. Invalid completed responses are counted as failures, not replaced by a baseline. The parent deadline is **600 seconds for the entire 8-user child**.

**Memory:** record MLX get_active_memory(), get_cache_memory() and get_peak_memory() (official MLX 0.32.4 interfaces), plus process RSS. All are allocator/process views, **not a measurement of total system-wide unified-memory use or swap pressure**. Avoid describing the earlier 807 MiB worker RSS as total model RAM.

**From the isolated preflight worktree** (no shell comments to avoid zsh interactive # warning):

```bash
git fetch origin feature/chen-final-historyaware-prompt-v1
git switch --detach origin/feature/chen-final-historyaware-prompt-v1

PY="$HOME/Practical-DeepLearning/week09_llm/.venv-mlx/bin/python"
MODEL="$HOME/.cache/huggingface/hub/models--Qwen--Qwen3-4B-MLX-4bit/snapshots/52a5ab34fa604bc8af6d3ce0cac0cab10b7eb495"

PYTHONDONTWRITEBYTECODE=1 "$PY" -m unittest \
  individual.chenfengru.final_llm_v1.test_prompt_contract \
  individual.chenfengru.final_llm_v1.test_preflight \
  individual.chenfengru.final_llm_v1.test_synthetic_stress -q

HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 "$PY" -B \
  -m individual.chenfengru.final_llm_v1.synthetic_stress \
  --phase tokens --model "$MODEL" --max-input-tokens 8192

HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 "$PY" -B \
  -m individual.chenfengru.final_llm_v1.synthetic_stress \
  --phase mlx --model "$MODEL" --max-input-tokens 8192 \
  --max-output-tokens 256 --timeout-seconds 600
```

Run the three commands sequentially and **stop if the previous step fails**; don't use the earlier one-user output as proof that the 8-case test has passed. Only --phase mlx loads weights, with one supervised child. A nonzero exit means at least one generation was not accepted or an operational error occurred; the local receipt (path in output) contains per-case detail. Store per-case metrics for all eight, not only valid generations.

Before a matched real historical experiment, review input-token distribution, EOS and strict JSON success rate over the eight scenarios, median and worst-case latency separated from model load, allocator peaks versus RSS and any invalid outputs. The 20-event cap and tentative 200-user sample remain unapproved. No original user IDs, official labels, future truth, or May evaluation were accessed in this synthetic stress design.

The new stress suite has been committed as source and invented-only tests, **not yet run on the author's Mac**. This section does not claim eight real model results or remove any data/execution authorization condition.
