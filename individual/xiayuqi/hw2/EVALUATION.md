# Saved-run evaluation contract

The current explicit-path evaluator and normalized event/timing v2 contracts are
documented in [EVALUATOR_V2.md](EVALUATOR_V2.md). The concise private handoff list
is [CHEN_EVALUATION_HANDOFF.md](CHEN_EVALUATION_HANDOFF.md). Historical results
below remain the previously executed measurements; this development step ran
synthetic tests only and did not update those scores.

## Run now

From this worktree's repository root:

```powershell
python -m unittest discover -s individual/xiayuqi/hw2 -p "test_*.py" -v
$env:PYTHONHASHSEED = "0"
python individual/xiayuqi/hw2/evaluate_runs.py --data-dir <matching-data> --baseline-run <baseline-run> --output-dir individual/xiayuqi/hw2/local/<fresh-evaluation>
```

The historical local baseline was `individual/xiayuqi/hw2/local/baseline/`.
Data and baseline paths are now explicit. It writes shareable `summary.json` and
`SUMMARY.md` plus private `paired-per-user.jsonl` and `execution-private.json` in
a fresh ignored output directory. Existing measured results are not overwritten.
It does not run recommendation generation or modify source runs. Evaluation-only
time is separate from inference/scoring source timers. `--baseline-timing` is
optional and never silently defaults to the old Windows `run-summary.json`;
supplied legacy records are protocol/path checked and remain phase-unclassified.

### Executed verification

On 13 November 2026 with Python 3.13.14, all 28 individual tests passed in
0.552 seconds (18 evaluator tests plus 10 existing coverage tests). The evaluator
completed successfully in 6.719600 seconds of evaluation-only wall time. It read
the existing four-baseline outputs, independently reproduced their scores, and
reported control and LLM as not run. No recommendation run or candidate tuning
was performed in this evaluation step. See `EVALUATION_RESULTS.md` for the table
and `evaluation-summary.json` for full-precision values. The earlier baseline
execution's 7.495418-second time is labeled whole-run, not per-method.

Before packaging the draft PR, the branch fast-forwarded to current main and
all 28 tests passed again in 0.602 seconds. Review also fixed test setup to create
the ignored `local/` directory when absent, so synthetic run-validation tests can
start in a fresh checkout once the PR #7 Starter dependency is available. This
rerun does not replace or relabel the earlier experiment timing records.

## Later separate runs

```powershell
$env:PYTHONHASHSEED = "0"
python individual/xiayuqi/hw2/evaluate_runs.py --data-dir <matching-data> --baseline-run <baseline-run> --control-run <control-run> --llm-run <LLM-Starter-run> --feature-manifest <same-frozen-manifest> --feature-manifest-sha256 <recorded-real-hash> --output-dir individual/xiayuqi/hw2/local/<fresh-evaluation>
```

Omit either optional flag while that method has not run; its row stays **not run**.
If a run is explicitly supplied, missing/incompatible artifacts fail validation
rather than being disguised as an executed method or silently ignored.

Each separate custom run must contain the unchanged Starter's five files:
`protocol.json`, `contexts.jsonl`, `predictions.csv`, `per_user.csv`, and
`metrics.json`. It must retain all four supplied baselines plus the `custom`
method. Use separate Starter invocations for control and LLM; the Starter does
not accept `--plugin` and `--responses` together.

Two additional student-authored log files belong inside that run's ignored local
directory. These logs must describe actual execution; do not generate them as a
claim that inference happened when it did not.

### Legacy `evaluation-run.json` / event schema 1

The following retained schema is supported for old direct validation and control
runs. It is insufficient for the new CLI's richer LLM raw-validity accounting.
Use documented event schema 2 and optional phase-timing schema 2 in
`EVALUATOR_V2.md` for a six-method handoff; no native journal fields are guessed.

```json
{
  "protocol_hash": "<complete 64-character protocol hash>",
  "whole_run_elapsed_seconds": 12.34
}
```

The timing field is optional if not measured. If custom-method-specific timing
was genuinely measured, add `"method_elapsed_seconds": {"custom": 10.0}`.
That value takes precedence for the custom row and is labeled method-specific.
Only finite nonnegative numbers are accepted. Scope the whole-run measurement
to include the inference/adapter work being claimed; a response-scoring-only
timer is not end-to-end LLM recommendation runtime. The evaluator can validate
record consistency but cannot prove the completeness of an externally supplied
timer or log.

### `evaluation-events.jsonl`

Exactly one row per user in the original protocol order, including all empty-truth
users and all users whose first attempt failed:

```json
{"user_id":"<local user ID>","protocol_hash":"<complete hash>","failed":false,"repaired":false,"fallback":null}
```

- `failed`: an original recommendation attempt failed or needed repair/fallback.
  Count users with failures, not transport retry attempts.
- `repaired`: invalid output was repaired before final scoring.
- `fallback`: `null`, `"cbf"`, or `"deterministic_control"`.
- Repair or fallback requires `failed=true`. Counts overlap and must not be summed
  as mutually exclusive categories.
- Every Starter `custom_failures` user must be logged as failed with CBF fallback.
  Adapter failures/repairs must also be logged even if Starter sees valid output.
- Claimed CBF fallback predictions must equal that user's CBF predictions. Claimed
  deterministic fallback requires `--control-run` and must match its actual custom
  predictions. Detailed aggregate fallback-target counts are retained in JSON.
- Final predictions must always be valid; the evaluator never repairs a list or
  removes a user to make the run pass. A failed method may still have a scored
  output through an explicitly logged valid fallback.

## Validation performed

1. Recompute and check the complete protocol SHA-256, exact 100 unique users in
   the same order, and default cutoff/window/Top-10/repeat/empty-truth conventions.
2. Check the input CSV hashes, reconstruct the historical-only cohort, eligibility,
   contexts and ordered CBF top-50 pools before reading future labels.
3. Compare complete saved historical contexts to that reconstruction. User order,
   candidate order, feature values and missing metadata behavior cannot change.
4. Require exactly ten unique nonempty eligible IDs and ranks 1–10 for every user
   and method. CBF must equal the first ten fixed candidates; custom rankings
   must be subsets of the fixed top-50. Other supplied baselines rank the full
   eligible universe and are not incorrectly restricted to the CBF shortlist.
5. Keep all empty-truth users. Independently recompute every nDCG from frozen
   predictions and eligible future purchases, and compare per-user and aggregate
   files at full precision with a 1e-12 absolute numerical tolerance.
6. Validate explicit failure/fallback/repair logs and runtime scope. Baseline-only
   runs require an empty custom-failure list and valid predictions for all users.

No candidate tuning, model selection, or model inference occurs here. Future
purchases enter only the evaluation-label scan and score calculation. The
previous coverage oracle is not used to generate or improve candidates.

All authored code/tests/documentation and aggregate summaries remain in
`individual/xiayuqi/hw2/`; user-level runs/logs remain in its Git-ignored `local/`.
Instructor files stay unchanged. AI-executed validation is not a claim that Xia
Yuqi has personally verified all results.
