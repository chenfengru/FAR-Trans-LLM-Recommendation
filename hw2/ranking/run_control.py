"""Run pinned Starter with deterministic plugin, then write honest event/timing logs.

Uses only local baseline protocol and a frozen precomputed feature manifest.
No future labels are used in recommendation inputs; Starter uses them for scoring.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STARTER = ROOT / "third_party/teacher_far_trans/starter.py"
PLUGIN = ROOT / "hw2/ranking/deterministic_plugin.py"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True,
                        help="Directory with your Mac local baseline/protocol.json")
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    baseline, manifest, destination = (x.resolve() for x in (args.baseline, args.manifest, args.output_dir))
    if destination.exists():
        parser.error("Output directory exists; will not overwrite an earlier run")
    if not (baseline / "protocol.json").is_file() or not manifest.is_file():
        parser.error("Baseline protocol.json and manifest.json must exist")
    protocol = json.loads((baseline / "protocol.json").read_text(encoding="utf-8"))
    expected = hashlib.sha256(manifest.read_bytes()).hexdigest()
    document = json.loads(manifest.read_text(encoding="utf-8"))
    if document.get("protocol_hash") != protocol["protocol_hash"]:
        parser.error("Manifest protocol hash differs from your local baseline")
    env = os.environ.copy()
    env.update({
        "FAR_TRANS_FEATURE_MANIFEST": str(manifest),
        "FAR_TRANS_BASELINE_PROTOCOL": str(baseline / "protocol.json"),
        "FAR_TRANS_MANIFEST_SHA256": expected,
    })
    # Validate before starting Starter or creating a success-looking output directory.
    sys.path.insert(0, str(ROOT))
    from unittest.mock import patch
    from hw2.ranking.deterministic_plugin import _load_contract
    with patch.dict(os.environ, env):
        _load_contract()
    if (len(protocol["users"]) != 100 or protocol["cutoff"] != "2021-06-01"
            or protocol["end_exclusive"] != "2021-07-01"
            or protocol["candidate_count"] != 50 or protocol["exclude_seen"]
            or protocol["cohort_selection"] != "warm" or protocol["k"] != 10):
        parser.error("Require the fixed 100-user Homework 2 teaching protocol")
    for name, digest in protocol["source_sha256"].items():
        if hashlib.sha256((ROOT / "data" / name).read_bytes()).hexdigest() != digest:
            parser.error(f"Local source CSV differs from baseline: {name}")
    if os.environ.get("PYTHONHASHSEED") != "0":
        parser.error("Launch a fresh process with PYTHONHASHSEED=0")
    destination.mkdir(parents=True, exist_ok=False)
    cmd = [sys.executable, str(STARTER), "run", "--data-dir", str(ROOT / "data"),
           "--output-dir", str(destination), "--plugin", str(PLUGIN),
           "--on-invalid", "error"]
    before = time.perf_counter()
    result = subprocess.run(cmd, cwd=ROOT, env=env, text=True,
                            capture_output=True, encoding="utf-8", errors="replace")
    elapsed = time.perf_counter() - before
    (destination / "run.stdout.log").write_text(result.stdout, encoding="utf-8")
    (destination / "run.stderr.log").write_text(result.stderr, encoding="utf-8")
    print(result.stdout)
    if result.returncode:
        print(result.stderr, file=sys.stderr)
        raise SystemExit(f"Starter failed with code {result.returncode}; logs retained in {destination}")
    custom_metrics = json.loads((destination / "metrics.json").read_text(encoding="utf-8"))
    run_protocol = json.loads((destination / "protocol.json").read_text(encoding="utf-8"))
    if run_protocol != protocol:
        raise RuntimeError("Starter produced a different full protocol; do not compare this run")
    if custom_metrics.get("custom_failures"):
        raise RuntimeError("Unexpected Starter plugin failures; no clean success logs written")
    if "custom" not in custom_metrics.get("methods", {}):
        raise RuntimeError("Starter did not record the deterministic custom method")
    # These events are post-run observations of actual successful submissions,
    # never invented LLM inference logs.
    events = [{"user_id": uid, "protocol_hash": protocol["protocol_hash"],
               "failed": False, "repaired": False, "fallback": None}
              for uid in protocol["users"]]
    (destination / "evaluation-events.jsonl").write_text(
        "".join(json.dumps(e, separators=(",", ":")) + "\n" for e in events), encoding="utf-8")
    (destination / "evaluation-run.json").write_text(
        json.dumps({"protocol_hash": protocol["protocol_hash"],
                    "whole_run_elapsed_seconds": elapsed,
                    "manifest_sha256": expected, "command": cmd,
                    "python_version": sys.version,
                    "pythonhashseed": os.environ["PYTHONHASHSEED"],
                    "baseline": str(baseline),
                    "starter_sha256": hashlib.sha256(STARTER.read_bytes()).hexdigest(),
                    "plugin_sha256": hashlib.sha256(PLUGIN.read_bytes()).hexdigest(),
                    "scoring_sha256": hashlib.sha256((PLUGIN.parent / "scoring.py").read_bytes()).hexdigest(),
                    "manifest_status": document.get("status", "unspecified")}, indent=2) + "\n", encoding="utf-8")
    print(f"Control run successful: {len(events)} users, {elapsed:.3f}s whole-run elapsed")
    print(f"Run artifacts: {destination}")
    print(f"Manifest SHA-256: {expected}")


if __name__ == "__main__":
    main()
