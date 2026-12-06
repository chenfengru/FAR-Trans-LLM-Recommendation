# Synthetic constrained listwise decoding v1

Approved source prototype only. No model inference was executed during development.
Frozen V1 messages are used for BOTH arms; V2 is closed and is not used as a prompt.
No V1/V2 source or saved evidence is modified. No fallback, retries, repair,
post-generation deduplication, labels, real users or scoring are supported.

## Language and completion

Only compact JSON arrays containing ten different C01–C50 strings are accepted by
the constraint. No whitespace, escapes, extra keys or zero-length token fragments.
The immutable state tracks JSON phase, alias prefix and completed/used aliases.
Full token fragments are simulated, including fused delimiters and several state
transitions. Shared alias prefixes are allowed; duplicates are blocked only when
an alias closes. Legal logits are untouched; illegal logits become negative
infinity. No additional ranking score is introduced. Non-finite legal logits,
empty masks, state corruption and impossible callback histories fail closed.

The pinned tokenizer is indexed ONCE per worker into identity-decoding ASCII
fragments grouped by first character; there is no per-step full-vocabulary decoding.
Actual tokenizer tests verify single-character coverage for every grammar character,
100 encoded complete lists, each of the 50 aliases in a complete reachable list,
and arbitrary legal-path completion on all eight cases. A compact list is 61 ASCII
characters, every content token advances at least one, and EOS requires one token:
the conservative bound is 62 tokens. The processor checks budget feasibility and
requires budget >=62; the experimental runner keeps the original fixed budget256.
Whitespace exclusion prevents infinite progress-free formatting paths. This is a
restricted decoding language, not a general JSON grammar or a relaxed parser.

## MLX callback integration

The installed mlx-lm 0.31.3 generate.py SHA is pinned to
`270778ad53eaca55a8533d82e6752660fe5d2605c4aa0879b48a50a91f69345f`.
Under its normal text prefill, the first processor callback sees the final prompt
token; the worker passes that exact expected tail. It is not counted as generation.
Subsequent callbacks must extend the same history by one sampled token, or repeat
the same history without advancing state. Rewinds, altered prefixes, skipped
callbacks and selections outside the previous mask fail closed. No mutable state
is driven by the outer stream consumer. The lookahead callback can consume EOS;
the completed state is absorbing for EOS and rejects further content. Early EOS
is masked. After a ten-item closing bracket only pinned EOS151645 is allowed.
Each attempt has an independent Processor and fresh KV cache; initial batching and
speculative decoding are unsupported. The runtime fails on version/source drift.

EOS is **constraint-enforced completion**, not spontaneous instruction compliance.
The final raw decoded string must exactly equal the state-machine bytes, pass the
unchanged V1 strict decoder, and have a native stop/EOS event. No synthetic EOS
metadata is invented. Timeouts/OOM/worker errors can still prevent completion.

## Paired experiment (prepared, NOT RUN)

Original 0/1/5/19/20/21/60/300 synthetic-event cases, one free and one constrained
attempt each; balanced arm ordering, one model load, 16 independent KV caches,
seed0, temperature0, prefill2048, no KV quantization, max input8192/output256,
non-thinking two-role template, unchanged pinned official 4-bit checkpoint and
config. Parent/child prompt/token hashes must match. The static vocabulary is
shared, constraint state is not. No new system wording or prompt namespace exists.

JSON and REPORT.md retain raw rankings, per-pair first differing alias rank,
strict validity, unique/duplicate slots, purchased/unpurchased selections, EOS,
input/output tokens, full generation latency, processor wall time, forced-mask
steps, unmasked-argmax interventions, MLX active/cache/cumulative peak and failures.
Processor timing includes synchronization/telemetry and is not a pure CPU or causal
overhead measurement. Mask intervention count can include the installed engine's
extra lookahead computation; it is callback-level telemetry. Null divergence is
also used for unparseable outputs, so inspect raw evidence. Native invalid free
outputs remain failures rather than being replaced. Operational failure stops the
suite. The inherited supervisor enforces 600 seconds, escalates terminate/kill,
confirms exit and never retries/replaces the worker. Outputs must be in a new
private directory; source and hashes are retained. The gate is eight strictly
accepted, observed-EOS constrained outputs, not recommendation quality evidence.

## Verification and command for later approval

Tests use standard library plus the existing tokenizers/numpy installation; no
MLX model or weights are loaded. The fake worker calls the real processor through
a NumPy-backed MLX stub and reproduces pre-yield lookahead and terminal EOS. It
checks masks, model-call kwargs, state isolation, saved raw outputs and failure stop.
Actual offline tokenizer files are required; missing files fail tests, not skip.

From this experimental branch's repository root:

```sh
PY="$HOME/Practical-DeepLearning/week09_llm/.venv-mlx/bin/python"
MODEL="$HOME/.cache/huggingface/hub/models--Qwen--Qwen3-4B-MLX-4bit/snapshots/52a5ab34fa604bc8af6d3ce0cac0cab10b7eb495"
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HF_DATASETS_OFFLINE=1
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0

"$PY" -B -m unittest \
 individual.chenfengru.final_llm_v1.test_prompt_contract \
 individual.chenfengru.final_llm_v1.test_preflight \
 individual.chenfengru.final_llm_v1.test_synthetic_stress \
 individual.chenfengru.final_llm_v2.test_paired_stress \
 individual.chenfengru.final_llm_constrained_v1.test_constraint \
 individual.chenfengru.final_llm_constrained_v1.test_worker -v

"$PY" -B -m individual.chenfengru.final_llm_constrained_v1.runner \
 --phase tokens --model "$MODEL"

# Only after review/approval; this command makes 16 synthetic model calls:
"$PY" -B -m individual.chenfengru.final_llm_constrained_v1.runner \
 --phase mlx --model "$MODEL" \
 --output "$HOME/Private/FAR-Trans-Synthetic/constrained-v1-paired-$(date +%Y%m%d-%H%M%S)"
```

No dependency upgrade/download path exists. Tokenizer SHA, config hash, revision,
weight-file size and EOS are checked; weights are NOT fully cryptographically
attested. Genuine Metal execution, latency, memory pressure and the engineering
gate remain unverified until separately approved model execution. Fake-worker
success is not model success. No external independent code approval is claimed.

Development verification: 75/75 tests passed in the existing MLX Python environment
(61 preserved V1/V2 regressions plus 14 new tests). Actual offline tokenizer
preflight found 66 usable ASCII fragments and identical free/constrained prompt
hashes for all eight cases; input lengths remain 1772, 1817, 1997, 2519, 2554,
2554, 2546 and 2555. Pure/fake-worker tests and tokenizer checks execute no model.
Source review checked unchanged prompt/feature/mapping construction, full-fragment
uniqueness, exact legal-logit preservation, fail-closed masks, callback timing,
budget reachability, explicit constrained EOS and private raw receipt retention.
