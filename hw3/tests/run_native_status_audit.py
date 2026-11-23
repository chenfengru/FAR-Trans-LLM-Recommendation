"""Mac-only retained-artifact Journal audit driver; no model or label arguments.

Use a clean native b268b8f worktree and this PR's evaluator/test checkout.
On Windows this refuses before imports/artifact creation; it never substitutes OS mocks.
"""
import argparse
import io
import json
import os
from pathlib import Path
import platform
import sys
import unittest

from hw3.evaluation import checks as c
from hw3.evaluation.independent_eval import private_destination
from hw3.evaluation.audit_saved_native import inventory
from hw3.tests.native_status_support import MAC_SUPPORTED, ROOT, source_pins


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native-root", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    if not MAC_SUPPORTED:
        parser.exit(2, "Native Journal audit UNEXECUTED: run this driver on macOS POSIX; no compatibility mocks are provided.\n")
    if os.environ.get("PYTHONHASHSEED") != "0":
        parser.exit(2, "Launch a fresh PYTHONHASHSEED=0 process.\n")
    pins = source_pins(args.native_root)
    output = private_destination(args.output_dir)
    output.mkdir(parents=True, exist_ok=False)
    os.environ["HW3_NATIVE_ROOT"] = str(args.native_root.resolve())
    os.environ["HW3_NATIVE_AUDIT_OUTPUT"] = str(output)
    log = io.StringIO()
    suite = unittest.defaultTestLoader.loadTestsFromName("hw3.tests.test_native_journal_recovery")
    result = unittest.TextTestRunner(stream=log, verbosity=2).run(suite)
    # Retain the private diagnostics and original saved runs, including expected-incomplete cases.
    with (output / "test-log.txt").open("x", encoding="utf-8") as stream:
        stream.write(log.getvalue())
    paths = ("hw3/evaluation/audit_saved_native.py", "hw3/tests/native_status_support.py",
             "hw3/tests/test_native_journal_recovery.py", "hw3/tests/run_native_status_audit.py")
    passed = bool(result.wasSuccessful() and not result.skipped and result.testsRun)
    present = [n for n in ("mlx", "mlx_lm", "transformers", "torch") if sys.modules.get(n) is not None]
    passed = passed and not present
    receipt = dict(schema="hw3-synthetic-native-status-receipt-v1", synthetic_only=True,
                   test_suite_invoked=True, actual_journal_suite_verified=passed,
                   status="passed" if passed else "failed_or_unexecuted",
                   tests=result.testsRun, failures=len(result.failures), errors=len(result.errors), skipped=len(result.skipped),
                   environment=dict(python=sys.version, platform=platform.platform(), machine=platform.machine(),
                                    pythonhashseed=os.environ.get("PYTHONHASHSEED")),
                   source_pins=pins, audit_source_sha256={p: c.sha((ROOT / p).read_bytes()) for p in paths},
                   model_frameworks_present=present, model_generations_requested=0,
                   real_labels_read=False, recommendation_scores_calculated=False,
                   limits="Synthetic callbacks/stub tokenizer only; not MLX edge-observation or production watchdog/OS kill certification")
    c.require(source_pins(args.native_root) == pins, "Pinned sources changed during suite")
    receipt["artifact_sha256"] = inventory(output)  # excludes receipt itself, by design
    with (output / "receipt.json").open("xb") as stream:
        stream.write(c.canonical(receipt))
    print(json.dumps({k: receipt[k] for k in ("status", "tests", "failures", "errors", "skipped", "synthetic_only")}, indent=2))
    print("receipt_sha256=" + c.sha((output / "receipt.json").read_bytes()))
    return 0 if receipt["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
