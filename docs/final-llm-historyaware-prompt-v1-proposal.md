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
