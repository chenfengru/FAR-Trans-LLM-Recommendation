# Pure feature-only prompt contract — synthetic validation only

**Policy status: proposed, not agreed team settings.** See
[FEATURE_MANIFEST_PROPOSAL.md](FEATURE_MANIFEST_PROPOSAL.md) for the concrete
candidate-category, denominator, normalization and precision proposals and their
affected counts. The validation schema does not approve these computation rules.

## Implemented interface

`feature_prompt.py` contains only standard-library imports and pure functions:

```python
validate_candidate_ids(candidate_ids: list[str]) -> tuple[str, ...]
validate_feature_rows(candidate_ids: list[str], feature_rows: list[dict]) -> list[dict]
build_feature_prompt(candidate_ids: list[str], feature_rows: list[dict]) -> str
wrap_ranker_response(user_id: str, protocol_hash: str,
                     ranked_ids: list[str], candidate_ids: list[str]) -> dict
```

The caller supplies the authoritative frozen ordered 50 IDs. These pure functions
validate rows against that supplied list; independently proving its identity with
the saved CBF pool remains the responsibility of the existing protocol evaluator.
They never sort, retrieve, fit features, load data, import a model, or mutate inputs.

Each of the 50 rows must have **exactly** these fields:

| Field | Validation |
| --- | --- |
| `candidate_id` | String equal to the fixed ID at this row's position |
| `prior_asset_buys` | Integer >= 0; boolean/fractional count rejected; no implicit cap |
| `category_affinity` | Finite JSON integer/float in [0,1]; boolean rejected |
| `normalized_popularity` | Finite JSON integer/float in [0,1]; boolean rejected |

Require 50 distinct nonempty, unpadded string IDs, 50 rows, and matching ID order.
Reject missing/extra fields, duplicate/unknown/reordered row IDs, non-list
containers, nonnumeric values, NaN/infinity, and out-of-range values. Validation
returns fresh canonical dictionaries and preserves supplied numbers unchanged.

The prompt contains fixed instructions/feature definitions and 50 compact JSON
arrays in explicit column order. Positional rows preserve the allowed four values
without introducing any new information. No function accepts a profile, asset
names, raw transactions, dates, labels, or arbitrary context. Metadata such as
user ID and protocol hash is kept outside the prompt in the Starter envelope.

## Executed synthetic tests and demonstration

From the worktree root:

```powershell
python -m unittest discover -s individual/xiayuqi/hw2 -p "test_feature_prompt.py" -v
python individual/xiayuqi/hw2/synthetic_feature_demo.py
```

**15 tests passed in 0.989 seconds**, including nonmutation, schema restrictions,
ID order/duplicates, numeric boundaries/types, forbidden extra data, precision
preservation, and response-envelope validation. Python 3.13.14 was used.

The demo uses only invented IDs `SYN001` through `SYN050` and invented values.
It does not compute any feature from the dataset or run a deterministic ranker.
For zero-based row index `i`, fixture values are `i % 4`, `(i % 5)/4`, and
`(50-i)/50`. These formulas are fixture generators, **not experiment policies**.

`load_pinned_parser()` uses the already available local reference at instructor
revision `f6850861ea20a51e1fb018ee4e5f840c2ac759e0`. It checks HEAD and the
Git blob identities of `ranker.py` and `data_adapter.py` before importing the
unchanged `parse_ranking()` function. If reference source is absent, it fails
instead of downloading it. No runtime/model function is imported or invoked.

The fake response is a JSON array of `SYN001` through `SYN010`. The actual pinned
parser accepts it with `parse_repaired=false`; additional tests check fenced-array
repair reporting and rejection of duplicate/out-of-pool IDs. The envelope has
exactly `user_id`, `stage="ranker"`, `protocol_hash`, and `ranked_ids`. The demo's
`SYNTHETIC_USER_ONLY` and 64-character all-`a` hash are explicitly synthetic, not
a real evaluated user or our real protocol hash.

Generated, fully synthetic shareable artifacts:

- `SYNTHETIC_FEATURE_PROMPT.txt`: one complete 50-row prompt, no real data.
- `synthetic-feature-demo.json`: fake response, parser result, synthetic Starter
  envelope, source revision, and explicit `synthetic_fixture_no_inference` status.

The files are intentionally separate from all existing measured evaluation
results. All real user-level records and pinned reference source remain ignored
under `local/`. No instructor code was modified; no model was downloaded or
called. No LLM experiment or performance result is claimed.

## Must agree with Chen Fengru before a real comparison

1. **Missing-category treatment.** Define what to do for a missing/ambiguous as-of
   candidate category and for users with no categorized history, including the
   category-affinity denominator. A prior zero-affinity suggestion is provisional.
   Do not backfill from later metadata or change the fixed candidate membership.
2. **Popularity normalization.** Agree on the historical distinct-buyer counting
   policy, normalization reference (candidate-pool maximum versus another shared
   reference), and zero-denominator handling. The prior within-pool-max proposal
   is not made an experiment setting by this interface.
3. **Numerical precision.** Agree on integer/float or decimal representation,
   rounding/quantization and its stage, serialization, and deterministic tie
   handling. Both rankers must read the same serialized feature values.

The builder currently uses ordinary JSON serialization without additional
rounding. That is implementation behavior for supplied/synthetic values, **not a
frozen empirical precision policy**. It neither invents missing values nor
normalizes popularity. The prompt's broad affinity/popularity definitions leave
these unresolved computation choices to the shared feature-manifest specification.

The AI agent executed these checks. Xia Yuqi's personal verification remains
pending. This work validates an interface and fake parser handoff, not a completed
deterministic-control or LLM experiment.
