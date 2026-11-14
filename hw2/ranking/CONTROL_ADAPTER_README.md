# Homework 2 deterministic control adapter

Place the two `.py` files in `hw2/ranking/` and the test in `hw2/tests/`.
It uses the `hw2/ranking/scoring.py` already installed from the scoring kit.
Do **not** modify the instructor `starter.py` or commit raw user-level manifests.

## Stage A: synthetic tests (can run now)

```bash
python3 -m unittest discover -s hw2/tests -p 'test_*.py' -v
```

## Stage B: 100-user run (requires a local Yuqi-schema feature manifest)

The PR #9 proposed builder has not been merged yet as of 14 Nov 2026. Wait for
its configurable-local-path interface, or reproduce the manifest with that
version after reviewing it. Do **not** fabricate or copy a Windows-user manifest
into the Mac protocol. This adapter expects the documented exact schema:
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
are complete and verify against the same Mac protocol.
