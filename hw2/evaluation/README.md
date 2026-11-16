# Independent saved-run evaluation

**Xia Yuqi** authored the reusable saved-run evaluator, provenance checks,
six-method pairing, explicit accounting/timing interface and synthetic tests.
The team module delegates to the unchanged
[`individual/xiayuqi/hw2/evaluate_runs.py`](../../individual/xiayuqi/hw2/evaluate_runs.py).
It does not duplicate score calculations, run inference or prepare new inputs.

## Status and required inputs

Chen's frozen Mac evaluation is published in [docs/hw2-results/](../../docs/hw2-results/).
**Xia Yuqi's independent Windows six-method scoring is complete**, using the
handed-off Mac data and original frozen inputs with **Python 3.10.11**. All six
means and published LLM-plus-fallback minus Control paired statistics match
exactly. See the [aggregate-only verification summary](../../docs/hw2-independent-verification.md)
for integrity checks, timings and the Python 3.13 candidate-order rejection.
That rejection is a reproducibility finding, not a model failure. Raw outputs
were not replayed, bootstrap intervals were not recomputed, and automated checks
do not establish personal arithmetic verification.

Follow [CHEN_EVALUATION_HANDOFF.md](../../individual/xiayuqi/hw2/CHEN_EVALUATION_HANDOFF.md)
and [EVALUATOR_V2.md](../../individual/xiayuqi/hw2/EVALUATOR_V2.md):

- Actual frozen manifest and recorded SHA-256, genuine matching protocol/ordered
  contexts, producer provenance and exact four source CSV bytes.
- Baseline, control and LLM Starter directories, each with `protocol.json`,
  `contexts.jsonl`, `predictions.csv`, `per_user.csv`, nested `metrics.json`.
  Custom runs retain the identical four supplied baselines plus `custom`.
- Control/LLM `evaluation-run.json` and ordered `evaluation-events.jsonl`, bound
  to the same protocol/manifest. LLM events require documented schema v2;
  native/flat formats need an evidence-backed mapping, not guessed aliases.
- Trusted checksums of supplied scoring inputs/accounting files.

Original raw streams, journal replay, model weights and phase timers are not
scoring prerequisites. Missing timers remain not measured. Preserved source
classifications are checked for consistency, not claimed as independent replay.

## CLI and API

From the repository root, in a fresh interpreter. For the handed-off frozen Mac
experiment, use **Python 3.10.11**; the documented Python 3.13 attempt failed the
ordered-pool gate before scoring. Preserve all validation gates and input hashes:

```powershell
$env:PYTHONHASHSEED = "0"
python -B -m hw2.evaluation.evaluate_runs --data-dir <matching-data> --baseline-run <baseline-run> --control-run <control-run> --llm-run <llm-run> --feature-manifest <frozen-manifest> --feature-manifest-sha256 <recorded-sha256> --output-dir outputs/hw2/new-independent-evaluation
```

Direct script invocation (`python -B hw2/evaluation/evaluate_runs.py ...`) and
the original individual script accept the same options. The original default
output remains `individual/xiayuqi/hw2/local/evaluation-v2`; an explicit fresh
directory is recommended. Omitted control/LLM runs are reported as not run.

```python
from hw2.evaluation.evaluate_runs import evaluate_artifacts

summary, private_pairs = evaluate_artifacts(
    data_dir, baseline_run, control_run=control_run, llm_run=llm_run,
    feature_manifest=manifest_path, feature_manifest_sha256=recorded_sha256,
)
```

The API returns aggregate and **private** data in memory; callers own any writes.
The CLI applies the original ignored-directory/no-overwrite guard and writes
`summary.json`, `SUMMARY.md`, private `paired-per-user.jsonl` and private
`execution-private.json`. In-repository outputs must be Git-ignored; explicit
external directories are supported. No original result file is overwritten.

The evaluator verifies genuine source/protocol hashes, all 100 ordered users,
ordered CBF pools, feature pins, unchanged supplied baseline predictions,
logged fallbacks and saved score consistency before accepting results. All six
methods yield 15 pairs; direction is later minus earlier, including LLM minus
control. All-user and nonempty-truth means and win/tie/loss counts are separate.
Empty truth and fallback users remain in the primary cohort. Inference and
scoring timing evidence stay distinct; no missing timing is invented.

Additional exported APIs include `paired_comparisons`, `validate_protocol`,
`validate_contexts`, `validate_predictions`, `validate_scores`, `validate_events`,
`validate_feature_binding`, `phase_timings`, `markdown`, `validate_private_output`,
and method/tie-tolerance constants. They are the original function objects with
the original signatures and exceptions. Personal arithmetic verification remains
a separate student responsibility.
