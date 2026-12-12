# July200 constrained production adapter V1

This adapter emits the Qwen3 constrained component for PR #47's frozen
LightGBM + protected-H3 development comparison. The input archive contains no
learned CPU ranks. Yuqi joins independently accepted original-asset rankings
to the sealed LightGBM full50 and applies the fixed H3 rule in the separate
authorized evaluation path.

The July protocol binds the July 1, 2021 exclusive cutoff, exact outcome-blind
200-user order, and one constrained attempt per user. Ten 20-user batches use
the reviewed 600-second worker deadline and 6,000-second cumulative budget.
The first batch is the 20-call pilot. The one-shot continuation has at most
180 calls. Any invalid constrained result is an operational failure. Earlier
authenticated completed attempts remain eligible for export after confirmed
termination. Missing or mismatched worker evidence or unconfirmed termination
blocks a new seal and stops further batches.

July has its own input context, permit, execution spec, journal envelope and
acceptance schema. It ports the date-dependent V1 prompt construction and the
context/batch-dependent May V1.1 orchestration because their historical
entrypoints enforce May and paired-route assumptions. It imports the frozen
MLX engine, constraint state machine, strict parser, Native V2 journal
validator, subprocess supervisor, atomic storage and lock. Alias and display
permutations retain the V1 seed values and hash domains. Model messages contain
only candidate aliases, aligned feature data and the last 20 candidate Buy
events. The local input receipt attests to the delivered bundle and source
receipt bindings. It records no independent raw-source reconstruction.

## Preparation and review

Run from the reviewed checkout. Use a fresh private output directory.

```sh
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 "$HOME/Practical-DeepLearning/week09_llm/.venv-mlx/bin/python" -B -m individual.chenfengru.final_july_production_v1.preflight --handoff "$HOME/Private/FAR-Trans-July200" --output "${JULY_PREFLIGHT:?}"
```

This authenticates the archive and renders 200 inputs using an offline
tokenizer. Keep the profile byte pin from `TOKENIZER-RECEIPT.json` independently.
The model worker independently renders its batch and compares token IDs,
template, prompts and mapping before generation.

Yuqi reviews the exact adapter commit and digest, fixed profile pin, and July
protocol. The operator authenticates selected-input access, the source review
and separate owner execution approvals out of band. Hashes bind the documents
and do not prove consent. The following is the JSON permit schema. Populate
references only from actual approvals.

| Field | Value |
|---|---|
| `schema` | `july-production-authorization-v1` |
| `phase` | `pilot` or `continue` |
| `run_directory` | Canonical absolute path, fixed for both phases |
| `source_sha256` | Reviewed `cli source-digest` value |
| `delivery` | Exact `DELIVERY` map in intake.py |
| `config_sha256` | Frozen runtime configuration pin in tokenizer receipt |
| `profiles_sha256` | Exact sealed profile bytes hash |
| `owner_reference` | Owner approval for this phase, source, profiles, path and call limit |
| `review_reference` | Actual independent source review |
| `input_access_reference` | Applicable real selected input access grant |
| `pilot_inventory_sha256` | Null for pilot, independently accepted pilot inventory SHA-256 for continuation |
| `pilot_acceptance_sha256` | Null for pilot, independent pilot acceptance document SHA-256 for continuation |

After authenticated pilot approval:

```sh
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 "$HOME/Practical-DeepLearning/week09_llm/.venv-mlx/bin/python" -B -m individual.chenfengru.final_july_production_v1.cli pilot --handoff "$HOME/Private/FAR-Trans-July200" --profiles "${JULY_PREFLIGHT:?}/profiles.json" --run "${JULY_RUN:?}" --authorization "${JULY_PILOT_AUTH:?}" --authorization-sha256 "${JULY_PILOT_AUTH_SHA256:?}"
```

For independent pilot acceptance, verify the external inventory pin and
terminal journal, and inspect all native/binding/runtime/supervision receipts.
A complete pilot has 20 executed routes and 180 explicit not-started routes.
The acceptance JSON must contain exactly `schema` =
`july-independent-pilot-acceptance-v1`, `pilot_inventory_sha256`,
`run_manifest_sha256`, `decision` = `accept_for_continuation`, and the actual
`reviewer_reference`. A separate owner continuation permit must bind its hash.

```sh
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 "$HOME/Practical-DeepLearning/week09_llm/.venv-mlx/bin/python" -B -m individual.chenfengru.final_july_production_v1.cli continue --run "${JULY_RUN:?}" --authorization "${JULY_CONT_AUTH:?}" --authorization-sha256 "${JULY_CONT_AUTH_SHA256:?}" --pilot-acceptance "${JULY_PILOT_ACCEPTANCE:?}" --inventory-sha256 "${JULY_PILOT_INVENTORY_SHA256:?}"
```

Verify with `cli verify --run "$JULY_RUN" --phase pilot --inventory-sha256
"$JULY_PILOT_INVENTORY_SHA256"`. Use `--phase full` and the separate terminal
inventory pin for the full seal. Return sealed evidence privately. The
read-only seal contains `outcomes.json` for all 200 routes, an accepted-only
`predictions.csv`, native receipts and original-asset rankings. File modes
and independent inventory hashes support tamper detection. Keep the original
plan, pilot seal and any failure marker; never repeat attempts to replace errors.

The reviewed execution environment must retain the frozen checkpoint and
package pins. This package has no CSV, truth, LightGBM fitting, teacher
generation or scoring entrypoint.
