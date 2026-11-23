"""Synthetic contract tests for the April extension's private outcome gate."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from hw3.analysis import april300_extension_runner as runner
from hw3.evaluation import checks as c


class ExtensionIntegrityTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()

    def write(self, name, body):
        path = self.root / name
        path.write_bytes(body)
        path.chmod(0o600)
        return path

    def write_seal(self):
        pins = {name: c.sha(b"invented\n") for name in runner.SEALED_OUTPUT_FILES}
        for name in pins:
            self.write(name, b"invented\n")
        seal = c.canonical({"sha256": pins})
        self.write("prediction-seal.json", seal)
        return pins, c.sha(seal)

    def test_seal_rejects_mutated_rankings_and_plan(self):
        pins, digest = self.write_seal()
        self.assertEqual(runner.verify_prediction_seal(self.root, digest), pins)
        for name in pins:
            with self.subTest(name=name):
                self.write(name, b"altered\n")
                with self.assertRaises(c.InputError):
                    runner.verify_prediction_seal(self.root, digest)
                self.write(name, b"invented\n")

    def test_truth_grant_is_not_reached_when_seal_is_wrong(self):
        _, digest = self.write_seal()
        self.write("sealed-predictions-private.json", b"altered")
        granted = set()
        with self.assertRaisesRegex(c.InputError, "Sealed digest differs"):
            runner.read_authorized_outcomes(self.root, self.root, digest, granted)
        self.assertFalse(granted)
        self.assertFalse((self.root / runner.TRUTH).exists())

    def test_only_correct_saved_outcomes_are_read_and_grant_is_revoked(self):
        _, digest = self.write_seal()
        self.write(runner.TRUTH, c.canonical({"sample": 1}))
        self.write(runner.SUMMARY, c.canonical({"aggregate": "invented"}))
        granted = set()
        pins = {name: c.sha((self.root / name).read_bytes()) for name in (runner.TRUTH, runner.SUMMARY)}
        with patch.dict(runner.HISTORICAL_PINS, pins):
            self.assertEqual(runner.read_authorized_outcomes(self.root, self.root, digest, granted),
                             ({"sample": 1}, {"aggregate": "invented"}))
            self.assertFalse(granted)
            self.write(runner.TRUTH, b"changed")
            with self.assertRaisesRegex(c.InputError, "Sealed digest differs"):
                runner.read_authorized_outcomes(self.root, self.root, digest, granted)
            self.assertFalse(granted)

    def test_original_saved_ranking_digest_rejects_changed_bytes(self):
        path = self.write(runner.BASELINE, b'{"invented":[]}')
        expected = c.sha(path.read_bytes())
        self.assertEqual(runner.handoff.read_pin(path, expected), b'{"invented":[]}')
        self.write(runner.BASELINE, b'{"invented":["different"]}')
        with self.assertRaisesRegex(c.InputError, "Sealed digest differs"):
            runner.handoff.read_pin(path, expected)

    def test_original_source_byte_change_is_rejected(self):
        revision = "e" * 40
        outputs = {
            ("status", "--porcelain"): b"",
            ("rev-parse", "HEAD"): revision.encode(),
            ("rev-parse", "HEAD^"): runner.PARENT.encode(),
            ("diff", "--name-status", runner.PARENT, "HEAD"): (
                b"A\thw3/analysis/april300_extension_runner.py\n"),
            ("show", f"{revision}:hw3/analysis/april300_extension_runner.py"): b"unexpected raw bytes",
        }
        with patch.object(runner.handoff, "git", side_effect=lambda *args: outputs[args]), \
             patch.object(runner.handoff, "source_pins", return_value={}):
            with self.assertRaisesRegex(c.InputError, "Extension checkout bytes differ"):
                runner.verify_sources()

    def test_synthetic_log_requires_both_versions_groups_and_exact_revision(self):
        revision = "e" * 40
        rows = [dict(python=version, group=group, revision=revision, tests=1, failures=0, errors=0, skipped=0)
                for version in ("3.10.11", "3.12.12") for group in ("extension", "related")]
        def read_log():
            log = b"".join(b"EXTENSION_TEST_RESULT " + c.canonical(row) for row in rows)
            return runner.verify_test_log(self.write("test-log.txt", log), c.sha(log), revision)

        self.assertEqual(len(read_log()[1]), 4)
        rows[0]["revision"] = "f" * 40
        with self.assertRaisesRegex(c.InputError, "Synthetic tests do not attest"):
            read_log()

    def test_offline_audit_hook_in_a_fresh_process(self):
        script = """
from pathlib import Path
import socket
import sys
from hw3.analysis import april300_extension_runner as r
from hw3.evaluation.checks import InputError

root = Path(sys.argv[1])
output, prior = root / "output", root / "prior"
output.mkdir()
prior.mkdir()
granted = set()
fixture_truth, labels = prior / r.TRUTH, root / "official-labels.json"
for path in (fixture_truth, labels, root / "synthetic.csv", prior / r.SUMMARY, prior / r.BASELINE):
    path.write_text("invented")
sys.addaudithook(r.offline_guard(output, prior, granted))

def blocked(operation):
    try:
        operation()
    except (PermissionError, InputError):
        return
    raise AssertionError("guard did not stop operation")

blocked(fixture_truth.read_bytes)
blocked((prior / r.SUMMARY).read_bytes)
blocked(labels.read_bytes)
blocked((root / "synthetic.csv").read_bytes)
blocked(lambda: fixture_truth.write_bytes(b"changed"))
blocked(socket.socket)
blocked(lambda: sys.audit("import", "mlx", None, None, None, None))
assert (prior / r.BASELINE).read_bytes() == b"invented"
granted.add(fixture_truth)
assert fixture_truth.read_bytes() == b"invented"
granted.clear()
blocked(fixture_truth.read_bytes)
(output / "new.json").write_bytes(b"allowed")
"""
        result = subprocess.run([sys.executable, "-B", "-c", script, str(self.root)],
                                cwd=runner.ROOT, env=os.environ.copy(), capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr.decode())


if __name__ == "__main__":
    unittest.main()
