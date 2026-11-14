# Frozen 100-user inference

One genuine run used `mlx-community/Qwen2.5-7B-Instruct-4bit` revision `c26a38f6a37d0a51b4e9a1eb3026530fa35d9fed` on an Apple M4 Pro with 24 GiB unified memory, macOS 26.6.2 arm64. Python 3.12.12, MLX/MLX-Metal 0.32.4, MLX-LM 0.32.2 and Transformers 5.23.0 were frozen; the complete [dependency lock](../../hw2/inference/requirements-mlx-py312-macos.lock) records the remaining versions.

The Phase 1B format-only revision was frozen before full inference. It used the pinned Qwen chat template once, with `add_generation_prompt=True`, greedy temperature 0, seed 0, `PYTHONHASHSEED=0`, maximum 512 generated tokens, prefill step 2048, batch size one and a fresh KV cache for each user. The persistent worker loaded the model once. There were no repairs, retries, automatic resumes or protocol deviations.

All 100 ordered CBF Top-50 pools and all 5,000 manifest rows passed preflight. Inputs contained only candidate IDs and the same three historical features: prior asset buys, category affinity and normalized popularity. Profiles, asset names, future truth and the deterministic scoring formula were excluded from LLM inputs.

| Measurement | Saved observation |
|---|---:|
| Sealed outcomes / final responses / adapter events | 100 / 100 / 100 |
| Valid LLM outputs / deterministic fallbacks | 77 / 23 |
| EOS stops / truncations | 100 / 0 |
| Input tokens, total / mean | 155,203 / 1,552.03 |
| Generated tokens including EOS, total / mean | 13,048 / 130.48 |
| Generated non-EOS tokens | 12,948 |
| User wall time mean / median / p95, seconds | 6.1922 / 6.2605 / 6.6671 |
| Prompt scope mean / generation scope mean, seconds | 3.8357 / 2.3429 |
| First response mean, seconds | 3.8392 |
| Model load, seconds | 1.1403 |
| Whole runner, seconds | 623.5467 |
| Peak MLX allocation, bytes | 5,302,683,544 |
| Worker RSS high-water mark, bytes | 2,650,750,976 |
| Active MLX bytes after loading | 4,287,507,464 |
| Free disk after run, bytes | 13,659,549,696 |

Execution was recorded from 2026-11-14 18:29:27 to 18:39:50 UTC, exit 0. Whole-run time includes preflight, loading, generation, journaling and shutdown. Stream timing scopes can include consumer/persistence overhead; they are not isolated GPU kernel benchmarks. RSS and MLX allocation measure different scopes and must not be added. Disk availability is the historical post-run measurement, not a claim about current space. One model load is supported by one successful worker-session record, one invocation and the committed worker's load-once path; the full run was not separately instrumented with a profiler.
