# Official A0 launch checklist — explicit owner authorization, local Mac only

## Status, scope and truthfulness

On **1 December 2026**, the project owner explicitly authorized the Qwen3-4B
A0 first real user and the 500-user run in the ChatGPT project conversation:
"单用户和500用户不用问了，可以直接跑". This source-code activation records
the owner's instruction, **not a claim of Yuqi's code approval**. Yuqi separately
confirmed the exact serving/recovery policy in [PR #37 comment
7316864768](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/37#issuecomment-7316864768).

The two approvals are distinct. No Mac execution, recommendation metrics,
final predictions, or independent post-execution validation are yet claimed.
All private data and model bytes remain on the Mac.

Use **one** new, private `a0-official-*` directory. The `--max-users 500` mode
runs index 0 first and automatically proceeds to 1–499 only after the first
native result passes the independent PR #37 check and serves ten eligible
original ISINs. **Operational errors/unconfirmed termination stop dispatch
immediately**. No automatic retry/recovery/resume, no fabricated missing users.
Completed invalid/no-EOS outputs may serve the original-space Control Top10
per jointly confirmed policy. This process loads a model in a separate spawned
worker for *each* user; it is not an optimized persistent-model implementation.

The competing teacher **Supplied Ranker** is a separate LLM baseline, not the
Latest Buy (0.0642246027) CPU baseline. The latter number is not a Qwen-vs-
teacher comparison. The official test outcomes cannot be used for adapting
the model/prompt before submission.

## Pinned inputs (no private bytes uploaded)

- Input inventory: `d55e7efd0901b93b3853eacbd46dfc8b7e70ebdc54fd02f4fdd131cc094a755d`
- Private A0 mappings file-byte SHA-256:
  `6f28c1feb3c00df4e8d9a70fdae6aef7350007a3f194d6bfea972e8cfb0499e6`
- Public jointly confirmed policy file-byte SHA-256:
  `25636db10df1c872a3e498227615cb1458046837cda00e4eaf959e62459c5d48`
- Private Qwen3-4B model and tokenizer inventory file-byte SHA-256:
  `2e921b0be46c31ba600a76bab4b2a2a030289019d2a8943de6ce4de0b2dcc678`
- Owner A0 authorization code reference:
  `owner-chat-explicit-a0-one-and-500-2026-12-01`

## Local checks, then single-pass 500

The following commands **start real MLX inference** on the user's Mac only
after the preceding tests have passed. Keep stdout logs aggregate-only;
save raw/private receipts under the chosen private directory.

```sh
cd /tmp/far-trans-final-real-adapter
PY=/Users/chenfengru/Practical-DeepLearning/week09_llm/.venv-mlx/bin/python
PYTHONDONTWRITEBYTECODE=1 "$PY" -m unittest discover \
  -s final/inference/tests -v

umask 077
BASE="$HOME/Private/FAR-Trans-Final/receipt-kKTQPU"
SNAPSHOT="$HOME/.cache/huggingface/hub/models--Qwen--Qwen3-4B/snapshots/1cfa9a7208912126459214e8b04321603b3df60c"
RUN="$BASE/a0-official-first-20261201"

PYTHONDONTWRITEBYTECODE=1 "$PY" -B -m final.inference.official_a0_batch \
  --bundle-dir "$BASE/bundle" \
  --mappings "$BASE/official-model-mappings-v1.json" \
  --policy "final/inference/policies/official_a0_policy_v1.json" \
  --snapshot "$SNAPSHOT" \
  --model-inventory "$BASE/qwen3-4b-snapshot-inventory-v1.json" \
  --output-dir "$RUN" \
  --max-users 500 \
  --timeout-seconds 180 \
  --approval-reference owner-chat-explicit-a0-one-and-500-2026-12-01
```

No Mac run is started remotely by this document; the owner executes the CLI.
If the run stops for any reason, **do not invoke again with a new directory
as a retry** without a separately reviewed recovery decision. Incomplete
outputs are not a valid complete official submission.

## Private outputs on complete success

- `ledger.json`: phase, terminal count and elapsed wall-clock time; no user IDs
- `run-config.json`: pinned model inventory, policy and source-byte SHA-256 map
- `user-000/...` through `user-499/...`: raw worker snapshot, exact native
  outcome (with byte SHA-256 in receipt), normalized attempt, timing and status
- `attempts.json`: PR #37 `fkn-final-saved-attempts-v1`, exactly 500 records
- `predictions.csv`: official single-method header and exactly 5000 rows

Only if the 500-user independent saved acceptance returns complete does the
script create `attempts.json` and `predictions.csv`. It does not score or
open ground truth. Incomplete runs keep all previous attempts but have no final
submission CSV. The new directory is not a resumable run.

The verifier can independently rerun Yuqi's PR #37 saved acceptance with
byte pins for policy, mappings, run-config, attempts and predictions; its
positive result validates **structure and serving-policy consistency**, not
the recommendation accuracy or evidence of actual hardware execution.

Do not add private outputs to GitHub or share user-level/native receipts.
Share only the printed counts, statuses and SHA-256 summaries.
