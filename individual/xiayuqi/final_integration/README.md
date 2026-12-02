# Executable synthetic Final interface fixture — proposal only

## Independent saved-output acceptance proposal (1 December)

[`saved_acceptance.py`](saved_acceptance.py), [`test_saved_acceptance.py`](test_saved_acceptance.py) and [the explicit normalized contract](SAVED_ACCEPTANCE.md) add independent saved-prediction structure/parser/mapping/Control/status checks. The module reuses PR #36 input validation, imports no Chen inference implementation, rejects unknown schemas/missing mappings and requires an explicitly confirmed policy for real inputs; pending EOS/serving/recovery rules are not inferred. Only 11 necessary tests with invented 500-user saved-output examples ran (11/11 PASS); no real bundle or prediction was processed. This is a separate stacked Draft proposal, not acceptance of current native receipt schemas or permission to launch inference/score.

## Official original-asset preparation/validation (30 November follow-up)

[`official_inputs.py`](official_inputs.py) and [`test_official_inputs.py`](test_official_inputs.py) prepare/validate the separately versioned **outcome-free official input schema**, using sealed baseline user/CBF candidate order and reviewed historical features/Control. See the [shareable summary and private handoff](../../../docs/final-official-input-preparation-2026-11-30.md) for schema and inventory pin. The private bundle is not in Git or transferred with this code; aliases remain `pending_not_assigned`. The module is not an inference launcher, and the real schema must **not** be passed through/bypass the synthetic-only guards described below. Existing 8/8 adapter test evidence is reused after publication source-parity checks; no inputs, tests, models or scoring are rerun for this delivery.

**29 November 2026. Synthetic input/validation engineering; no model, labels, relevance scoring, official-user bundle or baseline rerun.** This module is separate from Chen's code. Candidate/alias policies are invented examples, not accepted Final retrieval or alias selection. EOS, native completion, recovery, operational-failure serving policy and final model remain joint decisions.

## Source review pins

- PR #35's pre-fixture review head: `6806df6c58ed96130516f63bcc7cf7f5f28d9d37`. The fixture delivery revision is identified by the follow-up commit/PR comment, not this historical review pin.
- Latest issue reply inspected: [Chen's comment 7255221222](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/35#issuecomment-7255221222), updated **2026-11-29T11:35:58Z**. Review and inline-comment endpoints were empty at review.
- PR #34 head reviewed and rechecked for delivery: **`159bffa8304ae572b915ee65bde44ba763a1d155`**, base `8658e30e887c25e2a33ad3a989cf468988de4f0b`. Inspected `final/inference/core.py`, `executor.py`, `smoke.py`, README and pipeline tests as Git objects. No changes to Chen's branch/code. Head documents fixes at `e488298` and requires latest offline-suite/MLX-smoke re-verification; the comment's earlier `656aca2` smoke is not evidence of this latest source.
- Reused source: `hw2/ranking/scoring.py`, `hw2/inference/output_validation.py`, and `hw2._yuqi_interfaces` → preserved `feature_interface_v2`/`feature_manifest` arithmetic. Actual raw source hashes and reviewed feature policy are emitted in `source-pins.json`. Imported historical modules contain dataset helpers, but only in-memory arithmetic is called; no dataset-loading call or model-backend import.

## What the generator constructs

Five invented selected users, 50 invented eligible assets, **250 ordered candidate/feature rows**. Two extra invented historical buying users demonstrate that popularity is not computed over selected users alone. Explicit synthetic retained-event identities distinguish repeated purchases; these are already-retained examples, not a real raw-transaction deduplication/initial-position pipeline. Asset categories and event dates are strictly pre-cutoff. The eligible universe is stipulated synthetically: no real metadata/price eligibility or CBF retrieval claim.

- `fixture.json`: `fkn-final-synthetic-three-feature-v1`, synthetic marker, exact review pins, fixture-only policy, in-memory historical evidence and five ordered user entries.
- Each user: ordered Top50 IDs; aligned `feature_rows`; `feature_as_of`; ordered asset/alias bijection and digest; alias-presented feature rows; **full 50-asset deterministic Control permutation** and its Top10 prefix.
- `attempts.json`: five **fabricated** cases, one/user: valid, malformed JSON, ten duplicate aliases, out-of-pool alias, and explicit operational failure with otherwise valid text. No live generation or measured timings are fabricated.
- `source-pins.json` and `SHA256SUMS`: source/feature-policy record and complete three-payload byte inventory. Inventory excludes itself; agree an independent checksum channel before exchanging generated bundles.

Feature definitions are **reused directly**, not renamed into two features: exact uncapped `prior_asset_buys`; category affinity with all retained eligible Buy rows in denominator (unknown categories/repeats included); distinct buyers across all historical users divided by the fixed pool maximum. Missing category affinity is zero. Ratios round once to six decimals, half-even, using the existing rational quantizer. Control uses existing `min(buys,3)/3 + affinity + popularity` exact-integer arithmetic, with original-position ties. A hand-calculated test checks 4/6 → 0.666667, 1/6 → 0.166667, unknown-category zero and distinct-buyer normalization.

Synthetic candidate order is literal invented-ID rotations, **not a proposed retriever**. Synthetic aliases use a cyclic C01..C50 bijection, **not the Final alias policy**. Aliasing never moves feature rows. Mapping SHA-256 covers canonical JSON of the ordered `{asset_id,alias}` list: sorted keys, compact UTF-8, finite numbers, one LF. All 50 forward/inverse round-trips are checked for each user. This fixture recipe does not replace HW3's mapping hash or an official protocol hash.

## Initial delivery: generator and invented examples only

**No ignored bundle is uploaded.** A private channel has not been agreed. Chen can inspect the invented examples in `make_fixture()`/`test_fixture.py` and generate a fresh local bundle from this revision. No real users/assets, predictions, labels, model outputs, credentials or private runtime files are included.

Run from repository root using existing Python 3.10+; no dependencies installed. These are instructions for the recipient, not tests/models rerun for publication:

```powershell
python -B -m unittest individual.xiayuqi.final_integration.test_fixture -v
python -B -m individual.xiayuqi.final_integration.fixture make --output-dir outputs/final-three-feature-synthetic-NEW
# Use the actual inventory_sha256 printed by make; do not type the placeholder literally:
python -B -m individual.xiayuqi.final_integration.fixture validate --bundle-dir outputs/final-three-feature-synthetic-NEW --inventory-sha256 <actual-inventory-sha256>
```

`make` refuses existing destinations and requires an ignored/untracked `outputs/` child. `validate` verifies inventory and all three payload byte hashes before cutoff/lineage, uniqueness/order, exact feature arithmetic/alignment/precision, alias parity/bijection/digest, full Control order and attempt bindings. Duplicate JSON keys and nonfinite constants are rejected. It prints synthetic validation outcomes, **not relevance metrics**. It never scans `data/`, baseline outputs or official users. Do not invoke `final.inference.smoke`, a teacher evaluator or a model backend to use this validator.

The previously generated fixture canonical/file SHA-256 was `53fbab479aa3a81888b755d5e177e720ba1ae18bd739e5f370442a6097a3a9e6`; source bytes contribute separately to the inventory, so each new bundle must use its own printed inventory hash. The prior local bundle is not delivered and must not be presumed present on Chen's machine.

## Outcome semantics — narrowly scoped

| Fabricated observation | Validator result |
| --- | --- |
| `returned`, strict array of ten unique presented aliases | Decode once to original synthetic assets; no fallback. |
| `returned`, malformed JSON / duplicate / out-of-pool / wrong shape | Explicit **fixture-only** Control Top10 fallback in original asset space; no repair/retry or second inverse mapping. |
| `operational_failure`, even with valid-looking partial text | No decode/served ranking/automatic fallback; Control only in `control_available`, `policy_pending=true`. |
| `truncated`, EOS-only flag or unreviewed native status | Reject as requiring an agreed native adapter; do not infer EOS/recovery policy. |

This is contract validation, not worker lifecycle testing. An operational record cannot become a success merely because it contains valid text. The operational serving choice remains unresolved, consistent with #34 stopping such runs without a prediction CSV. The fixture's invalid-returned fallback does not settle Final completion, retry or recovery policy.

## Differences from PR #34 at the pinned head

| Interface | PR #34 prototype | Fixture / question |
| --- | --- | --- |
| Candidate sample | 15 invented IDs, minimum ten; optional display diagnostic | Exactly 50 ordered invented assets; Final generator/count/order pending. |
| Features | Exact keys `candidate_id,as_of,affinity,popularity`; no prior count or required quantization | Three reviewed names, `feature_as_of` plus lineage. Do not drop `prior_asset_buys` or presume identical affinity provenance. **Not drop-in Request input.** |
| Cutoff | Sample 2026-11-01; latest head checks `as_of < cutoff` | Synthetic 2021-09-01 exclusive cutoff; metadata/events/feature availability checked. |
| Control | Explicit full fallback permutation, toy default reverse order | Full three-feature deterministic Control order, not candidate-first-ten/reverse order. |
| IDs | Presented IDs serialized directly; no original/alias mapping | Explicit verifiable bijection; valid outputs decode once. Final original-ISIN conversion and method label pending. |
| Completion/error | `complete is True`/EOS; supervisor failure stops without fallback/CSV | No EOS implementation; explicit returned/error fixture statuses, operational failure unserved pending policy. |
| Reliability | Latest startup/cutoff/raw-source fixes require retest | Only interface tests here; Chen must rerun latest offline suite and one small permitted synthetic MLX check with source/environment receipts. |

## Reused test evidence and publication check

Prior CPython **3.13.14**, native Windows, `-B`: **13/13 synthetic tests PASS** in **0.512 s**, plus generator and pinned CLI validation PASS (5 routes, 250 aligned rows/round-trips, 1 valid, 3 invalid-returned Control fallbacks, 1 unserved operational failure). An earlier diagnostic-precedence mismatch was fixed before that final passing run; no validation rule was relaxed.

Before delivery, the 10 recorded tested source files—including fixture, tests, reused arithmetic/parser and transitive local helpers—were compared to the saved source pins and publication worktree. **All 10 matched raw bytes exactly**, with the package initializer also unchanged. Python remains 3.13.14. No source/revision difference requires another execution, so the existing evidence is reused; no tests, generator, models, baseline or relevance scoring were rerun for this publication. Documentation-only edits do not change that result.

## Confirmation needed

Confirm or propose three-feature schema, candidate/information scope, mapping recipe/policy, Control/method label, EOS/native completion, operational-failure, recovery and fallback policies; evidence sidecars/private channel; and latest-head retest receipts. Give interface acceptance and complete-results delivery date/time/time zone. Chen reports **15 December 2026** in the linked comment; request the **written extension announcement, exact deadline time/time zone and submission/defence scope**, without assuming the package's old 18:00 MSK time carries over.

This fixture is ready for **synthetic interface review only**, not directly compatible with #34's current two-feature schema and not authorization for real experiments, full-cohort inference or final-method selection.
