# Frozen LightGBM historical September500 - 2026-12-10

One CPU-only historical check requested by Chen and explicitly executed by Yuqi. Saved March+May model unchanged, ten features, strict pre-Sep1 Recent-Buy50 inputs including August; no new model fit, LLM or weight search. Original500 users/order,785 universe,60-day window and all official package/source hashes authenticated.5000 predictions frozen before single official evaluator call.71 nonempty/429 empty users retained.

| Method | all500 nDCG10 | nonempty71 |
|---|---:|---:|
|Frozen LightGBM|0.065908382751154279|0.46414354050108647|
|Teacher Encoder|0.048510671017053884|0.34162444378206963|
|Latest Buy|0.064224602740110256|0.45228593478950885|
|Latest Buy or Sell|0.061889021663858873|0.43583818073140052|
|CBF|0.03514069545467427|0.24746968630052305|
|Popularity|0.020069146890932102|0.14133202035867679|
|Teacher Ranker|0.035038484130343765|0.24674988824185753|

Observed CPU difference vs LatestBuy +0.0016837800110440226; vs Encoder +0.017397711734100395. Teacher aggregates are authenticated supplied reference files, not independently reproduced model inference; four classical references were previously independently reproduced. Full-precision Encoder0.048510671017053884 now verified from original byte-pinned reference_metrics/encoder.json, not just rounded0.048511. Same original package cohort/protocol and repeated classical values; generated teacher predictions and model-environment receipts unavailable, so no paired CI or stronger generation attestation.

Historical exposed old cohort, NOT new official FKN submission/fresh holdout. CPU-only is a baseline/component; this does not establish an eligible LLM final method or LLM superiority. No September LLM/H3 result produced. Stop after this result; do not select/tune against its labels or refit.

Input preparation+prediction 6.850223s; evaluator 3.776860s; overall 10.635831s. Dependency installation excluded. One evaluator call; zero fits/LLM calls.

- model_sha256: 2d211d778b6da1d8209825a1e00d76156b79f9250e8f5a13027fbaeff9875d7e
- protocol_sha256: 350165674ae34fbc8cad25051ee86eeae5930690bd96b4f6c65b6ef0af8e629d
- predictions_sha256: 8e02ae2d9b806191a097d73933a6f0dcd402ab1e8863fbdea3099e462ba4a65e
- evaluator_sha256: f1d0db35c230da6630ed66a3005d1c8efd47f5bc0c5c2a2b41cbace205f76e1e
- Executed runner SHA256: b567d0e76f6c9b2155a328eb1b57fa1ce09b3639dcfbd6353eb6dcdce752a1d8

Exact private command,pre-run freeze,prediction seal,evaluator stdout/stderr and source retained in outputs/september500-frozen-cpu-20261210. Original data/package/model and previous experiments unchanged. No user-level predictions/truth in Git. Original official evaluator source unmodified.

July authority clarification: the prior fixed scoring followed Yuqi standing execution instructions, not a separate Chen scoring permit; do not imply retrospective Chen authorization. Exact July source/protocol/aggregate receipts delivered separately without rerunning. AI-assisted implementation/execution checking disclosed.
