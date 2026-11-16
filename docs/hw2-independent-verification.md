# Session 2 technical wrap-up: independent Windows verification

Date: 16 November 2026. Contribution: **Xia Yuqi** — reusable historical
feature/prompt interface, independent saved-run evaluator, team entry points,
synthetic parity tests and recipient-side verification of the frozen experiment.

## Completed scope

Independent Windows six-method scoring is **complete**. The existing evaluator
was invoked through `python -B -m hw2.evaluation.evaluate_runs`, using the
handed-off **matching Mac CSV bytes, original frozen manifest, ordered contexts,
saved baseline/Control/LLM runs and supported accounting sidecars**. Evaluation
used a fresh **CPython 3.10.11** process with `PYTHONHASHSEED=0`, matching the
producer's Python version. Windows data and previous local results were preserved.

This is a new verification record alongside [Chen's original publication](hw2-results/README.md),
not a replacement for its historical measurements. No inference, tuning,
prediction editing, feature migration, protocol/hash substitution or frozen-source
replacement occurred.

## Handoff integrity and provenance

The private repository's
[evaluation-handoff release](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/releases/tag/hw2-private-eval-handoff-2026-11-16-v1)
supplied the scoring bundle. The downloaded ZIP matched its expected SHA-256
before extraction:

```text
49553fcc05b64320bdb98d15367e77bd58168550d95566d0b3c73ea5a20ed7bb
```

Safe extraction checked member paths, types, collisions, sizes and CRC. All 59
files were accounted for: 57 inventory payloads plus the inventory and checksum
file. All 58 checksum-list entries verified, with the checksum file separately
bound by the release and archive hashes. The 13 supplied source/document snapshots
matched committed Git blobs at `55f3085f1f4fb833ece6d47317dfa476e6e4706b`.
Existing Windows source-line-ending differences were checked and left unchanged.

The four supplied CSVs matched the genuine Mac protocol's source hashes. Full
protocols and saved context bytes agreed across all three runs. The original
manifest and saved LLM scoring files matched the published provenance pins.
Recipient validation checked all 100 ordered users/pools, the same serialized
feature contract, unchanged supplied baseline predictions, final-list validity,
fallback equality and score consistency. The bundle's payload hashes remained
unchanged after evaluation.

## Aggregate results — exact publication match

All methods retain 100 users: **11 nonempty-truth and 89 empty-truth users**.
Both means below exactly match [the published full-precision results](hw2-results/results.json).

| Method | Mean nDCG@10, all 100 | Mean nDCG@10, nonempty 11 | Difference from publication, both means |
| --- | ---: | ---: | ---: |
| Popularity | 0.028590012799467636 | 0.25990920726788763 | 0 |
| CBF | 0.02010001173607857 | 0.18272737941889608 | 0 |
| Latest Buy | 0.027722649787649066 | 0.2520240889786279 | 0 |
| Latest Buy or Sell | 0.02710704869390403 | 0.24642771539912756 | 0 |
| Deterministic Control | 0.026481063267163697 | 0.24073693879239724 | 0 |
| LLM plus deterministic fallback | 0.01577773673413476 | 0.14343397031031602 | 0 |

The published primary comparison is **LLM plus fallback minus Control**:

| Cohort | Mean paired difference | Wins | Ties | Losses | Difference from published mean |
| --- | ---: | ---: | ---: | ---: | ---: |
| All 100 | -0.010703326533028934 | 1 | 97 | 2 | 0 |
| Nonempty 11 | -0.09730296848208121 | 1 | 8 | 2 | 0 |

The win/tie/loss counts also match exactly. All 15 method-pair groups, for both
denominators, matched the producer's handed-off saved evaluation. All 600
independently recomputed method-user scores matched the supplied Starter scores
with maximum absolute difference **0**. These findings reproduce the published
negative point estimate; they are not a new model experiment.

## Accounting and verification boundary

Hash-bound normalized accounting records **77 original/parsed-valid outputs**
and **23 failures using deterministic fallback**, with zero extraction operations,
repairs or CBF fallbacks. All users remain in scoring. The 23 fallback rankings
were checked for exact equality with their corresponding saved Control rankings.
The documented native-to-v2 mapping was checked for order, identities, parser
pin, source references and normalized-field consistency.

**Raw model outputs were not independently replayed.** Raw strings/spools and
native journal bodies were not delivered; their absence does not block scoring
the supported saved predictions. Native internal event-body digests and complete
file checksums have different domains. Supplied internal digests cannot be
recomputed without those excluded bodies, so this verification does not claim
native hash-chain replay or independently re-derived raw-validity labels.

**Bootstrap confidence intervals were not recomputed.** The original intervals
remain Chen's published measurements. **Automated scoring and tests do not
establish Xia Yuqi's personal arithmetic verification**; that remains a separate
student responsibility.

## Reproducibility finding: Python version matters

The first recipient attempt used CPython **3.13.14**. Its historical regeneration
differed in candidate order for **5 users / 18 positions**, with **no pool-membership
or other context differences**. The unchanged evaluator rejected the run before
label scanning/scoring. The supplied manifest matched the supplied saved pools
for all 100 users.

Using CPython **3.10.11**, matching the producer version, reproduced all 100
ordered pools and completed the unchanged evaluator's validation and scoring.
No source, prediction, data, protocol, hash or validation gate was changed.
This is a **runtime-dependent candidate-order reproducibility finding**, not a
model failure or a failed LLM output. A seed alone is not a cross-version
reproduction guarantee; preserve the runtime version alongside source/input pins.

## Observed recipient timings

| Operation | Seconds |
| --- | ---: |
| Authenticated asset download | 4.2736679 |
| ZIP hash verification and safe extraction | 5.9574366 |
| Inventory/source/published-pin verification | 4.5674305 |
| Successful accounting-mapping verification | 1.0657407 |
| Rejected Python 3.13 evaluator process | 3.3211683 |
| Successful Python 3.10.11 evaluator process | 5.8575536 |
| Evaluator internal validation/scoring elapsed | 5.505459299994982 |

These are recipient validation/scoring durations, not new inference timings or
isolated per-method runtimes. Missing normalized phase timers remain not measured;
the original Control whole-run value retains its legacy phase-unclassified scope.

## Team interface and retained test evidence

- [`hw2.ranking.features`](../hw2/ranking/README.md) exposes the original
  historical builder, serialized-row/prompt consumers and ordered digest API.
- [`hw2.evaluation.evaluate_runs`](../hw2/evaluation/README.md) exposes the
  original saved-run evaluation, pairing, validation and accounting API.
- Both use direct function aliases through a shared import bridge. Individual
  implementations remain runtime dependencies, preserving original entry points,
  signatures, serialization, errors, default paths and private-output guards.
  Frozen control/inference sources and builder pins remain unchanged.

Retained synthetic validation: **9 entry-point tests passed in 16.927 seconds**.
They compare original scripts, module CLIs and direct-script CLIs, feature/digest
bytes, six-method aggregates and private pair rows, accounting, error handling,
seed requirements, ignored-path rejection and no overwrite. The four Python
code/test files were hash-checked against the validated versions and are unchanged;
the publication adds documentation only, so passing tests were not repeated.

A wider Windows discovery passed 26 existing tests but could not import three
existing POSIX-dependent inference test modules requiring `fcntl` or `resource`.
It is not represented as a fully passing cross-platform inference suite.

## Publication privacy scope

This manually authored summary contains aggregate results and reproducibility
metadata only. It includes no customer/asset identifiers, per-user scores or
pairings, prediction lists, rendered prompts, raw responses, private filesystem
paths, environment/session dumps or credentials. Private reports were not copied
into Git. Historical publication files, original individual records, frozen
artifacts and matching data remain unchanged.
