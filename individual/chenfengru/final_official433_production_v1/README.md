# Official433 constrained LLM adapter

This package implements the LLM ranking component of `lgbm_qwen3_constrained_h3`
from the [pinned #53 handoff](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/blob/647f03586d4c614f5b834112030dbabfb166e0f0/docs/final-official433-llm-h3-handoff-2026-12-11.md).
CPU rankings and H3 fusion stay with Yuqi. The accepted output is a private
433-item list of user, ordered-pool hash and original-asset Top10 tuples.

The package ports July's date-bound prompt projection and uses the frozen
MLX engine, constraint processor, parser, process supervisor, atomic storage,
and Native V2 journal validation. Its cohort-specific execution code uses the
reviewed G2 evidence checks with the fixed full433 plan. July's source guards
continue to apply to July. The archive's exact official roster order drives all
433 routes, with September 1 as the exclusive history cutoff. The protocol
hash is authenticated through the pinned manifest because protocol.json is
absent from the five-member archive. Archive validation checks the delivered
records and receipt bindings. It does not reconstruct raw history or truth.

## Offline preflight

Set `OFFICIAL_ARCHIVE` to the delivered authenticated ZIP and
`OFFICIAL_PREFLIGHT` to a new directory under a private parent. Run from this
checkout.

```sh
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 "$HOME/Practical-DeepLearning/week09_llm/.venv-mlx/bin/python" -B -m individual.chenfengru.final_official433_production_v1.preparation --archive "${OFFICIAL_ARCHIVE:?}" --output "${OFFICIAL_PREFLIGHT:?}"
```

Receipts bind the archive, roster, ordered pools, plan, exact prompts, asset
mapping and rendered token identities. Preflight measures all routes. Any
input exceeding 7,936 tokens fails preflight and prevents a runnable profile
envelope. A passing envelope reserves 256 output tokens within 8,192 total.

## Proposed full-run command

After independently reviewing the exact source and real preflight pins, obtain
explicit owner authorization for the entire 433-call run. Verify data-access,
owner and reviewer references out of band. The one-use permit JSON has fields
`schema` (`official433-one-use-permit-v1`), `scope`, `owner_reference`,
`review_reference` and `input_access_reference`. Scope contains canonical
`run_directory`, `source_sha256`, `input_sha256` (archive), `plan_sha256`,
`config_sha256` (frozen MLX runtime), `profiles_sha256`, and the complete
`strategy` object copied from the preflight envelope. Use the independently
communicated permit byte hash. A fresh, private run directory is required.
Keep it in place after use.

```sh
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 "$HOME/Practical-DeepLearning/week09_llm/.venv-mlx/bin/python" -B -m individual.chenfengru.final_official433_production_v1.execution full --archive "${OFFICIAL_ARCHIVE:?}" --profiles "${OFFICIAL_PREFLIGHT:?}/PROFILES.json" --run "${OFFICIAL_RUN:?}" --permit "${OFFICIAL_PERMIT:?}" --permit-sha256 "${OFFICIAL_PERMIT_SHA256:?}"
```

The proposed direct run has 21 serial 20-route workers and one final 13-route
worker. Each worker receives at most 600 seconds from a cumulative 6,000-second
budget that charges load, binding, generation and cleanup. Any invalid
constrained output or operational failure stops the sequence. A confirmed,
authenticated failure may leave a diagnostic seal without rankings.
Authentication or termination uncertainty blocks acceptance. There is no
pilot, continuation, retry, replacement, repair or fallback path.

Verify via the external final inventory pin:

```sh
"$HOME/Practical-DeepLearning/week09_llm/.venv-mlx/bin/python" -B -m individual.chenfengru.final_official433_production_v1.execution verify --run "${OFFICIAL_RUN:?}" --inventory-sha256 "${OFFICIAL_INVENTORY_SHA256:?}"
```

Independent verification reconstructs source, input, plan and native routes,
and validates all route-bound metrics and worker supervision before accepting
all 433 projected rankings. Keep original input and evidence privately.
Successful verification is required before separate fixed H3 assembly.
