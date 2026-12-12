# May development production adapter V1

This package implements the 200-user May development plan. Run the first 20
users as a pilot. Continue with the remaining 180 only after independent
acceptance and separate authorization. The 40 pilot calls are included in the
400-call limit. V1 prompts, alias/display policies, strict parser, MLX backend
and constrained decoder use the published code. One supervised child runs each
batch with the existing 600-second worker and 6,000-second cumulative deadline.

The checked-out historical source must match `fd93e47d9b907ebe14eb23aaa45121b0aa18f714`
outside this package. The new package ports the context-dependent portions of
Native V2, producer, phase loop and seal writer because their original entrypoints
accept invented contexts only. It imports the original journal validator, MLX
engine, process supervisor, atomic storage and lock. The old entrypoints and
source pins still apply to their original versions.

## Review and authorization

Yuqi reviews this exact source and the pinned outcome-free package contract.
The operator authenticates data access, the source review and the specific
execution authorization out of band. Compute the adapter digest from the
reviewed checkout and compare it with the review record:

```sh
"$HOME/Practical-DeepLearning/week09_llm/.venv-mlx/bin/python" -B -m individual.chenfengru.final_may_production_v1.cli source-digest
```

The permit is a private JSON object with exactly these fields:

| Field | Required value |
|---|---|
| `schema` | `may-production-authorization-v1` |
| `phase` | `pilot` or `continue` |
| `run_directory` | Canonical absolute path, fixed for both phases |
| `source_sha256` | Independently reviewed adapter digest |
| `delivery` | Exact public hash map `DELIVERY` in intake.py |
| `config_sha256` | `974c29baad1258a4b7f34a885e928baf628f1cfaac9bf6f31e0e107630edd304` |
| `owner_reference` | Actual owner approval for this phase, path and reviewed source |
| `review_reference` | Actual independent source review |
| `input_access_reference` | Applicable real selected input access grant |
| `pilot_inventory_sha256` | JSON null for pilot, independently accepted pilot inventory hash for continuation |
| `pilot_acceptance_sha256` | JSON null for pilot, exact independent acceptance file hash for continuation |

Supply the exact permit byte digest through the independent authorization
handoff. Reference strings and digests bind the scope and bytes. The operator
establishes who authorized them. No permit is supplied with this code.

Continuation also needs Yuqi's private acceptance JSON with exactly
`schema` = `may-independent-pilot-acceptance-v1`, `pilot_inventory_sha256`,
`run_manifest_sha256`, `decision` = `accept_for_continuation`, and
`reviewer_reference`. Accept the completed pilot boundary only after verifying
all 40 native routes, the 360 not-started slots, actual backend and prompt
bindings, operational dispositions, confirmed termination and the budget.
Retain completed invalid Free-form outputs as unserved. A failed pilot or
blocked marker prevents continuation. Obtain a distinct owner continuation
permit after that review. The phase commands consume the fixed run directory
and continuation marker. Keep these records in place.

## Terminal commands

Run from the reviewed checkout. Use a fresh private output path with an existing
parent and authentic approval files. Set the seven shell variables used below
from the actual private handoff: `MAY_RUN`, `MAY_PILOT_AUTH`,
`MAY_PILOT_AUTH_SHA256`, `MAY_CONT_AUTH`, `MAY_CONT_AUTH_SHA256`,
`MAY_PILOT_ACCEPTANCE`, `MAY_PILOT_INVENTORY_SHA256`.

Pilot:

```sh
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 "$HOME/Practical-DeepLearning/week09_llm/.venv-mlx/bin/python" -B -m individual.chenfengru.final_may_production_v1.cli pilot --handoff "$HOME/Private/FAR-Trans-May200" --run "${MAY_RUN:?}" --authorization "${MAY_PILOT_AUTH:?}" --authorization-sha256 "${MAY_PILOT_AUTH_SHA256:?}"
```

Continuation:

```sh
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 "$HOME/Practical-DeepLearning/week09_llm/.venv-mlx/bin/python" -B -m individual.chenfengru.final_may_production_v1.cli continue --run "${MAY_RUN:?}" --authorization "${MAY_CONT_AUTH:?}" --authorization-sha256 "${MAY_CONT_AUTH_SHA256:?}" --pilot-acceptance "${MAY_PILOT_ACCEPTANCE:?}" --inventory-sha256 "${MAY_PILOT_INVENTORY_SHA256:?}"
```

## Verification and private return

Keep the printed inventory hash independently. Verify each seal on the same
reviewed source:

```sh
"$HOME/Practical-DeepLearning/week09_llm/.venv-mlx/bin/python" -B -m individual.chenfengru.final_may_production_v1.cli verify --run "${MAY_RUN:?}" --phase pilot --inventory-sha256 "${MAY_PILOT_INVENTORY_SHA256:?}"
```

For the terminal seal use `--phase full` and the newly printed full inventory
hash. Review `acceptance.json`, `ledger.json`, the worker binding/runtime and
supervision files, `BUDGET.json` and `INVENTORY.json`. Read-only permissions
and an external hash support tamper detection. A failure marker overrides any
earlier terminal seal. Never repeat attempts after a failed or uncertain run.

Privately hand off the accepted sealed results and the separately communicated
inventory and `outcomes.json` hashes. `outcomes.json` has the complete 400
status-aware routes expected by the PR #45 comparison. `predictions.csv` has
accepted rankings only and uses the four-column submission syntax for tooling
compatibility. The inventory labels it May development. Scoring and labels
require their own authorization.

Input intake validates the authenticated archive and delivered attestation
against published pins and checks the existing 200 tokenizer profiles against
the reconstructed prompts. The worker independently renders its batch with the
actual loaded tokenizer before generation. Raw CSV reconstruction is outside
this adapter. Development tests use invented inputs and mock generation only.
