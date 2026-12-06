# Final independent synthetic validation (frozen, NOT EXECUTED)

Exactly 32 new cases: full-history distinct purchased assets {4,8,10,20} × total
history events {20,60,100,300} × two separately seeded invented users per cell.
Fixture generation seed: **2026120701**, domain-separated SHA256-derived per-case
PRNG streams. No model outputs participate in generation or selection. The frozen
fixture-manifest.json pins each original record, sequence, features, prompt,
alias/display assignment and the generator source. Do not regenerate or select
cases after observing outputs. Verify this manifest before each preparation/run.

## Diversity and remaining confounding

Purchase assets are randomly selected from 50 newly invented assets per case.
Chronological timestamps are unique sampled seconds from January–April 2021,
strictly before frozen May cutoff. Counts, last Buy days, ages and independently
sampled distinct-buyer popularity are validated by the unchanged V1 input contract.
Canonical order is recency then deterministic popularity fill. Alias/display
seeds and namespace are unchanged; new user/asset identities produce new permutations.
The original eight fixtures and their modulo-eight event construction are not used.

For total20, the last20 is the complete history: visible distinct MUST equal full
history distinct for both replicates. For total>=60, replicate0 shows all full
history distinct assets in its last20; replicate1 shows half. Older events retain
coverage of all specified full-history distinct assets. These counts are recorded
and asserted. This is not a complete factorial of full versus visible diversity:
replicate and visible coverage are linked, and total20 cannot vary independently.
For distinct20/total20 all events necessarily purchase different assets once;
frequency cannot vary in that cell. Two seeded instances are engineering stress
cases, not independent statistical replication or evidence of causal effects.

## Unchanged inference and constraints

Both arms use byte-identical frozen V1 system/user messages per case. No Prompt V3.
Reuse the exact compact-distinct-c01-c50-v1 Processor, original model revision,
tokenizer SHA, EOS151645, strict parser, temperature0, seed0, input8192/output256,
no KV quantization, prefill2048 and independent per-attempt state/cache. The worker
function is byte-identical to the pilot worker; only its suite provider differs.
All prior source, receipts and reports are read-only and preserved.

One model load, 64 maximum calls (32 free/32 constrained), balanced within-pair
execution order, one attempt per arm/case. No retry, repair, fallback or replacement
for failed Free-form outputs. Invalid completed Free-form outputs remain saved
observations. Operational errors abort the suite; the inherited supervisor has a
600-second whole-worker deadline and confirmed terminate/kill handling.

## Proposed frozen gate and runtime thresholds

- Constrained strict accepted and native constraint-enforced EOS: 32/32.
- Zero duplicates, unknown aliases and operational failures.
- Mean constrained generation <=8 seconds; nearest-rank p95 <=12 seconds.
- Entire worker completes within600 seconds. New supervised wall time is recorded.

Runtime thresholds are proposed engineering limits, approximately twice the pilot
mean; not an assurance of any real-cohort size. Report structural validity and
runtime separately. Real prompts/history distributions may change cost. If the
gate fails, preserve the failure and stop; no prompt/policy tuning or seed shopping
is authorized. If it passes, stop synthetic method development and prepare the
separately authorized real-cohort pilot; do not launch that pilot automatically.
No claim about recommendation quality follows from synthetic acceptance.

## Outputs, tests and command for approval

Private comparison.json and REPORT.md preserve fixture/source hashes, paired raw
rankings, identity/feature metadata, EOS, validity/duplicate metrics, first divergence,
latencies, processor overhead and MLX allocator telemetry. Cumulative allocator
peaks and synchronization-inclusive processor time retain the pilot's caveats.
No model call has been executed on this new suite. Actual input tokens are checked
with the existing offline tokenizer; prompts remain within8192.

```sh
PY="$HOME/Practical-DeepLearning/week09_llm/.venv-mlx/bin/python"
MODEL="$HOME/.cache/huggingface/hub/models--Qwen--Qwen3-4B-MLX-4bit/snapshots/52a5ab34fa604bc8af6d3ce0cac0cab10b7eb495"
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HF_DATASETS_OFFLINE=1
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0

"$PY" -B -m unittest individual.chenfengru.final_llm_independent_v1.test_suite -v
"$PY" -B -m individual.chenfengru.final_llm_independent_v1.runner \
 --phase tokens --model "$MODEL"

# PENDING EXPLICIT APPROVAL: 64 bounded synthetic calls, no real data.
"$PY" -B -m individual.chenfengru.final_llm_independent_v1.runner \
 --phase mlx --model "$MODEL" \
 --output "$HOME/Private/FAR-Trans-Synthetic/independent32-paired-$(date +%Y%m%d-%H%M%S)"
```

The output must not exist. Tests include seeded reproducibility, all32 factorial
cells/replicates, exact full/visible counts, feature/date validity, distinct aliases
and display permutations, 64 paired identity checks, preserved worker/policy source,
independent saved-evidence validation and real offline tokenizer parity. No model
weights are imported by tests. Existing fake-worker/state-machine regressions are
also rerun. No push or merge accompanies preparation.

Feature rows still disclose full-history Buy counts and latest days for all50
candidates. Reduced last20 diversity changes only sequence visibility, not which
assets are known to have historical purchases. Counts/frequency also necessarily
vary with total-events/distinct-assets ratio; neither is an independently isolated
causal factor in this finite stress suite.

Verification before model approval: **83/83 tests PASS**, including 75 unchanged
regressions and 8 independent-suite tests. The 64-attempt fake worker completed
with independent per-attempt state; fake constrained acceptance is not a real
validation result. Offline tokenizer checks verified all64 inputs and equal paired
token hashes. Fixture manifest SHA-256:
`6d3d808c0de51082ed85a3e0d1e1eb5b428b450ef2517cbff77990ef1cc32914`.
