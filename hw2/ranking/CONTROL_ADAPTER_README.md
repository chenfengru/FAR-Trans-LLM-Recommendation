# Homework 2 deterministic control adapter

The adapter and scorer are implemented in `hw2/ranking/`, with synthetic tests
in `hw2/tests/`. The frozen experiment source pins remain unchanged.
Do **not** modify the instructor `starter.py` or commit raw user-level manifests.

## Stage A: synthetic tests

On the supported POSIX inference-test environment, launch a fresh seed-0 process.
For the cross-platform team-interface suite and Windows limitations, see
[`hw2/tests/README.md`](../tests/README.md).

```bash
PYTHONHASHSEED=0 python3 -B -m unittest discover -s hw2/tests -p 'test_*.py' -v
```

## Stage B: 100-user run (requires a local Yuqi-schema feature manifest)

PR #9 is merged. Xia Yuqi's configurable reusable interface is now available via
[`hw2.ranking.features`](README.md), delegating to the original individual code.
The historical preparation wrapper keeps its original builder pins; it is not
redirected to a new implementation. Preserve existing frozen inputs and do
**not** fabricate or copy a Windows-user manifest into the Mac protocol.
This adapter expects the documented exact schema:
`schema_version`, `protocol_hash`, `cutoff_exclusive`, `users` (each ordered entry
with `user_id`, `candidate_ids` and `feature_rows`).

A locally generated manifest must match your own baseline protocol. Then run:

```bash
python3 hw2/ranking/run_control.py \
  --baseline outputs/hw2/chen_baseline \
  --manifest outputs/hw2/feature-manifest/manifest.json \
  --output-dir outputs/hw2/chen_control
```

The runner refuses existing output directories. On successful execution, it
records teacher outputs plus honest `evaluation-run.json` whole-run timing and
100 explicit `evaluation-events.jsonl` rows. The teacher Starter's `--on-invalid
error` prevents silently scoring its built-in CBF fallback. If the program fails,
look at the local logs; do not call it a successful control experiment.

**Contract:** manifest generated with strictly historical data, locally pinned
baseline protocol and identical 50-item ordered candidates for each user. The
scorer reads but never recomputes the three quantized features. For proper
measurement, run Yuqi's saved-run evaluator only after the manifest and control
are complete and verify against the same Mac protocol. The team entry point is
[`hw2.evaluation.evaluate_runs`](../evaluation/README.md).
[Independent Windows six-method scoring is complete](../../docs/hw2-independent-verification.md)
using the handed-off Mac inputs and Python 3.10.11. All six means and published
paired statistics match exactly. Raw outputs were not replayed, bootstrap
intervals were not recomputed, and automated checks do not establish personal
arithmetic verification.
