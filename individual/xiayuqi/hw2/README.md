# Xia Yuqi — Session 2 baseline reproduction

## Scope, execution status, and external dependency

**Dependency:** [PR #7 — pinned instructor Starter](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/7)
provides `third_party/teacher_far_trans/`, pinned to instructor revision
`51337032503c56e3a28ef646a24aa016782e1bd3`. This individual contribution does
not commit or duplicate the instructor package. Until PR #7 is merged, a fresh
checkout needs that verified package separately to reproduce these commands.
This dependency does not imply approval or modification of PR #7 or plan PR #6.

**Actually executed:** all four supplied baselines, 58 instructor tests, and the
28 individual coverage/evaluation tests (18 evaluator plus 10 coverage tests).
**Not run:** deterministic control and LLM inference/comparison. The baseline
results are progress evidence, not a completed Homework 2 LLM intervention.

OpenCode performed the execution, source-identity checks, and automated validation.
**Xia Yuqi's personal verification is pending**; the real-user example under
ignored `local/` is prepared for that check but is not evidence that it occurred.
No individual user IDs, user-level predictions, raw prompts/responses, or local
artifacts are included in the committed aggregate summaries.

The workspace was created at `cd448a07bc0b436f37db5af3b462e62651e627a5`, where
the recorded experiments ran. Before packaging, the branch fast-forwarded to
`51e27f057b13ed44d6ef064bf2a3f3cb43ae42e1`; that update only removed the old
project PDF and corrected its README link. Experiment revision records retain
their actual original base rather than being relabeled as a later revision.

For validating the current baselines and future separate control/LLM runs, see
[EVALUATION.md](EVALUATION.md), `evaluate_runs.py`, and `EVALUATION_RESULTS.md`.

For the subsequent fixed-candidate coverage and temporal audit, see
[COVERAGE.md](COVERAGE.md) and `coverage-summary.json`. User-level coverage and
the personal-verification example remain under ignored `local/`.

## Workspace and provenance

- Branch: `feature/xiayuqi-session2-baselines` in a separate worktree.
- Base: latest `origin/main` at setup, `cd448a07bc0b436f37db5af3b462e62651e627a5`.
- Only the instructor package was copied from PR #7 revision
  `77cc771fcfd143f2fad981286cfb870a4b015c0d`; PR #6 and the shared scaffold were not imported.
- Instructor upstream: <https://github.com/dryjins/RecSys-LLMs/tree/51337032503c56e3a28ef646a24aa016782e1bd3/project/far-trans>.
- The five copied upstream files were independently compared to the upstream Git
  blob IDs and match exactly. `UPSTREAM.md` is the PR's provenance note.
- Instructor code remains unchanged under `third_party/teacher_far_trans/`.

## Commands

Run from this worktree's repository root with Python 3.10 or newer:

```powershell
python --version
python individual/xiayuqi/hw2/reproduce.py tests
python individual/xiayuqi/hw2/reproduce.py baseline
```

The wrapper times these actual child commands using `time.perf_counter()` and
uses the current interpreter (`sys.executable`) in place of `python`:

```powershell
python -m unittest discover -s third_party/teacher_far_trans -p "test_*.py" -v
python third_party/teacher_far_trans/starter.py run --data-dir data --output-dir individual/xiayuqi/hw2/local/baseline
```

The baseline stage requires a successful recorded test stage. It refuses to
overwrite an existing baseline output directory. No plugin or response file is
used; all four instructor baselines run with unchanged defaults.

## Output and interpretation

`local/` is ignored by the adjacent `.gitignore`. It contains raw test/run logs
and the five generated baseline files: `protocol.json`, `contexts.jsonl`,
`predictions.csv`, `per_user.csv`, and `metrics.json`. Raw user-level artifacts
are not shareable summaries and must stay local.

`run-summary.json` records aggregate results, exact commands, Python/platform,
elapsed wall time, source hashes, full protocol hash, exclusions, and exit codes.
It excludes user IDs, contexts, and individual predictions. Elapsed baseline
time covers the whole subprocess, not separate method timings.

Teaching defaults: 100 deterministic warm users; history strictly before
2021-06-01; truth from 2021-06-01 inclusive to 2021-07-01 exclusive; repeats
allowed; 50 CBF reranker candidates; empty truth scores zero in the primary
all-user mean. Report the nonempty-truth mean separately. These are not the
final project benchmark settings or evidence of profitability.

These scripts and notes were created with OpenCode assistance. Execution and
source-identity checks by the agent are AI-performed checks, not a claim that
Xia Yuqi has personally verified a user-level result. No LLM experiment is
included in this baseline reproduction.
