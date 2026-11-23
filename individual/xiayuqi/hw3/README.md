# Independent HW3 input validation (Yuqi)

This directory is separate from Chen's PR #16 builder and the frozen HW2 sources.
It builds **historical inputs only** and compares exact ordered payloads. It does
not evaluate labels, generate baseline results, run models or authorize inference.
See [measured report](../../../docs/session3-independent-validation.md).

## Tools

- `independent_builder.py`: independent temporal eligibility, deterministic
  selection, Decimal features, canonical fingerprints and strict comparator.
  Reuses only unchanged teacher CBF retrieval helpers. `build` requires a fresh
  seed-0 process and optionally the exact expected ordered users.
- `validate_builders.py`: source-pinned PR #15 + PR #16 integration driver. Builds
  March100/April300 in both implementations, requires pinned selected users, and
  fails on within-runtime pool/feature disagreement. Writes no real data outside
  a fresh Git-ignored directory inside this worktree.
- `compare_environments.py`: compares saved complete run envelopes, verifies
  input/source/file hashes and exact ordered pools/features, preserves mismatches.
- `diagnose_summation.py`: diagnostic-only counterfactual function copies for
  explaining runtime set-order/summation behavior. Never writes replacement pools.
- `test_*.py`: synthetic policy, strict comparison and pinned PR #16 integration.

## Reproduce

Prepare isolated clean checkouts at PR #15 `dbc45b0` and PR #16 `ef63dd5`; keep
this branch at its exact reviewed revision. Use the four byte-identical CSVs and
original ignored `selections.json` from the PR #15 audit. All commands below use
fresh outputs; the tools refuse overwrites. `$P310` and `$P313` are **exactly**
3.10.11 and 3.13.14 executables, not generic major/minor aliases.

```powershell
$env:PYTHONHASHSEED='0'
$env:HW3_REFERENCE_ROOT='PATH/TO/PR16-CHECKOUT'
& $P310 -B -m unittest discover -s individual/xiayuqi/hw3 -p 'test_*.py' -v
& $P313 -B -m unittest discover -s individual/xiayuqi/hw3 -p 'test_*.py' -v

$common = @('--reference-root', $env:HW3_REFERENCE_ROOT,
  '--audit-root', 'PATH/TO/PR15-CHECKOUT', '--data-dir', 'PATH/TO/data',
  '--selected-lists', 'PATH/TO/PRIVATE/selections.json',
  '--selected-lists-sha256', 'c6fa0038734963832fece14d122fef9a170442c2161e98494362c3cf062c2aa1')
& $P310 -B individual/xiayuqi/hw3/validate_builders.py @common --output-dir outputs/repro310
& $P313 -B individual/xiayuqi/hw3/validate_builders.py @common --output-dir outputs/repro313
```

In each pinned reference checkout, run its unmodified suite too:
`python -B -m unittest discover -s hw3/tests -v`, with seed 0 and the intended
interpreter. PR #14 is a different checkout at `9674fde`; do not overlay it onto
PR #16 or import from the wrong branch.

Communicate/verify each new `summary.json` SHA-256 independently, then compare:

```powershell
& $P313 -B individual/xiayuqi/hw3/compare_environments.py --left-run outputs/repro310 --right-run outputs/repro313 --left-summary-sha256 '<exact-left-summary-sha256>' --right-summary-sha256 '<exact-right-summary-sha256>' --output-dir outputs/repro-comparison --aggregate-json docs/repro-runtime-parity.json
& $P313 -B individual/xiayuqi/hw3/diagnose_summation.py --left-run outputs/repro310 --right-run outputs/repro313 --data-dir 'PATH/TO/data' --aggregate-json docs/repro-numerical-diagnosis.json
```

Comparison exit **1** is expected for the measured runtime mismatch; it must not
be treated as a successful parity check. Exit **2** means invalid/missing pins or
artifacts. A new run may have different *summary* hashes if source line endings or
source-tool versions differ; report the difference and establish explicit pins
before comparison. Never replace hashes inside an existing artifact.

## Private artifact contract

Each run produces:

- `independent-{march,april}.json`: protocol selection/universe/source pins,
  exact 50-row entries, private retrieval binary64 hex and token iteration.
- `reference-{march,april}/`: unchanged PR #16 sealed protocol/manifest/contexts/
  provenance files. These are original reference outputs, not retagged HW2 files.
- `fingerprints-*.json` and `reference-fingerprints-*.json`: per-user hashes for
  ordered pools, pool membership, serialized features, plus cohort hashes for
  users, universe, pools and complete entries. Real user IDs occur here: **private**.
- `differences-*.json`: private same-runtime first differences if any.
- `summary.json`: runtime/compiler/OS/hash algorithm, code/data/selection pins,
  whole independent-bundle checksums, aggregate parity and cohort fingerprints.

The cross-environment private `comparison.json` contains first differing candidate
position, original left/right entries and per-user hashes. Only sanitized report/
aggregate JSON and synthetic fixtures belong in Git. The published aggregate
includes no user/asset identifiers or user-level fingerprints.

Canonical bytes = sorted-key compact UTF-8 JSON, no NaN, one LF. Cohort ordered-pool
hash covers the ordered array of `{user_id, candidate_ids}`; serialized-feature
hash covers full ordered user entries. These equal PR #16's existing payload hash
recipe. Per-user hash keys are distinct: set equality never substitutes for order.
The independent metadata schema is not a production alias-runner manifest and
must not bypass HW2 loaders or be substituted for Chen's validated input schema.

For Mac, use the same complete envelope and known summary checksums. Source-byte
hash mismatches (including CRLF/LF) are preflight mismatches, not grounds to weaken
the comparator. Cross-platform parity remains pending until actual Mac artifacts
arrive; see the report's exact required private handoff.

`PYTHONHASHSEED=0` is the interpreter setting; selection seed **42** is the cohort
SHA-256 prefix; proposed A1 seed **3101** is a later alias permutation and is not
used by these builders. CPython **3.10.11** is recommended for joint confirmation
as the input authority, contingent on the Mac comparison, not frozen by this audit.

The independent runner's inside-worktree/Git-ignored output requirement is stricter
than PR #16's inherited policy, which intentionally permits explicit external
destinations. The existing external-path synthetic test confirms that allowance;
missing Git-ignore coverage outside a repository is not by itself a PR #16 defect.
For this task, continue keeping all actual handoff files under ignored `outputs/`.
