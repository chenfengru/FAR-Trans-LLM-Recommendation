# Independent Final saved-prediction acceptance — Draft normalized contract

**1 December 2026. Synthetic implementation evidence only; no real saved predictions processed.** This is an independent structural/parser/Control acceptance tool, not a relevance scorer, inference launcher or proof of actual model execution. It imports no Chen inference/parser/projection code. It reuses PR #36's original-input validator, reviewed Control scorer, strict HW2 parser, canonical JSON and synthetic context helper. No labels, truth, scores, model or dataset readers are invoked in the tests.

## Dependency and review base

This separate branch is **stacked on PR #36's branch**, including its dated delivery update at `4ed5b3a91cf23aa6c42309a1887bd63d3a974e70`. The Draft PR base is `feature/xiayuqi-final-official-input-preparation`, not an assumption that PR #36 is merged. Only acceptance code/tests/documentation are added relative to that base. Do not copy just this file into an older main lacking `official_inputs.py` and its modules.

Observed environment: CPython **3.13.14**, native Windows, standard library only. Python 3.10+ and the complete project package hierarchy are required. No dependency installation. Existing input-validator and fixture evidence are reused; only the new acceptance suite is executed.

## Explicit scope and agreement boundary

Accepted coordination direction is original bundle immutability, a **separate model-facing positional C01..C50 view**, sealed forward/inverse/ordered mappings, one inverse projection of accepted aliases and direct original-ISIN Control fallback. This code **verifies supplied mappings**; it does not generate mappings or alter a real bundle. Serialization recipes below are a versioned proposal for the adapter, not an assertion that Chen already emitted these formats.

`final_qwen3_feature_only` remains a proposed method label for confirmation, not a code default. EOS, operational-error, recovery and serving policies remain pending. A real CLI call must receive independently pinned policy bytes marked `jointly_confirmed`, with explicit decision fields and a nonempty confirmation reference. The operator must actually verify that reference and agreement: a JSON status string alone is not proof of authorization. `synthetic_test_only` is accepted only with in-memory invented-input envelopes used by tests; CLI real bundles always have `synthetic_only=false`.

No policy defaults or guessed native-field aliases exist. Null/missing/unknown policy/schema/status/mapping fails closed. Only a declared **single-attempt/no-repair/no-retry** contract is implemented; other recovery strategies require a separately reviewed version, not automatic interpretation. This does not independently select that strategy for official inference.

## Normalized schemas (not current #34 native log formats)

All new fingerprints use SHA-256 of UTF-8 compact sorted-key finite JSON plus one LF (`fixture.canonical`). File-byte pins are separately supplied for all CLI inputs; canonical object digests are not silently substituted for native file hashes. Preserve native receipts separately. A reviewed source-bound native-to-normalized adapter is still needed; the tool rejects arbitrary native receipt schemas.

### Inputs

The CLI first calls `official_inputs.validate_bundle` with the independently supplied inventory pin; only then reads the already-verified protocol, contexts, manifest and Control into `fkn-final-acceptance-inputs-v1`. Manifest/protocol bindings, 500 routes, 785 universe, Top50/three-feature alignment, cutoff and Control checks are reused unchanged. The pure API uses the same content checks for invented in-memory examples. It does not reconstruct historical features, regenerate candidates or consult outcomes.

### Mapping: `fkn-final-model-mappings-v1`

Exact top-level fields: `schema,input_inventory_sha256,input_manifest_sha256,policy,users,ordered_mappings_sha256`.

- `policy` must be `candidate_position_C01_C50-v1`.
- `users` follows exact frozen user order; every entry has exactly `user_id,forward,inverse,mapping_sha256`.
- `forward` is an ordered list of `{asset_id,alias}` for the unchanged candidate positions; alias at position 1 is C01, through C50. No row moves. `inverse` is the complete alias→original-asset object, independently checked for equality/bijection/round trips.
- `mapping_sha256` seals canonical `forward`; `ordered_mappings_sha256` seals ordered `[{user_id,mapping_sha256}]`. The entire mapping document also has its own canonical and file-byte seals. This recipe is explicit, not presumed equivalent to earlier HW3 mapping hashes.

### Policy: `fkn-final-acceptance-policy-v1`

Exact fields: `schema,status,confirmation_reference,method_label,require_eos,invalid_returned,incomplete_returned,operational_failure,recovery`.

- `require_eos`: explicit boolean; no default. Native completion remains separately derived from observed stop/EOS evidence.
- Each serving field: explicit `control_top10` or `unserved`. Pending/null values are rejected. `invalid_returned` applies to parser/membership failures; `incomplete_returned` to strict-valid text rejected by the declared completion rule; `operational_failure` to explicit worker/lifecycle errors.
- `recovery`: only explicitly agreed `single_attempt_no_retry` supported by this version. All attempt records require `repaired=false,retry_count=0`.

Tests supply a conspicuously invented policy (`status=synthetic_test_only`, method `synthetic_acceptance_only`), not an official choice. The CLI does not mint a policy or accept the test marker for real inputs.

### Run configuration: `fkn-final-saved-run-config-v1`

Exact fields: `schema,input_inventory_sha256,input_manifest_sha256,mappings_sha256,policy_sha256,model_runtime,source_sha256`. Runtime/source evidence objects must be supplied, not invented by the tool. They are checked for presence/pins and cross-file consistency, **not certified as actual weights, code transmission or execution**. Model/tokenizer inventories, native evidence, timing and source attestations remain separate human/adapter review duties.

### Attempts: `fkn-final-saved-attempts-v1`

Exact top-level fields: `schema,input_inventory_sha256,input_manifest_sha256,mappings_sha256,policy_sha256,run_config_sha256,records`. Exactly one terminal record for each of the 500 frozen users, unique attempt identities, no missing/duplicate/extra users. Records may be stored in different order, but are matched by exact user ID.

Each record has exactly:

```text
user_id, attempt_id, mapping_sha256, status, raw_text,
finish_reason, eos_observed, native_complete, strict_raw_valid,
method_accepted, operational_failure, fallback_used, termination_confirmed,
repaired, retry_count, error, final_asset_ids
```

`status` is the explicit projection `returned,error,timeout,interrupted`; unknown native codes need an adapter. `finish_reason` is explicit stop/length/null and EOS is boolean/null; unknown/missing evidence is not inferred from JSON. Native completion is checked independently. Returned results require observed completion fields and confirmed worker exit; failed/unknown lifecycle must be projected operational, not masquerade as returned success.

Raw text is independently strictly parsed for exactly ten distinct presented aliases—no fences/extraction/repair/case normalization. The saved raw-validity claim must agree. On explicit operational failure, valid-looking text **cannot** yield method acceptance; producer validity may be unavailable/null and independent partial-text parsing is accounted separately. Only accepted aliases are inverse-mapped once. Control is already original-asset space and is never inverse-mapped, including namespace collisions. Unconfirmed termination cannot be accepted as a served fallback. Unknown policy is rejected, not filled with a guessed fallback.

### Predictions and summary

Exact CSV header `method,user_id,rank,ISIN`; identifiers remain strings. Each served user requires ranks 1–10 exactly once, unique original assets in its frozen pool, exact decoded/Control order and the explicit policy method label. Unserved users must have no fabricated prediction rows, but must still appear in the 500-user terminal ledger.

Summary reports aggregate accounted/accepted/fallback/operational/unserved counts, raw-text validity and pins. **`complete_submission` is false if any user is unserved or fewer than 5,000 rows exist.** A structurally consistent partial failure is not a compliant completed submission; exit zero alone must not be interpreted as complete. No recommendation metrics are computed and no policy/model/scientific acceptance is attested.

## Commands

Only the following necessary synthetic test command was run in this stage:

```powershell
python -B -m unittest individual.xiayuqi.final_integration.test_saved_acceptance -v
```

**11/11 tests PASS in 31.222 s**, native CPython 3.13.14. Entire 500-user/5,000-row examples are invented in memory, not loaded from a real bundle or saved to Git. Tests cover alias decoding, namespace-collision fallback, malformed/duplicate/out-of-pool raw text, missing/duplicate/extra routes/attempts, missing/wrong mappings and seals, EOS versus syntax, explicit operational-unserved accounting, unknown schemas/pending policy rejection, status contradictions, repairs/retries and CSV rank/asset/method/missing-row consistency. Existing baseline, fixture and adapter suites were not rerun.

Future private CLI usage, **documented only, not run**; all hash values must come from trusted independent records:

```powershell
python -B -m individual.xiayuqi.final_integration.saved_acceptance --input-bundle <verified-private-inputs> --input-inventory-sha256 <actual-pin> --mappings <private-mappings.json> --mappings-sha256 <file-pin> --policy <confirmed-policy.json> --policy-sha256 <file-pin> --run-config <private-config.json> --run-config-sha256 <file-pin> --attempts <private-attempts.json> --attempts-sha256 <file-pin> --predictions <private-predictions.csv> --predictions-sha256 <file-pin>
```

CLI prints only aggregates; refusal messages do not print IDs/raw text/private paths. It writes no files, blocks model/network imports and named truth/evaluation inputs, and accepts only explicitly pinned saved artifacts. Real records, mappings, native attempts, predictions and policy receipts remain private and are not included in this PR. No new input regeneration, real saved-output processing, scoring, model call, inference authorization or final selection occurred.
