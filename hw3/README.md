# Homework 3 — ID-Swap referential robustness (proposed implementation structure)

**Status:** synthetic scaffolding only; no real model calls, scores, or final benchmark artifacts.

See the [team HW3 workplan](../docs/hw3-id-swap-workplan.md) and the [research proposal in PR #13](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/13). Only A0 versus A1 is the controlled ID-binding comparison. The historical Session 2 original-ID run is background; it is not interchangeable with an anonymous-ID run.

## Scope and ownership

- **Chen:** \`id_swap/aliases.py\` (implemented minimal pure helper), future prompt adapter, new Qwen runner, private journal/handoff; frozen HW2 files are read-only.
- **Xia Yuqi:** independent synthetic mapping/parity checks and new saved-prediction evaluation, paired statistics, scoring/coverage audit. The \`evaluation/\` path is **reserved for her review and implementation**, not a claim of completed work.
- **Both:** freeze protocol and split, inspect failure cases, individually verify and report evidence.

## Interfaces that exist

\`\`\`python
from hw3.id_swap.aliases import (
    build_alias_assignment,
    alias_feature_rows,
    decode_strict_completion,
    mapping_sha256,
)

# candidate_ids: existing frozen 50-item ordered asset-ID list
# feature_rows: matching list of 50 four-field dictionaries
a0 = build_alias_assignment(candidate_ids)  # C01..C50 in row order
a1 = build_alias_assignment(candidate_ids, permutation_seed=3101)

assert set(a0.aliases_by_position) == set(a1.aliases_by_position)
assert a0.candidate_ids == a1.candidate_ids

a0_rows = alias_feature_rows(a0, feature_rows)
a1_rows = alias_feature_rows(a1, feature_rows)

# Existing shared feature-prompt builder can consume aliases/aliased rows:
# from hw2.ranking.features import build_feature_prompt
# a0_prompt = build_feature_prompt(list(a0.aliases_by_position), a0_rows)

# model emits: '["C01","C02",...,"C10"]'
# mapped_asset_ids = decode_strict_completion(raw_text, a0)
# map hash is for a PRIVATE sidecar, not a public mapping dump:
# fingerprint = mapping_sha256(a0)
\`\`\`

\`decode_strict_completion\` uses the **existing HW2 strict parser** for validity, and returns the ten original asset IDs *only if the raw completion is valid*. A deterministic Control fallback is **already in asset-ID space** and must never be passed to this function. Never mark Control fallback as a valid LLM generation.

\`alias_feature_rows\` makes a copy of every row, changes only \`candidate_id\`, and refuses mismatches or unexpected fields. It does not modify numeric features, candidates or ordering. Full manifest+prompt parity, source pinning and model-run safety gates are **not** implemented in this scaffold and must pass separate checks before real inference.

## Run synthetic tests only

From the repository root (Python 3.10+):

\`\`\`sh
python -B -m unittest discover -s hw3/tests -p 'test_*.py' -v
\`\`\`

The tests use fabricated asset codes and a synthetic 50-row feature table. They do not read FAR-Trans data, future labels, model weights, the HW2 output directories or private logs.

## Reserved follow-up modules (not yet created)

\`\`\`text
hw3/id_swap/prompt_adapter.py   Chen: preserve existing four-column rendering and non-ID field parity
hw3/id_swap/run_inference.py    Chen: independent, explicitly gated Qwen runner
hw3/id_swap/journal.py          Chen: new private, sealed A0/A1 attempt and fallback accounting
hw3/evaluation/                Yuqi: independently scored, inverse-mapped predictions and checks
\`\`\`

Suggested handoff: one verified mapping per user/arm; frozen candidate list and features; raw-output validity reason; mapped valid Top-10 or separately tagged Control Top-10; source/config/model/protocol hashes; measured token/time scopes. **Only save private records to Git-ignored outputs**.

Do not push private user/asset IDs, feature tables, raw prompts/completions, per-user labels, per-user scores, model snapshots or result spools. Do not rewrite the frozen \`hw2/\` implementation or \`individual/xiayuqi/hw2/\`.
