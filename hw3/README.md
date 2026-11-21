# Homework 3 — ID-Swap referential robustness

**Status:** synthetic-only implementation; no real model calls, result scores or official benchmark outputs.

See [team HW3 workplan](../docs/hw3-id-swap-workplan.md) and [merged provisional topic, PR #13](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/13). The controlled contrast is A0 vs A1. The original-ID Qwen result from HW2 is historical context, not a clean ID-binding ablation.

## Ownership

- **Chen:** implemented `id_swap/aliases.py`, `id_swap/prompt_adapter.py` and synthetic tests; owns future HW3 manifest integration, Qwen runner and sealed output handoff.
- **Yuqi:** independent mapping and candidate-order parity checks, evaluation, uncertainty and failure-accounting verification; her `hw3/evaluation/` area is reserved, not implemented or attributed here.
- **Both:** agree on the cutoff, cohort, feature manifest, model configuration and inference budget **before** real A0/A1 evaluation.

## Available pure functions

```python
from hw3.id_swap.prompt_adapter import build_prompt_pair
from hw3.id_swap.aliases import decode_strict_completion, mapping_sha256

# candidates: frozen 50 ordered original asset IDs
# feature_rows: same 50 four-field historical rows
arm0, arm1 = build_prompt_pair(candidates, feature_rows, permutation_seed=3101)
assert set(arm0.assignment.aliases_by_position) == set(arm1.assignment.aliases_by_position)
assert arm0.assignment.candidate_ids == arm1.assignment.candidate_ids

# arm0.prompt and arm1.prompt retain the shared HW2 feature-only instructions
# and the same final output-format clarification, changing only label bindings.
# They are not tokenized or chat-template rendered here.

# Given a raw *valid* alias JSON list from the model:
# asset_top10 = decode_strict_completion(raw_text, arm0.assignment)
# hash_for_private_sidecar = mapping_sha256(arm0.assignment)
```

The module uses the original shared `hw2.ranking.features.build_feature_prompt` and frozen `hw2.inference.format_recovery.clarify`, not an independently rewritten ranking prompt. It validates that A0 and A1 preserve all 50 candidate positions and the three numerical feature columns exactly.

**Important:** If a raw output is invalid, record the failure and use the existing deterministic Control **asset-ID** Top-10. Never feed that fallback through alias inverse mapping, and never count fallback as a raw-valid model output.

## Run synthetic tests

```sh
python -B -m unittest discover -s hw3/tests -p 'test_*.py' -v
```

`test_aliases.py` and `test_prompt_adapter.py` use fabricated identifiers. The latter also checks the deterministic Control negative case: changing labels must not change decoded Control ranking. No future labels, customer records, saved HW2 predictions, or model weights are used.

**Verification scope:** The eight new prompt-adapter tests passed in an isolated Python 3.13.5 workspace using reconstructed compatible HW2 helper interfaces. The pushed adapter and test file hashes exactly match the tested files. This is **not** a full-repository/Mac integration test or a cross-runtime ordered-candidate audit; those remain outstanding.

## Next review-gated modules (not yet created)

```text
hw3/id_swap/run_inference.py   Chen: new explicitly gated Qwen runner
hw3/id_swap/journal.py         Chen: per-arm sealed private attempts and fallback
hw3/manifest/                  Chen: generic historical-feature manifest for a frozen March/April protocol
hw3/evaluation/                Yuqi: independent saved-run evaluation
```

Do not modify frozen HW2 source/predictions; keep private user/asset IDs, historical feature rows, rendered prompts, token output, per-user scores and mappings in Git-ignored `outputs/` only.
