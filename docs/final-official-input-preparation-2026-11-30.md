# Official Final outcome-free input preparation — review and private handoff

## Input-only closeout — 1 December 2026

Recipient [real-input acceptance](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/36#issuecomment-7309092510) is now recorded at validator revision `7f953e460cab086aca7ff706218dbcb04bb9ca72`: archive CRC/member checks, separate/extracted inventory equality, 7/7 payload checks and input-only validation for 500 users/25,000 rows/500 Control orders. The recipient explicitly qualified the absence of a separately logged local ZIP SHA command; asset metadata verification is not relabelled as that command. Historical feature recomputation was not independently replayed by the recipient.

Recipient [mapping acceptance](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/37#issuecomment-7310203339) reports independent PR #37 `check_inputs`/`check_mappings` at `5a692448b35a4b43d95fa332fa5e75858321b202`, 500/500 routes, mapping file SHA-256 `6f28c1feb3c00df4e8d9a70fdae6aef7350007a3f194d6bfea972e8cfb0499e6` and ordered mapping hash `bb5a260e50693477c12799736f2d5c2db52757938b7e2f98fb0b64d43c1c0da0`. Model-facing mappings are separate; original bundle bytes and its historical `pending_not_assigned` marker remain unchanged.

[Policy is explicitly confirmed](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/37#issuecomment-7316864768): `method_label=final_qwen3_feature_only`, `require_eos=true`, `invalid_returned=control_top10`, `incomplete_returned=control_top10`, `operational_failure=unserved`, `recovery=single_attempt_no_retry`; strict whole-output JSON/ten unique aliases, no extraction/repair/automatic retry, original-ISIN Control fallback, preserve evidence and stop on operational failure. This does not certify the newly added inference implementation. Owner execution permission is recorded separately in [7317535329](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/37#issuecomment-7317535329); it is not an output-completion or correctness claim.

**PR #36 merge acceptance is limited to input preparation/validation code, unchanged source-reviewed feature/Control definitions, shareable documentation and attributed input/mapping evidence. It does not accept a model run, predictions, #34/live code, real saved-output acceptance, scores, or a completed Final submission.** No new input/model/scoring/baseline run is made for closeout. Existing producer 8/8 and recipient 8/8 unit tests apply to the unchanged code; documentary updates preserve older dated records below. PR #37 remains an independent Draft review, not automatically merged.

---

## Dated status update — 1 December 2026

This update supersedes earlier delivery restrictions **for the explicitly authorized private Release only**, without rewriting the historical preparation record below. The actual immutable bundle is available at [the private verification repository Release](https://github.com/chenfengru/FAR-Trans-April300-Independent-Verification/releases/tag/final-2026-inputs-original-assets-20261130-v1). ZIP: **707,098 bytes**, SHA-256 `9a6c039ed0bcbf57feea5d0b07868c8df24e8e8aa296b8e8277d6f274def445d`; original inventory SHA-256 `d55e7efd0901b93b3853eacbd46dfc8b7e70ebdc54fd02f4fdd131cc094a755d`. Sender-side authenticated download round trip verified all three assets, archive CRC, archived/separate inventory equality and exact bytes/hashes of all seven payloads; input-only validation of the extracted download passed. No records are copied into this main-repository PR.

Chen's [8/8 Mac result at input-validator revision `7f953e460cab086aca7ff706218dbcb04bb9ca72`](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/36#issuecomment-7308433372) is **synthetic code-test evidence only**. It does not validate recipient receipt of the actual 500-user payload or its historical provenance. **Recipient real-bundle input-only validation remains pending.** Please download with authorized private access, verify ZIP/inventory pins, then run `official_inputs validate` from a separate complete checkout of that exact code revision and return exact revision/environment, inventory pin, exit/result summary and counts. Do not post real records or private paths. Documentation changes do not replace the original code/source pins or require bundle regeneration.

Accepted interface direction: preserve original bundle bytes in original ISIN space; use a **separate model-facing view** assigning `C01`…`C50` to preserved candidate positions; seal forward/inverse mappings and ordered mapping hashes; inverse-project accepted outputs exactly once; use Control fallback directly in original ISIN space. No real mappings are generated and the bundle's `pending_not_assigned` remains an immutable historical fact. Proposed method label **`final_qwen3_feature_only` awaits Chen's confirmation**. Exact versioned mapping serialization/hash details belong in the adapter contract. EOS, operational-error, recovery and serving policies remain pending separately. This status/interface reply does not authorize or launch official inference.

---

**30 November 2026. Preparation/validation complete in original-asset space; aliases remain `pending_not_assigned`.** This PR publishes code, invented tests and a shareable summary only. The private bundle is **not uploaded or transferred**. No inference, relevance scoring, baseline rerun, final-method selection or synthetic-guard bypass is authorized by this delivery.

## Verified preparation results

| Check | Completed result |
| --- | --- |
| Cohort | **500** official users in exactly the verified CPU-baseline order |
| Universe | **785** eligible assets |
| Candidates | **50** unique eligible candidates/user; baseline ordered CBF Top50 preserved, no retrieval regeneration |
| Features | **25,000** aligned three-feature rows, reviewed historical arithmetic and six-decimal half-even quantization |
| New Final Control | **500** full 50-asset permutations and **5,000** Top10 entries, computed on the same prepared rows |
| Cutoff | Strictly before **2021-09-01** for historical inputs; profile/metadata/history lineage checked |
| Alias assignment | **0**; no official policy explicitly confirmed, so none independently selected |
| Scope | Preparation/validation only; no model, official scorer, new future labels or method tuning |

The [completed CPU baseline report](final-cpu-baseline-reproduction-2026-11-28.md) supplies the preserved CBF input source; it was not rerun. Sealed baseline inventory SHA-256: `34c2c6ba5593344f93c168630a5c2b0c9b770a93f7b0a5e4251700bd4933adf6`. Only inventory-bound historical `protocol.json`/`contexts.jsonl` are parsed; no predictions, metrics, per-user score/relevance file or result receipt object is consumed. No resampling, candidate reordering or score-based selection occurs.

## Private bundle schema and verification

**Inventory SHA-256:** `d55e7efd0901b93b3853eacbd46dfc8b7e70ebdc54fd02f4fdd131cc094a755d`.

There are exactly seven payloads plus `SHA256SUMS`, retained privately:

| Payload | Contract |
| --- | --- |
| `input-protocol.json` | `fkn-final-original-asset-inputs-v1`: cutoff, ordered users/eligible universe, 50/k10/repeat policy, frozen candidate source, reviewed feature policy, official/source/baseline pins, aliases pending. Outcome-derived fields of the official protocol are **not copied**. |
| `users.txt` | Exact official user-list bytes; private, not committed. |
| `contexts.jsonl` | Byte-preserved historical contexts with explicit field whitelists and source/timestamp checks. Richer context is provenance, not automatically selected as model-visible information. |
| `manifest.json` | `fkn-final-original-asset-features-v1`: input-protocol SHA-256, cutoff and ordered `{user_id,candidate_ids,feature_rows}`. Each row is exactly `{candidate_id,prior_asset_buys,category_affinity,normalized_popularity}` in original eligible ISIN space. |
| `control.jsonl` | Ordered `{user_id,control_order,control_top10}`; full Control permutation and prefix already in original-asset space, not aliases or LLM predictions. |
| `provenance.json` | Source/environment/command and official/user/data/baseline/context hashes, historical date-gateway evidence and pending channel/alias status. May contain private machine metadata; do not post it. |
| `verification.json` | Input-only validation counts and ordered payload digests; no outcome counts/scores. |
| `SHA256SUMS` | All seven actual payload byte hashes, excludes itself. Communicate its pin independently when transfer is agreed. |

After a private channel is agreed and the exact bundle is received, run **input-only validation** from repository root. Replace the directory placeholder with the recipient's private directory; no producer machine path is needed:

```powershell
python -B -m individual.xiayuqi.final_integration.official_inputs validate --bundle-dir <private-bundle-directory> --inventory-sha256 d55e7efd0901b93b3853eacbd46dfc8b7e70ebdc54fd02f4fdd131cc094a755d
```

This checks the externally pinned inventory, exact payload coverage/hashes, schema/route/order/feature alignment, cutoff consistency, full Control and saved verification record. It does not reread source datasets or independently reconstruct historical feature values on the recipient's machine. Producer historical reconciliation/source pins remain separate evidence, not an authenticity proof derived from a marker.

## Implementation and historical-only safeguards

Code: [`official_inputs.py`](../individual/xiayuqi/final_integration/official_inputs.py). It uses preserved reviewed feature arithmetic and exact-integer Control scoring; no teaching-protocol/synthetic-only guard is weakened. The new schema is deliberately separate from the invented fixture.

- CSV records are decoded with a timestamp gateway: rows dated **>= cutoff** are discarded before downstream transaction type/user/asset/amount use. Source bytes are hashed in full for raw provenance, not used as future features. No purchase truth or future-event table is built; outcome-building `load_data` is disabled in this scope.
- Counts use exact full-row deduplication and exclude reconstructed negative transaction IDs. Prior buys stay uncapped. Category affinity includes retained eligible repeats/unknown categories in the denominator; missing/conflicting latest pre-cutoff categories yield zero without backfill. Popularity counts distinct buyers across **all** historical customers and normalizes by the fixed user's pool maximum.
- Ratios round once to six decimals, half-even; consumers do not refit/re-round. Control is `min(buys,3)/3 + affinity + popularity`, with original candidate-position ties. Both full order and Top10 are newly computed on the Final inputs, not copied from June/April predictions.
- Whitelisted contexts are checked against historical profiles, Buy counts and asset metadata. Retained-source max dates were 2021-08-30 for asset metadata and 2021-08-31 for profiles/prices/transactions; these are aggregate gate evidence only.
- CLI access guard prohibits networking, model imports and named outcome/evaluation/prediction-file access. Output requires a fresh ignored/untracked directory and exclusive creation.
- Raw dataset hashes must match the official protocol. For the historical helper **source only**, the original raw starter comparison stopped at CRLF/LF differences; exact in-memory CRLF→LF equivalence is required and both raw hashes are recorded. Neither source is modified and non-line-ending differences are rejected. Dataset raw-hash rules are not relaxed.

Official protocol file pin: `350165674ae34fbc8cad25051ee86eeae5930690bd96b4f6c65b6ef0af8e629d`; official user-file pin: `22e733966f672916d07dcdf84820c68638419240c9ceab35b8fae146610d9393`. All four raw data pins are in the [compatibility checklist](final-package-compatibility-checklist-2026-11-28.md) and private provenance. No actual IDs, feature rows, Control lists, contexts, labels or private artifacts are included in this PR.

## Reused evidence and publication revision

Prior preparation: **8/8 new synthetic adapter-boundary tests PASS**, CPython **3.13.14**, native Windows, **0.921 s**; existing 13-test synthetic fixture evidence reused without rerunning. Original build and saved-bundle validation passed. Independent bundle-only field audit found no outcome-bearing keys; complete seven-file inventory and **11** preparation source pins verified. The official package, data and saved baseline inputs remained unchanged.

Publication base is current main **`00441ea3a352b3f1cc2f2d2aafc82727239a1747`**, which includes #35. Byte-only comparison against the preparation provenance verified all 11 original source pins and the published adapter/tests: **no code changes**; the existing `fixture.py` dependency differs only in checkout CRLF/LF bytes. No algorithm/revision difference requires another test run, so the 8/8 evidence is reused. Actual raw source hashes in the already-prepared private bundle remain the original producer hashes; they are not retagged as this PR's checkout bytes. No bundle was regenerated, inference/scoring run or ignored file uploaded for publication.

Recipient synthetic boundary-test command, if needed for their own environment:

```powershell
python -B -m unittest individual.xiayuqi.final_integration.test_official_inputs -v
```

The historical build command is documented only for reproducibility; the existing private bundle should be reused, not overwritten:

```powershell
python -B -m individual.xiayuqi.final_integration.official_inputs build --data-dir <verified-data-directory> --package-dir <official-package-directory> --baseline-dir <sealed-baseline-classical-directory> --output-dir outputs/<fresh-private-input-directory>
```

## Required integration decisions and private transfer

Chen's [one-user update](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/35#issuecomment-7279776387) and [five-user update](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/35#issuecomment-7280024176) report synthetic MLX success; the latest full 40-test result was still unconfirmed in those reported logs. This is attributed evidence, not independent execution acceptance.

At the preparation-reviewed #34 head **`065b7eb3d8e5d13480b2db5d7d14588142bfdc38`**, the new three-feature bridge still calls synthetic `validate_fixture`, and smoke drivers call `make_fixture`. **This official original-asset schema is not accepted by those entrypoints. Never rename real records synthetic, flip flags or bypass synthetic-only validation.** An explicit reviewed real-input adapter is required; this input-preparation module is not an inference launcher.

Please confirm/propose:
1. Alias policy/bijection/hash recipe, original-ISIN output method label and model-visible information scope; aliases remain unassigned until agreed.
2. Explicit real-input adapter plan and separately agreed EOS/operational-error/recovery/fallback policy, runtime/source pins and current verification evidence.
3. **Private transfer channel and recipient access**. Then transfer only the seven allowlisted payloads and inventory, compare the separately communicated checksum and run input validation. Do not include source datasets, baseline results or enclosing directories. No transfer occurs at this stage.
4. Input acceptance and complete-results delivery dates/times/time zones, plus written extension source/exact deadline. The reported 15 December extension does not establish its clock time or scope.

This Draft PR requests code/schema/handoff review only. It does not assign aliases, accept a final model/method, authorize inference/scoring or change Chen's branch. AI assisted preparation, synthetic checks, documentation and publication.
