# Frozen Final A0 evaluation — independent aggregate handoff

2 December 2026. **Saved-artifact acceptance PASS; independent scoring exactly matches the official evaluator for both LLM and frozen Control.**

The frozen feature-only LLM underperforms the same-candidate, same-three-feature deterministic Control: all-user nDCG@10 is **0.026427406589756088 versus 0.04009407540839295**, an absolute difference of **-0.013666668818636863**. This is a descriptive result for this frozen run, not a significance or generalization claim.

## Official protocol

Exactly 500 official users, 785 eligible assets, features strictly before 2021-09-01, target window [2021-09-01,2021-10-31). Repeated purchases remain eligible. The primary mean retains 429 empty-truth users as zero; the secondary mean covers 71 nonempty-truth users. Binary relevance and full eligible truth define IDCG; it is not restricted to the Top50 candidate pool. Official exclusion accounting includes 38,019 reconstructed initial-position rows.

## Results and attribution

| Method | All 500 nDCG@10 | Nonempty 71 nDCG@10 | Evidence |
| --- | ---: | ---: | --- |
| final_qwen3_feature_only | 0.026427406589756088 | 0.18610849711095837 | New independent scoring + official cross-check |
| frozen_control | 0.04009407540839295 | 0.28235264372107716 | New independent scoring + official cross-check |
| popularity | 0.020069146890932102 | 0.14133202035867679 | Prior CPU reproduction, reused |
| cbf | 0.03514069545467427 | 0.24746968630052305 | Prior CPU reproduction, reused |
| latest_buy | 0.06422460274011026 | 0.45228593478950885 | Prior CPU reproduction, reused |
| latest_buy_or_sell | 0.06188902166385887 | 0.4358381807314005 | Prior CPU reproduction, reused |
| supplied_ranker | 0.035038484130343765 | 0.24674988824185753 | Instructor aggregate only |
| candidate_order_first10 | 0.03514069545467427 | 0.24746968630052305 | Instructor aggregate only |

Full-precision absolute LLM-minus-comparator differences for both populations are in [metrics.json](metrics.json). These are nDCG units, not relative percentages. The Supplied Ranker uses a different model/information/fallback route; its aggregate comparison does not isolate a component effect. Its candidate_order_first10 reference is the same-candidate order control. Latest Buy is a classical baseline, not the supplied LLM Ranker.

The four CPU baseline results are reused from their completed official reproduction, without rerunning them. The supplied LLM reference values are instructor-provided, not reproduced here. No paired statistics, significance tests or confidence intervals were added; no official-score-driven tuning or method selection was performed.

## Prediction and native-evidence acceptance

- 500 terminal users, 5,000 prediction rows; **499 accepted**, **one Control fallback**, zero operational failures and zero unserved users.
- 1,527 archived files checked: 1,526 delivery inventory entries plus the archived inventory copy. All 500 native outcome/worker-state/receipt triplets match saved records; 500 prompt byte seals checked.
- The fallback reached EOS and returned ten allowed aliases with only nine distinct values. Strict validation correctly used the frozen original-ISIN Control Top10. No extraction, repair or retry.
- Policy: final_qwen3_feature_only; EOS required; returned invalid/incomplete text uses Control; operational failures unserved; single attempt/no retry. Original-asset Control is never inverse-mapped.
- One independent scoring pass and one unchanged official-evaluator cross-check per newly scored method. Aggregate results agree exactly, including population/exclusion fields.

## Version and checksum handoff

Exact source and artifact pins are in [provenance.json](provenance.json). Key seals:

| Artifact | SHA-256 |
| --- | --- |
| Frozen predictions.csv | ede798712ca54bb17e845c758f356561b4028f32dedc5347edef353a2b16dcfb |
| Frozen attempts.json | 8cba80657c7cfaa00019582036195e9a55adc6dbfc76dffc6905f11b6849be00 |
| Input inventory | d55e7efd0901b93b3853eacbd46dfc8b7e70ebdc54fd02f4fdd131cc094a755d |
| Actual mapping file | 6f28c1feb3c00df4e8d9a70fdae6aef7350007a3f194d6bfea972e8cfb0499e6 |
| Policy file | 25636db10df1c872a3e498227615cb1458046837cda00e4eaf959e62459c5d48 |
| Run config | 46deed8b0a0f720fe67e71c9c513a4125b781e6b4ce46b56c1228ca36d460dbb |
| Private acceptance receipt | a65f9f7f5405eb4049323de7726695cd4a26831b15ba36a101dd0a58e6f3248e |
| Private scoring receipt | 592e63d2c0b4504545268cfac643546bba2a13fa4689ab384c8bf4e07c8712e4 |
| Private audit inventory, 1,551 checked files | c7b5d2ec8dfe588b4c539e5c315af35a40f94cccfcaa6fdca37c67fef7078bc6 |
| Executed independent scoring source | 1ebca3cd692b9c38c6f0cb3f0e98e8906a5c296afd09991839c53072949e64f2 |

Inference application revision: ba948798cc9293bb6b1746144ff686e25564792d; independent acceptance dependency: 5a692448b35a4b43d95fa332fa5e75858321b202. The independent scoring script was uncommitted at execution, so its exact byte SHA-256 identifies the executed version; the later publication commit must not be presented as the execution revision.

## Evidence limits and privacy

This verifies delivered artifacts, source pins, parsing/mapping/Control policy and native-record consistency. Historical invocation transcripts and historical package/environment captures were not delivered; model weights/cache contents were excluded. It does not independently attest historical execution or rehash the owner's model weights.

Truth, real user/asset identifiers, per-user metrics, raw responses, full native/private receipts and the full private audit inventory remain local. Only aggregates, checksums and data-free scoring source are included. The single fallback is described without a user routing index. Final submission method selection remains a separate team decision.

AI assistance was used for the earlier evaluation and for this aggregate publication. This publication reuses evaluation results and rechecks existing inventory bytes; it performs no model calls, rescoring or baseline reruns.
