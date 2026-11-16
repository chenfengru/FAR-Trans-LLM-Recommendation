# Homework 2 — team implementations and entry points

PRs #9, #10 and #11 are merged. The frozen Mac deterministic-control/Qwen
experiment and its published aggregate evaluation are in
[docs/hw2-results/](../docs/hw2-results/). **Xia Yuqi's independent Windows
six-method scoring is complete** using the handed-off Mac data/frozen inputs and
Python 3.10.11. All six means and published paired statistics match exactly.
See the [sanitized verification summary](../docs/hw2-independent-verification.md)
and the original [handoff checklist](../individual/xiayuqi/hw2/CHEN_EVALUATION_HANDOFF.md).
Raw outputs were not replayed, bootstrap intervals were not recomputed, and
automated checks do not establish personal arithmetic verification.

## Directories

- `ranking/` — Xia Yuqi's reusable historical feature API/CLI plus Chen's deterministic scorer/adapter
- `inference/` — genuine open-weight LLM calls, fixed zero-shot prompt and logged output validation
- `evaluation/` — Xia Yuqi's independent saved-run evaluator: provenance, six-method nDCG, pairing, accounting and timing checks
- `tests/` — new student tests on synthetic inputs and strict time boundaries
- `../third_party/teacher_far_trans/` — untouched, commit-pinned instructor Starter with four official baselines

## Module relationships and compatibility

```text
hw2/ranking/features.py
  -> individual/xiayuqi/hw2/feature_interface_v2.py
     -> feature_manifest.py, feature_prompt.py, audit_coverage.py
hw2/evaluation/evaluate_runs.py
  -> individual/xiayuqi/hw2/evaluate_runs.py
     -> the same feature-contract validation and unchanged instructor helpers
```

The team modules expose direct aliases to the original functions. A small shared
import bridge temporarily resolves their historical flat imports and restores
the search path; it rejects conflicting already-loaded module names. There is
one feature calculation, serialization and evaluation implementation. Original
individual scripts/APIs, default output locations, schemas, errors and guards
remain available. Run commands from the repository root; use explicit paths.
The individual implementation files remain runtime dependencies of these team
entry points; the wrappers are not standalone copies.

```powershell
python -B -m hw2.ranking.features --help
python -B -m hw2.evaluation.evaluate_runs --help
```

Direct script forms (`python -B hw2/ranking/features.py ...` and
`python -B hw2/evaluation/evaluate_runs.py ...`) are also supported. Detailed
arguments and API examples are in the module READMEs.

The historical `prepare_local_manifest.py`, control/plugin/scoring modules,
inference source/configuration, individual implementations and instructor source
are preserved. The new feature API does not replace the manifest used by the
frozen experiment. Keep genuine platform-specific source/protocol hashes; a new
v2 metadata build is not a substitute for Chen's frozen Mac manifest.

The four provided methods are `popularity`, `cbf`, `latest_buy`, and
`latest_buy_or_sell`; control and LLM add two saved custom runs. Scoring retains
all 100 users, including empty truth and fallbacks. Personal arithmetic
verification is a separate student responsibility, not an AI test result.

Private manifests, contexts, predictions, pairing records, raw responses and
weights belong in Git-ignored storage (for example `outputs/hw2/` or
`individual/xiayuqi/hw2/local/`). See [synthetic tests](tests/README.md).
