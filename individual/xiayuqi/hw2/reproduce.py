"""Run the unchanged instructor tests/baselines; keep raw outputs local."""
from __future__ import annotations

import argparse
import json
import platform
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LOCAL = HERE / "local"
SUMMARY = HERE / "run-summary.json"
UPSTREAM = "51337032503c56e3a28ef646a24aa016782e1bd3"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("tests", "baseline"))
    args = parser.parse_args()
    if sys.version_info < (3, 10):
        parser.error("The instructor Starter requires Python 3.10 or newer")
    summary = json.loads(SUMMARY.read_text(encoding="utf-8")) if SUMMARY.exists() else {}
    if args.stage == "baseline" and summary.get("tests", {}).get("returncode") != 0:
        parser.error("Run the instructor tests successfully before the baselines")
    output = LOCAL / "baseline"
    if args.stage == "baseline" and output.exists():
        parser.error("Baseline output already exists; preserve it before a new run")
    command = (
        [sys.executable, "-m", "unittest", "discover", "-s",
         "third_party/teacher_far_trans", "-p", "test_*.py", "-v"]
        if args.stage == "tests" else
        [sys.executable, "third_party/teacher_far_trans/starter.py", "run",
         "--data-dir", "data", "--output-dir", output.relative_to(ROOT).as_posix()]
    )
    LOCAL.mkdir(parents=True, exist_ok=True)
    print("Command:", subprocess.list2cmdline(command), flush=True)
    started = datetime.now(timezone.utc).isoformat()
    before = time.perf_counter()
    completed = subprocess.run(command, cwd=ROOT, capture_output=True, text=True,
                               encoding="utf-8", errors="replace")
    elapsed = time.perf_counter() - before
    for label, text in (("stdout", completed.stdout), ("stderr", completed.stderr)):
        (LOCAL / f"{args.stage}.{label}.log").write_text(text, encoding="utf-8")
        if text:
            print(text, end="" if text.endswith("\n") else "\n")
    summary.update({
        "instructor_revision": UPSTREAM,
        "base_origin_main": "cd448a07bc0b436f37db5af3b462e62651e627a5",
        "starter_pr7_revision": "77cc771fcfd143f2fad981286cfb870a4b015c0d",
        "python_version": sys.version,
        "platform": platform.platform(),
        "timing_scope": "Wall-clock subprocess time including interpreter startup; not per-method timing",
        "verification_scope": "AI-executed checks; not Xia Yuqi's personal verification",
    })
    summary[args.stage] = {
        "command": command,
        "started_utc": started,
        "elapsed_seconds": elapsed,
        "returncode": completed.returncode,
        "stdout_log": f"local/{args.stage}.stdout.log",
        "stderr_log": f"local/{args.stage}.stderr.log",
    }
    if args.stage == "baseline" and completed.returncode == 0:
        metrics = json.loads((output / "metrics.json").read_text(encoding="utf-8"))
        protocol = json.loads((output / "protocol.json").read_text(encoding="utf-8"))
        summary["baseline"].update({
            "output_directory": output.relative_to(ROOT).as_posix(),
            "protocol_hash": metrics["protocol_hash"],
            "methods": metrics["methods"],
            "custom_failures": metrics["custom_failures"],
            "excluded_rows": metrics["excluded_rows"],
            "source_sha256": protocol["source_sha256"],
            "settings": {key: protocol[key] for key in
                         ("cutoff", "end_exclusive", "cohort_selection", "exclude_seen",
                          "candidate_count", "k", "empty_truth_policy")},
        })
    SUMMARY.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"Elapsed: {elapsed:.6f} seconds; exit code: {completed.returncode}")
    raise SystemExit(completed.returncode)


if __name__ == "__main__":
    main()
