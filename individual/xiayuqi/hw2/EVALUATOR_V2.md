# Explicit-path saved-run evaluator v2

This is an evaluator-side interface improvement developed against synthetic
fixtures only. No model, new real-cohort metrics, input freeze, or existing
results file was executed/rewritten. It does not invent a reader for missing
Mac handoff formats. See `CHEN_EVALUATION_HANDOFF.md` for the concise checklist.

## Supported input interface and command

Use genuine matching data and Starter output directories, not a report of their
hashes. Launch a fresh interpreter with `PYTHONHASHSEED=0` so independent historical
CBF regeneration can match the frozen input order. The evaluator never sets a
seed inside an already-running process to pretend a seeded start.

```powershell
$env:PYTHONHASHSEED = "0"
python -B individual/xiayuqi/hw2/evaluate_runs.py --data-dir <matching-data-directory> --baseline-run <four-baseline-run> --control-run <control-Starter-run> --llm-run <LLM-Starter-run> --feature-manifest <same-frozen-feature-manifest> --feature-manifest-sha256 <its-recorded-real-sha256> --output-dir individual/xiayuqi/hw2/local/<fresh-evaluation-directory>
```

`--data-dir` and `--baseline-run` are required. `--control-run` and `--llm-run`
remain optional; an omitted method is not run, not a zero score. Every supplied
custom run requires the same pinned feature manifest; its actual recorded raw
SHA-256 must also appear as `manifest_sha256` in both custom-run metadata files.
The manifest may have legacy wire schema 1 or additive-v2 policy metadata; user
order, fixed candidate order, exact four fields and six-decimal values are checked.
No feature values are rebuilt from labels.

Each run must have Starter `protocol.json`, `contexts.jsonl`, `predictions.csv`,
`per_user.csv`, and nested `metrics.json`. Custom runs retain all four supplied
baselines plus `custom`; their baseline predictions must exactly equal the
reference run. New Mac-native `run_manifest.json`, flat metrics or `per_user.json`,
sealed response files, raw streams and journals are **not automatically mapped**
to this schema. A documented mapping/sample is needed before supporting them.

Both custom runs need `evaluation-run.json` and `evaluation-events.jsonl`.
File presence, full genuine local protocol equality, ordered contexts/predictions,
manifest binding, events/fallbacks, and timing evidence are preflighted for every
supplied run before any evaluation-label scan. No incompatible run is silently
skipped and no user is removed.

These supported scoring/accounting artifacts are sufficient for the evaluator;
independent raw-output or native journal-chain replay is **not a prerequisite**.
Raw model text/streams, native event bodies, sealed inventories and worker-session
records are requested only for those optional stronger verification claims.
Likewise, timings may remain not measured without blocking nDCG/pairing. If all
matching private inputs have been directly validated, a separate public digest
report is not an additional scoring file gate; it is useful for cross-platform
handoff when input identity is established through digest exchange.

The four source CSV byte hashes must match the baseline exactly; a semantically
equivalent LF/CRLF conversion still fails this byte-provenance check. Configure
the correct matching source directory instead of editing or normalizing hashes.
The source files and input artifacts are checked again before reporting results.

## Output, pairing and privacy

Outputs go to a fresh directory; the default is `local/evaluation-v2` under this
individual folder. In-repository output must be in a Git-ignored directory. No
existing output directory or historical `EVALUATION_RESULTS.md` is overwritten.

- `summary.json` and `SUMMARY.md`: shareable aggregate-only results, input checksums,
  two nDCG means, event accounting, phase timings and paired comparisons. No user
  IDs, input paths, arbitrary timing descriptions or private evidence pointers.
- `paired-per-user.jsonl`: **private**, one row per pair/user with user ID,
  nonempty-truth flag, the two nDCGs, full-precision difference and classification.
- `execution-private.json`: **private**, actual CLI/path provenance.

With all six methods available there are **15 unordered pairs**, each reported
in the direction of the later method minus earlier comparator in this order:
Popularity, CBF, Latest buy, Latest buy or sell, Deterministic control, LLM.
Thus the primary comparison is **LLM minus Deterministic control**.

For each pair, report mean difference and wins/ties/losses separately for:

1. All selected users, retaining empty truth with nDCG zero and all fallbacks.
2. Only the same cohort's nonempty-truth users, with their actual count.

Scores and deltas are independently recomputed from saved predictions and verified
eligible future purchases. Classification uses fixed absolute tie tolerance
`1e-12`; mean differences remain full precision and are not rounded to ties.
If a subgroup is empty, its mean is null/n/a and count zero, not an invented zero
effect. Missing/reordered users, extra users and nonzero empty-truth scores reject
pairing. If a custom method is missing, only available pairs are calculated and
the absent pair results are not fabricated.

## Explicit LLM accounting, not inferred from totals

Legacy event schema 1 is retained for old direct validation/control artifacts.
Its `failed`, `repaired` and `fallback` flags cannot prove original raw validity
or exact parsing operations. Those richer counts remain **unknown** for v1.

The new six-method CLI requires `event_schema_version: 2` in the LLM run's
`evaluation-run.json`, alongside genuine `protocol_hash` and `manifest_sha256`.
This is the evaluator's documented normalized interface, **not a claim that the
unavailable native MLX records already use these field names**.

Each ordered event row has:

| Field | Exact meaning |
| --- | --- |
| `user_id`, `protocol_hash` | Same complete local cohort and protocol, in order |
| `raw_output_valid` | Boolean: original text was native JSON with ten unique in-pool string IDs without extraction |
| `parsed_output_valid` | Boolean: original response passed the ten-ID contract after allowed syntax extraction, before fallback |
| `parsing_operations` | List of applied non-native operations: `markdown_fence_extraction`, `json_array_extraction`; no duplicates |
| `repaired` | Boolean equal to whether that list is nonempty; identifies parsing extraction, not ID-list editing |
| `failed` | Boolean: response/call remained unusable after allowed parsing; not true merely because a fence was extracted |
| `fallback` | Null for a usable original output; otherwise `deterministic_control` or `cbf` |

Ordinary JSON decoding is implicit, not an extraction/repair operation. Accepted
fence extraction can have raw-valid=false, parsed-valid=true, repaired=true and
failed=false. Raw native validity implies parsed validity and no extraction.
For a complete scored v2 run, failure requires an explicit fallback; unusable
outputs cannot be hidden behind an unlogged valid final ranking. Actual fallback
predictions must exactly match their indicated saved source. Deterministic
fallback requires the control run. Every Starter `custom_failures` user must be
recorded as failed with CBF fallback, but an empty Starter failure list does not
imply zero upstream adapter/model failures.

Aggregate counts distinguish native-valid outputs, outputs valid after allowed
parsing, parsing-operation cases/total/by-kind, failures, repairs, CBF fallbacks
and deterministic fallbacks. Counts can overlap; they are not mutually exclusive.
All users stay in primary scoring. Taking the first ten, filling a list, retries,
resumes or other semantic repairs are not silently accepted as parsing operations.

The evaluator checks explicit v2 labels for consistency and against the final
fallback predictions. **It does not independently replay unknown native raw-token
streams or verify the sealed native journal chain.** Source classifications need
documented producer provenance; aggregate claims such as 77/23 do not create
per-user flags. Unsupported native fields block a requested native import, not
scoring with the already-documented normalized artifacts. Optional independent
raw/journal replay must not be made a scoring prerequisite.

## Inference timing and scoring timing are separate

`timing_schema_version: 2` enables `timings`, with only explicit `inference` and
`scoring` keys. Either phase may be omitted and reported not measured. Each phase:

```json
{
  "seconds": 12.0,
  "scope": "method_specific",
  "method": "custom",
  "evidence_file": "timing-source.json",
  "evidence_sha256": "<actual 64-character lowercase file hash>",
  "seconds_json_pointer": "/generation",
  "measurement_description": "Describe the actual clock window, load/cache and included work"
}
```

This is a **synthetic format example**, not a known Mac `run.json` field. Scope
must be `whole_run` or `method_specific`; the latter requires a matching method
name (`custom` or one of the four official names). Evidence must be a JSON file
inside the run directory, with verified SHA-256 and an explicit RFC6901-style
pointer to the matching numeric seconds. Arbitrary source-field names and elapsed
interval derivations are not guessed. The measurement description must state
the actual time window, including model loading/caching when relevant. The code
validates the file/value linkage, not the completeness of an external clock.

Legacy `whole_run_elapsed_seconds` / `method_elapsed_seconds` remain supported as
**phase-unclassified** values. They are never automatically called inference or
scoring time. Response evaluation time is not end-to-end LLM time. Repeated shared
whole-run values on baseline rows must not be summed.

`--baseline-timing` is optional, never defaulted to another machine's Windows
record. It accepts the documented old `run-summary.json` baseline block with
protocol/returncode/output-path checks or protocol-bound normalized timing metadata.
Legacy relocated absolute paths cannot be silently rewritten; provide explicit
phase evidence from the actual run if normalization is needed.

## Development evidence and limits

Executed only synthetic tests:

```powershell
python -B -m unittest discover -s individual/xiayuqi/hw2 -p "test_evaluat*.py" -v
```

**38 tests passed in 3.917 seconds** (18 retained evaluator tests + 20 new handoff
tests). They include all 15 pairs and both denominators, direction/tie tolerance,
empty subgroup handling, explicit paths in a fresh seed-0 CLI, 100 invented users,
original-output/parsing/failure/fallback separation, timing hashes/pointers/scopes,
cross-run baseline drift, protocol/source/manifest mismatch, rejection before label
scan, source/timing-evidence mutation rejection, private output and no overwrite. A Windows GBK
console failure found by the CLI test was fixed by using ASCII report separators.

The missing real handoff was not synthesized. Neither the existing measured
baseline tables nor original protocols/manifests were modified, and no real
cohort nDCG was calculated. Publication review retained the exact evaluator code
and tests that passed these 38 tests; only documentation was clarified, so the
suite was not repeated for publication. Publishing these five files and updating
own PR #9 is separate from the synthetic validation stage; no teammate PR is
modified or merged.
