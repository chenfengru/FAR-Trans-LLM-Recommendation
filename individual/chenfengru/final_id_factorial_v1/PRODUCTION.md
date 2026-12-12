# G2 Stage 1 production preparation

Use the exact reviewed G2 checkout and the authenticated May50 and May200 input-only
archives. This adapter implements only Free-form Stage 1. Its ten serial workers
end at slots 25, 50, 70, 90, 110, 130, 150, 170, 190 and 210. The first 25 slots
are five complete user blocks including five I0 repeats. Each worker has up to
600 seconds, subject to a 6,000-second cumulative worker budget. No adaptive
sampling or retry. A syntactically invalid output remains a completed observation.
An authenticated, confirmed operational abort can be sealed as an incomplete
experiment. Evidence drift or unconfirmed termination blocks a new seal.

## Offline preflight

```sh
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 "$HOME/Practical-DeepLearning/week09_llm/.venv-mlx/bin/python" -B -m individual.chenfengru.final_id_factorial_v1.preparation --may50 "$HOME/Private/FAR-Trans-May50-Factorial" --may200 "$HOME/Private/FAR-Trans-May200" --output "${G2_PREFLIGHT:?}"
```

Record INPUT-AUTHENTICATION.json, TOKENIZER-RECEIPT.json, PLAN.json and
PROFILES.json in a private location. Key hashes in the receipt are derived
from the actual pinned tokenizer with an 8192 total context limit, including
the 256-token generation allowance. Use the private aggregate receipt for
review. The recipient checks historical buy counts and pool-normalized
popularity against May200, and category-affinity bounds and precision.
The sender reconstructed category affinity from pinned historical sources.
This delivery contains new reconstructed rows rather than archived feature bytes.

## Independent review and permits

Before a manual model run, have the independent reviewer accept the exact
source, input/archive, plan, configuration and profile pins and the proposed
25/185 partition. Obtain distinct owner authorization for each phase and
authenticate data access, review and owner references out of band. Hashes
authenticate bytes and link supplied records, while the operator verifies
consent and authority. The adapter provides no authorization artifacts.

The exact JSON permit keys are `schema` (`g2-stage1-permit-v1`), `phase`
(`pilot` or `continue`), `scope`, `owner_reference`, `review_reference`,
`input_access_reference`, `pilot_inventory_sha256` and
`pilot_acceptance_sha256`. Scope contains `run_directory` (canonical absolute
path), `source_sha256`, `input_sha256` (May50 archive), `plan_sha256`,
`config_sha256`, and `profiles_sha256` (exact bytes). The two pilot pins
are null in the pilot permit. Use independently authenticated byte hashes
for approvals.

After review and explicit pilot authorization:

```sh
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 "$HOME/Practical-DeepLearning/week09_llm/.venv-mlx/bin/python" -B -m individual.chenfengru.final_id_factorial_v1.execution pilot --may50 "$HOME/Private/FAR-Trans-May50-Factorial" --may200 "$HOME/Private/FAR-Trans-May200" --profiles "${G2_PREFLIGHT:?}/PROFILES.json" --run "${G2_RUN:?}" --permit "${G2_PILOT_PERMIT:?}" --permit-sha256 "${G2_PILOT_PERMIT_SHA256:?}"
```

Independently verify using the communicated inventory pin:

```sh
"$HOME/Practical-DeepLearning/week09_llm/.venv-mlx/bin/python" -B -m individual.chenfengru.final_id_factorial_v1.execution verify --run "${G2_RUN:?}" --phase pilot --inventory-sha256 "${G2_PILOT_INVENTORY_SHA256:?}"
```

The reviewer checks operational integrity, including runtime, exact profile
bindings, confirmed termination and complete accounting. Ranking validity
need not be 100%. The actual independent acceptance document has keys
`schema` (`g2-stage1-pilot-acceptance-v1`), `pilot_inventory_sha256`,
`run_manifest_sha256` (SHA-256 of canonical RUN.json), `decision`
(`accept_for_continuation`) and `reviewer_reference`. After a successful
pilot boundary and separately authorized continuation:

```sh
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 "$HOME/Practical-DeepLearning/week09_llm/.venv-mlx/bin/python" -B -m individual.chenfengru.final_id_factorial_v1.execution continue --run "${G2_RUN:?}" --permit "${G2_CONT_PERMIT:?}" --permit-sha256 "${G2_CONT_PERMIT_SHA256:?}" --inventory-sha256 "${G2_PILOT_INVENTORY_SHA256:?}" --acceptance "${G2_PILOT_ACCEPTANCE:?}"
```

Use `verify --phase full` with the independently communicated full inventory
hash after continuation. Keep the two pinned input archives at their original
private locations for independent reconstruction. The immutable seal uses
no-overwrite directories, read-only files and externally verified checksums.
It reports frozen label-free metrics and complete route accounting. A
non-complete phase must be reported with its status and denominators.
