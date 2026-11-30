# Official Final package: compatibility and gap checklist

**28 November 2026 — shareable review summary.** Four fixed official CPU baselines are reproduced and validated. The inference interface and final method remain proposals. This publication adds documentation only; no experiment or scoring was repeated to prepare it.

Companions: [baseline reproduction](final-cpu-baseline-reproduction-2026-11-28.md) and [inference handoff proposal](final-inference-handoff-draft-2026-11-28.md). Only aggregates, file checksums and interface descriptions are included. Dataset files, official user/asset lists, predictions, labels, responses and private run artifacts are not attached.

## Authoritative requirements

Sources: the supplied `FAR_Trans_FKN_Final` package's `protocol.json`, `FKN_Final_Defence_Instructions.md`, `fkn_final_evaluate.py` and `far_trans_starter/starter.py`. The local package itself is not added to this PR.

| Check | Fixed rule / verified status |
| --- | --- |
| Users | Exactly the 500 string IDs in supplied `users.txt`, warm cohort; teaching HW2 users excluded by the authoritative list. Exact membership/order and nonempty historical context checked in the completed baseline stage; teaching exclusion was not separately reconstructed. |
| Input cutoff | Strictly before **2021-09-01**, including features and training labels. |
| Evaluation window | **[2021-09-01, 2021-10-31)**, 60 days. |
| Eligibility | **785** assets with latest pre-cutoff metadata and at least one positive pre-cutoff closing price; count verified by generated protocol and official evaluator. |
| Transaction policy | Remove exact full-row duplicates and negative-ID reconstructed initial positions; targets are distinct eligible Buy assets in the window. Repeat purchases remain valid. |
| Primary metric | Binary nDCG@10, macro mean over all **500**, empty truth zero. IDCG uses all eligible relevant assets, including those outside a candidate pool. |
| Secondary metric | Mean over **71** nonempty-truth users, separately labelled; **429** empty users remain in primary mean. Counts verified for every baseline. |
| Candidates | Team may choose candidates from the eligible universe. Reranking-only comparisons preserve membership **and initial order**. Fifty is an existing/example budget, not a universal submission rule. |
| Submission | One method, header `method,user_id,rank,ISIN`, **5,000** data rows, ranks 1–10 and ten distinct eligible ISIN strings/user. Keep leading zeros. |
| Required comparisons | Four classical baselines; relevant supplied LLM comparator for the research track and matched component control. Adopting the supplied LLM as final method is optional. |
| Final deliverables | Team paper PDF, reproducible code/exact revision/config/command and final predictions. Deadline **1 December 2026, 18:00 MSK (UTC+3)**. Generation timing/cache handling must be documented separately from training/evaluation. |
| Method selection | Development evidence only; do not use official outcomes to tune/select new methods. |

## Byte-version and source-version review

The original Windows CSV copies had CRLF line endings and failed official raw-byte hashes. A **separate ignored LF copy** was prepared only after the exact CRLF-to-LF transformation reproduced every official digest, then checked from disk. Original datasets and the official package were preserved. No evaluator rule or protocol digest was relaxed.

| Verified file | Official/raw copy SHA-256 |
| --- | --- |
| `transactions.csv` | `358871fa1311a802799df86e56c3d633513566965b01412d058e0f8fbe6cd54b` |
| `asset_information.csv` | `33f9897b14087068fba53a0bc9e24a0031b096bd3ad3e977e534153f29b7a590` |
| `customer_information.csv` | `c4ad52ebca90e32bf3df5eb64f362b7a3437b77d978b22627cc46927fe7064af` |
| `close_prices.csv` | `6ba1fe8390b31dfb3ab4e3e824910f9e8da4684cb6074cdb82eb6422a323656d` |
| Supplied `users.txt` | `22e733966f672916d07dcdf84820c68638419240c9ceab35b8fae146610d9393` |
| Official `protocol.json` file | `350165674ae34fbc8cad25051ee86eeae5930690bd96b4f6c65b6ef0af8e629d` |

Reviewed repository/main snapshot and publication base: `8658e30e887c25e2a33ad3a989cf468988de4f0b`. The local official package is absent from that tree; its starter and extensions are raw-byte identical to `third_party/teacher_far_trans/` at that revision. Tests and README differ beyond line endings; neither was substituted for the official package. The official wrapper/users/protocol govern, not teaching defaults. A starter semantic `protocol_hash` is not the official protocol file's byte hash.

[PR #33](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/33) and the [canonical workflow](final-team-workflow-proposal-2026-11-27.md) confirm the hardware-aware split in principle: Yuqi prepares candidates/features/interfaces and independently verifies saved outputs; Chen owns deployment and GPU inference. Design/final selection/paper/defence remain joint. This is not interface acceptance or new execution authorization.

[PR #32](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/32) remains an unmerged scientific proposal: improved retrieval, recency–frequency ranking, repeatability/permutations and selective/hybrid intervention are not selected or authorized here. April300 is exposed historical evidence; saved A0 cannot become matched predictions for a changed pool.

## Reuse and integration gaps

| Source | Reuse | Final gap |
| --- | --- | --- |
| `individual/xiayuqi/hw2/audit_coverage.py` | Historical-only inputs/explicit-user CBF generation. | New adapter must consume supplied official users and September cutoff; avoid label-building audit entrypoints. |
| `hw2/ranking/features.py` and preserved individual implementation | Three-feature arithmetic, one-time six-decimal quantization, ordered payload digests. | Baseline loading/build/freeze teaching contracts are June/100-user-specific; preserve them and version Final bindings separately. |
| `hw2/ranking/scoring.py` | Deterministic Control with exact score/tie arithmetic. | Exactly 50 rows; requires newly frozen same-window Control, not historical June predictions. |
| `hw3/manifest/build.py` | Configurable dates and sealed historical manifest. | Size-based selection is not an official users-file loader; `--size 500` alone is insufficient. |
| `hw3/handoff/normalized_inputs.py` / evaluation modules | Candidate/feature/settings/mapping bindings and independent saved-output checks. | A0/A1 paired schemas are not a generic single-method Final interface; do not invent paired arms to satisfy them. |
| `hw2/inference/` / `hw3/inference/` | Strict parsers, journals, interruption evidence and deterministic fallback. | Historical Mac/MLX/runtime pins and different completion policies need an explicit Final adapter; no GPU compatibility implied. |
| Supplied Ranker | Required relevant comparator, history-rich prompt, extraction/fallback logs. | Preserve comparator policies; distinct from team feature-only information/strict parsing/Control fallback. Stock adapter loads truth even with `--prepare-only`. |
| Official evaluator | Exact format, raw-source/user hashes, universe/warmth and population checks. | Four baseline files passed. New-method/final-file evaluation needs its own permitted scope; no validation-only CLI is supplied. |

The existing April300 baseline helper offers historical unrestricted/restricted ranking semantics but requires paired inputs and old source pins. Its post-hoc hybrid helpers are not an authorized new Final method. Do not copy those protocols or rankings into Final evidence.

## Completed and pending

- [x] Four fixed baselines: one official starter run and four single-method official evaluator calls, with exact full-precision agreement against both references. See the linked report; reuse saved evidence.
- [x] Raw dataset/user hashes, 500-user coverage, 785-asset universe and 71 nonempty-truth users verified; private outputs preserved locally.
- [ ] Jointly confirm candidate/information scope, model/runtime and completion/parser/repair/retry/fallback policy for **each** inference path.
- [ ] Confirm native evidence formats/sidecars, private delivery location and timing/cache definitions.
- [ ] Obtain Chen's explicit input-acceptance and complete-result-delivery date/time/time zone, leaving independent-verification time before submission.

The Draft PR requests review and interface agreement only. It neither chooses a final method nor authorizes experiments, scoring or scientific extensions.
