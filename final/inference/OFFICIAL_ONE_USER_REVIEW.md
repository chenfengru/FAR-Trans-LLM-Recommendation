# Official Final one-user runner — review-stage, launch disabled

The reviewer-facing code is in:
- `final/inference/official_one_user_runner.py`
- `final/inference/tests/test_official_one_user_runner.py`

**Status (Dec 1, 2026): NO-GO for real inference.** This module's CLI is **read-only preflight**; there is deliberately no `--execute` option. Its `launch_one_real()` refuses before loading data, and still refuses even if the sentinel authorization constants are filled. This is **not** a production runner or implicit approval for one user or 500 users.

Input and mapping are pinned to independently validated original-asset Final files. The read-only CLI calls Yuqi's original official validator, then PR #37 `check_inputs` and `check_mappings`, then prepares one alias-only three-feature prompt in memory. It prints only hashes, aggregate counts, and an explicit `real_execution_authorized=false`.

## Read-only verification

Run from a separate local developer checkout with Yuqi PR #37's saved acceptance helper present:

```sh
PY=/Users/chenfengru/Practical-DeepLearning/week09_llm/.venv-mlx/bin/python
PYTHONDONTWRITEBYTECODE=1 "$PY" -m unittest \
  final.inference.tests.test_official_one_user_runner -v
PYTHONDONTWRITEBYTECODE=1 "$PY" -m unittest discover \
  -s final/inference/tests -v

BUNDLE="$HOME/Private/FAR-Trans-Final/receipt-kKTQPU/bundle"
MAPPINGS="$HOME/Private/FAR-Trans-Final/receipt-kKTQPU/official-model-mappings-v1.json"
PYTHONDONTWRITEBYTECODE=1 "$PY" -B -m final.inference.official_one_user_runner \
  --bundle-dir "$BUNDLE" --mappings "$MAPPINGS" --user-index 0
```

No weights or tokenizer are loaded; there is no network, no score, no prediction file, and no model call in the preflight. The tests use invented in-memory assets and a supplied fake native completion result. `record_one_native_outcome` writes only mock-only results under a private caller-provided directory after PR #37's independent `check_record`.

## Separate approvals needed before real model code may be enabled

1. Both owners agree on the exact `final_qwen3_feature_only` method and the reviewed model-facing mapping, already structurally audited for 500 real users.
2. Both owners explicitly agree on `require_eos`, invalid completed output serving, incomplete output serving, operational-failure serving, and retry/recovery policy. A `jointly_confirmed` string in a JSON file is **not** sufficient; verify the actual agreement reference.
3. Pin the approved model/tokenizer file inventory, not merely a Hugging Face snapshot directory name. Verify the exact repository commit, config, prompt source hashes, generation settings and a per-attempt model/tokenizer identity.
4. Agree on the precise dates/times, time zone, single-user real diagnostic permission, complete-500 delivery, and private sharing channel.
5. Independently review an **additional patch** that actually wires the live `Executor.run`, private evidence journals, and a separately frozen PR #37-compatible run-config/attempts serialization. This revision cannot run the model, by design.

Synthetic test counts/real input mapping validation are *engineering evidence only*, not evidence of ranking quality or a Final submission.

Private `receipt.json` and native worker snapshots may include raw model outputs and original IDs. Do not commit, publish, or paste them in chat. Post only count/hash/status summaries.
