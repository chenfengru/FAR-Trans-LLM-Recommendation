# Synthetic Prompt V2: controlled system wording

Experimental branch only. No real records, labels, official scoring, fallback,
retry, output repair or model replacement. No new MLX generation was run while
implementing this module. V1 source and tests remain byte-identical to f682ccf.

## Confirmed diagnosis versus hypothesis

The original completed synthetic stress receipt SHA-256 is
`9f1825169ed228348f8352d8e74457f0ca26b313eed8109daa9d22cedd76f35e`.
Independent strict parsing gives 5/8 accepted and 8/8 native EOS. Failed event-count
cases 20, 21 and 60 each output ten aliases with eight unique values, followed by
the first two repeated. Inverse mapping identifies exactly INVENTED-ASSET-00 through
INVENTED-ASSET-07: the full set of historically purchased candidates in each case.
The fixture cycles `assets[(i * 3) % 8]`; it cannot purchase a ninth candidate.

This confirms the pattern, not a causal mechanism. V1 already explicitly required
10 distinct/unique aliases. Its repurchase sentence and `repeat_buys_allowed=true`
can plausibly leave ambiguity about whether eligibility permits output repetition.
The passing 19-event case selects eight purchased and two unpurchased assets; the
passing 300-event case selects four purchased and six unpurchased. Thus eight
purchased assets or the history cap alone does not deterministically explain failure.
The saved receipt lacks an execution commit/message preimage, so original source
attribution is the reported commit independently checked against local bytes;
model/config and token-profile digests are the evidence actually saved.

## One controlled prompt difference

V2 replaces ONLY the system sentence `Past purchases may be recommended again.`
with explicit eligibility, within-list uniqueness, unpurchased eligibility and
remaining-pool completion instructions. All other system wording stays identical.
The user message, including `repeat_buys_allowed=true`, is byte-identical per case.

V1 prepares the original fixtures, aliases and display permutations first. Only
then does `dataclasses.replace` set V2 schema metadata, system text and message hash.
Do not change V1 SCHEMA: it participates in alias/display hash namespaces. V2 has a
separate variant ID, plain-UTF8 system SHA-256 and full-message SHA-256. All V1 source
files and the strict parser are guarded by fixed source-byte pins from f682ccf.

## Comparison design and metrics

Exactly eight original cases: 0, 1, 5, 19, 20, 21, 60 and 300 events; cap remains20.
A fresh paired run makes exactly 16 calls: one V1 and one V2 call per case, balanced
V1/V2 versus V2/V1 ordering across cases, one model load, new KV cache and seed 0
per attempt. It does not substitute the historical V1 receipt for fresh paired V1.
No automatic retry. An operational failure stops further calls; saved partial raw
text is not accepted. The one worker has the unchanged 600-second hard deadline,
then terminate/kill escalation with exit confirmation and no replacement worker.

Use the unchanged pinned official Qwen3-4B-MLX-4bit revision
`52a5ab34fa604bc8af6d3ce0cac0cab10b7eb495`, config SHA
`76eae114d67a444c7296be7a6bc0409ecc15c340e113f1bac7572cb7d0928b6f`.
No download command exists. Local config/path/weight-size checks are not a full
cryptographic weight attestation. Rendering reuses V1's two-role Qwen3 template
with enable_thinking=False, parent/child token-ID matching, temperature 0 greedy,
input cap8192, output cap256, prefill2048, kv_bits/max_kv_size=None. Additional
system text changes actual input-token count, not the token budgets.

Private local comparison.json, REPORT.md, worker state and stdout/stderr include:
strict raw validity; unique alias count; duplicates (positions minus distinct
strings); native EOS/finish; unique purchased/unpurchased selections and slot counts;
unknown aliases; input/output tokens; generation latency; MLX allocator active,
cache and cumulative peak since worker start. Set-based diagnostics never repair
the raw list. Native acceptance requires strict parsing AND stop with EOS.
The peak is not an isolated per-case measurement or total macOS memory pressure.

Minimum engineering gate: **8/8 V2 strict accepted native-EOS outputs** on these
fixed cases, with no operational failure. Historical/fresh V1 results must also
be reported. This gate establishes neither unseen-case reliability nor quality.
V2 results remain NOT RUN until the command below is explicitly executed.

## Offline commands after code review

Run from the experimental branch's repository root. Set PY to the existing
week09_llm/.venv-mlx interpreter; do not install or upgrade packages.

```sh
PY="$HOME/Practical-DeepLearning/week09_llm/.venv-mlx/bin/python"
MODEL="$HOME/.cache/huggingface/hub/models--Qwen--Qwen3-4B-MLX-4bit/snapshots/52a5ab34fa604bc8af6d3ce0cac0cab10b7eb495"
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HF_DATASETS_OFFLINE=1
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0

"$PY" -B -m unittest \
  individual.chenfengru.final_llm_v1.test_prompt_contract \
  individual.chenfengru.final_llm_v1.test_preflight \
  individual.chenfengru.final_llm_v1.test_synthetic_stress \
  individual.chenfengru.final_llm_v2.test_paired_stress -v

"$PY" -B -m individual.chenfengru.final_llm_v2.paired_stress --phase contract
"$PY" -B -m individual.chenfengru.final_llm_v2.paired_stress --phase tokens \
  --model "$MODEL" --max-input-tokens 8192

# Only after tests, source review and tokenizer preflight pass:
"$PY" -B -m individual.chenfengru.final_llm_v2.paired_stress --phase mlx \
  --model "$MODEL" --max-input-tokens 8192 --max-output-tokens 256 \
  --timeout-seconds 600 \
  --output "$HOME/Private/FAR-Trans-Synthetic/prompt-v2-paired-$(date +%Y%m%d-%H%M%S)"
```

The output must not exist; no V1 evidence may be overwritten. Exit 0 means the
fixed V2 engineering gate passed; exit 2 retains failure results without fallback.
An optional `--baseline-receipt <original-synthetic-receipt>` adds the byte-pinned
historical V1 diagnosis to the paired report. `--phase diagnose` needs only that
receipt and a fresh --output; it imports no tokenizer/model. No real-cohort CLI
input is supported. Do not merge this experiment or treat it as permission for
historical/official inference.

## Review/verification performed

Source review checked that mapping is prepared before variant tagging, only the
system role differs, raw-output diagnostics cannot become repaired predictions,
EOS acceptance is independent of syntax, parent/child token profiles match and
operational failure cannot trigger fallback or retry. Fake-worker tests exercise
one model load, 16 independent caches, exact generation kwargs, error stop and
saved partial output. No independent external reviewer approval is claimed.
