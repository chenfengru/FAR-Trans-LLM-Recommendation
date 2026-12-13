# G2 Stage 2 constrained adapter

This package implements the optional constrained stage from the frozen
[protocol](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/blob/7313ff96e3bac683eade50f334eeef073344ddd5/docs/final-id-factorial-c2-plan-2026-12-08.md).
Stage 1 is authenticated with its original verifier and checkout at
`4335be2212ee8f2b1bf5a42ff082a884430a7ea3`. Stage 2 uses the same archived
May50 inputs, route plan, prompts and token profiles. The production process
entrypoint uses the reviewed MlxEngine with the constrained arm and existing
Processor. Its pinned MLX-LM stream performs one initial processor callback
and one lookahead callback per emitted token, including the terminal EOS.

The new adapter binds the strategy and constraint source, accepts only the
strict ten-distinct-alias contract, and checks observed terminal state, raw
text, EOS, and route-bound constraint telemetry. Operational or evidence
failure stops further generation. Incomplete evidence can be sealed for
diagnosis. Production acceptance refuses blocked or failed runs. The 210
calls include a 25-call pilot, then 185 calls in nine serial batches. Worker
deadlines stay at 600 seconds and the cumulative limit stays at 6,000 seconds.

## Offline preflight

Set `G2_STAGE1_CHECKOUT` to the clean original worktree, `G2_STAGE1_RUN` to the
sealed original run, and `G2_STAGE2_PREFLIGHT` to a new private directory.

```sh
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 "$HOME/Practical-DeepLearning/week09_llm/.venv-mlx/bin/python" -B -m individual.chenfengru.final_id_factorial_stage2_v1.preparation --may50 "$HOME/Private/FAR-Trans-May50-Factorial" --may200 "$HOME/Private/FAR-Trans-May200" --stage1-checkout "${G2_STAGE1_CHECKOUT:?}" --stage1-run "${G2_STAGE1_RUN:?}" --output "${G2_STAGE2_PREFLIGHT:?}"
```

## Manual commands after review and authorization

The owner approves the exact source, profiles, strategy and canonical new
run directory for each phase. Authenticate owner, independent reviewer and
input-access references out of band. The permit schema is
`g2-stage2-permit-v1`, with `phase` (`pilot` or `continue`), `scope`,
`owner_reference`, `review_reference`, `input_access_reference`,
`pilot_inventory_sha256` and `pilot_acceptance_sha256`. Scope binds
`run_directory`, `source_sha256`, `input_sha256`, `plan_sha256`,
`config_sha256`, `profiles_sha256`, the full `strategy` from the receipt, and
`stage1_inventory_sha256`. Pilot has null pilot pins. Continuation requires
a separate permit and an independently reviewed pilot acceptance document
using `g2-stage2-pilot-acceptance-v1` with `pilot_inventory_sha256`,
`run_manifest_sha256`, `decision` = `accept_for_continuation`, and
`reviewer_reference`. Use the externally authenticated document hashes.
This package creates no permits.

```sh
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 "$HOME/Practical-DeepLearning/week09_llm/.venv-mlx/bin/python" -B -m individual.chenfengru.final_id_factorial_stage2_v1.execution pilot --may50 "$HOME/Private/FAR-Trans-May50-Factorial" --may200 "$HOME/Private/FAR-Trans-May200" --profiles "${G2_STAGE2_PREFLIGHT:?}/PROFILES.json" --run "${G2_STAGE2_RUN:?}" --permit "${G2_STAGE2_PILOT_PERMIT:?}" --permit-sha256 "${G2_STAGE2_PILOT_PERMIT_SHA256:?}"
```

Verify the privately communicated pilot inventory with `execution verify
--phase pilot --run ... --inventory-sha256 ...` before independent
acceptance. After separate continuation authorization:

```sh
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 "$HOME/Practical-DeepLearning/week09_llm/.venv-mlx/bin/python" -B -m individual.chenfengru.final_id_factorial_stage2_v1.execution continue --run "${G2_STAGE2_RUN:?}" --permit "${G2_STAGE2_CONT_PERMIT:?}" --permit-sha256 "${G2_STAGE2_CONT_PERMIT_SHA256:?}" --inventory-sha256 "${G2_STAGE2_PILOT_INVENTORY_SHA256:?}" --acceptance "${G2_STAGE2_PILOT_ACCEPTANCE:?}"
```

`comparison` takes `--stage1-checkout`, `--stage1-run`, `--stage2-run`, and
`--inventory-sha256` (Stage 2 full seal). It reauthenticates both stages and
prints only aggregates. Each stage keeps its own accepted-quartet
denominator. Paired gains use only users with all eight main outputs
accepted, at most five given Stage 1. An empty paired denominator yields
null means and intervals. These are selection-conditioned sensitivity
comparisons.
