# Final A0 — Qwen3-4B single-user execution review

**1 Dec 2026. Status: code review / NO REAL MODEL EXECUTION AUTHORIZED.**

Scientific/engineering objective: run the **frozen** `final_qwen3_feature_only` A0 feature-only model (one identifier assignment C01–C50) for the exact verified 500 official users and submit exactly one method's Top10 original-ISIN predictions. Only after a frozen official result may we compare its nDCG@10 against the supplied teacher Ranker and the four independently reproduced classical references. The previously reported 0.06422460274 is Latest Buy, **not a teacher LLM Ranker score**. Score-based Official configuration tuning is prohibited.

## Contracts and checks already observed on recipient Mac

- 98/98 offline inference tests PASS in 6.753 seconds, and the exact 500-user original input / alias preflight PASS.
- Official original-input SHA256SUMS inventory pin: `d55e7efd0901b93b3853eacbd46dfc8b7e70ebdc54fd02f4fdd131cc094a755d`.
- Private model mapping file byte pin: `6f28c1feb3c00df4e8d9a70fdae6aef7350007a3f194d6bfea972e8cfb0499e6`.
- Qwen3-4B nine-file/8,060,896,617-byte, weight+tokenizer local inventory file SHA-256: `2e921b0be46c31ba600a76bab4b2a2a030289019d2a8943de6ce4de0b2dcc678`.
- Independent Yuqi PR #37 mapping validator: real 500/500 mappings PASS and its 11/11 invented-only tests PASS.
- **New:** `policies/official_a0_policy_v1.json` stores exact jointly confirmed policy in canonical JSON+LF; file-byte SHA256 `25636db10df1c872a3e498227615cb1458046837cda00e4eaf959e62459c5d48`.

Yuqi's explicit policy confirmation: [PR #37 comment 7316864768](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/37#issuecomment-7316864768). A *separate execution authorization* has **not** been given.

## Live implementation for joint code review

`official_a0_live.py` implements a real **single user, single attempt** path through the existing `Executor.run` spawn/MLX worker, guarded by `official_one_user_runner.launch_one_real`. Both entrypoints reject before reading official inputs while `REVIEWED_RUN_AUTHORIZATION_REF`, `REVIEWED_POLICY_FILE_SHA256` and `REVIEWED_SNAPSHOT_FILE_MANIFEST_SHA256` are unset. **All three are intentionally None. No run/execute CLI is exposed.**

Once separately reviewed and explicitly authorized via a further commit, execution will:
1. Check the exact separately reviewed approval reference, both pinned policy and model inventory files, all nine actual model/tokenizer bytes, strict original inputs and independent C01–C50 mapping.
2. Enforce user-index 0 only in this first-user revision, timeout > 0, a fresh private `official-one-*` output directory under the owner-only local storage, and `umask 077`.
3. Save a private attempt reservation/receipt before the actual `Executor.run` call. Capture worker snapshot (which may contain private prompt/model responses), native finish/EOS/termination, model provenance, rendered-token hash and exact source byte pins. **No automatic retry.**
4. Normalize the native outcome and call Yuqi's independent PR #37 `check_record`. Serve strict completed JSON aliases decoded once, or original-space Control for invalid/incomplete *returned* responses. Operational errors stay unserved and stop dispatch.
5. Save a 10-row, **one-user-only**, single-method CSV only on served results. No scores, dataset labels, global 500-user output or scientific comparisons are generated in this stage.

This first-user receipt is not a complete PR #37 500-user `fkn-final-saved-attempts-v1` envelope and is not a final submission. The per-user evidence must remain private. A separate 500-user batch/recovery patch must be reviewed before full dispatch, and a valid complete 500-user file needs 500 terminal user records and 5,000 data rows.

## Safe commands before execution permission

From Chen's local developer checkout (with independent PR #37 code available):

```sh
PY=/Users/chenfengru/Practical-DeepLearning/week09_llm/.venv-mlx/bin/python
PYTHONDONTWRITEBYTECODE=1 "$PY" -m unittest discover \
  -s final/inference/tests -v

PYTHONDONTWRITEBYTECODE=1 "$PY" -B - <<'PY'
from pathlib import Path
from final.inference.official_a0_live import checked_policy_file, verify_snapshot_bytes
home=Path.home()
policy=Path("final/inference/policies/official_a0_policy_v1.json")
snapshot=home/".cache/huggingface/hub/models--Qwen--Qwen3-4B/snapshots/1cfa9a7208912126459214e8b04321603b3df60c"
inventory=home/"Private/FAR-Trans-Final/receipt-kKTQPU/qwen3-4b-snapshot-inventory-v1.json"
checked_policy_file(policy)
result=verify_snapshot_bytes(snapshot, inventory)
print({"policy_verified":True,"model_file_count":result["file_count"],"model_bytes":result["total_bytes"],"model_calls":0})
PY
```

This verification **reads** model files to hash them, but does not initialize MLX/generate tokens. Keep full inventory, receipts, prompts, original-ISIN mappings, native output and evaluation labels out of GitHub and chats.

## Remaining GO gates

- Independent source review of this new *live wiring*, actual model/tokenizer evidence, policy and native-to-PR37 receipt projection. Yuqi's latest policy confirmation requested this exact patch.
- Explicit reviewed **single user-index 0** real execution authorization, with exact code revision/source hash and approved permission reference. Policy approval alone does not qualify.
- Execute one approved real user only; privately independently inspect receipt and parsed Top10. If operational failure or partial exit, preserve records and stop.
- Separately authorize 500-user batch and define how to account for unserved users without inventing predictions/retrying. There is no implicit resume/repair authorization.
- Lock a final method based on authorized development evidence and run the official evaluator once for final score. Do not optimize on the official 500-user results. Obtain actual supplied teacher Ranker metric under its original protocol for a defensible benchmark comparison.

The course final team submission is due **14 Dec 2026 24:00 MSK**; defence on **15 Dec**. Protect time for the short paper, one AI review and the C1/C2 evidence audit.
