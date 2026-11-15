"""Synthetic preflight regression tests; no recommendation experiment."""
import json
import os
import subprocess
import sys
from pathlib import Path

import unittest
import test_deterministic_plugin as fixtures


class RunnerPreflightTests(unittest.TestCase):
    setUp = fixtures.PluginContractTests.setUp
    save_manifest = fixtures.PluginContractTests.save_manifest

    def test_invalid_protocol_creates_no_output(self):
        self.protocol["cutoff"] = "2022-01-01"
        self.protocol_path.write_text(json.dumps(self.protocol))
        destination = self.protocol_path.parent / "control"
        script = Path(__file__).resolve().parents[1] / "ranking/run_control.py"
        result = subprocess.run(
            [sys.executable, str(script), "--baseline", str(self.protocol_path.parent),
             "--manifest", str(self.manifest_path), "--output-dir", str(destination)],
            capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("internally valid", result.stderr)
        self.assertFalse(destination.exists())

    def test_preparation_requires_fresh_seed_zero_process(self):
        script = Path(__file__).resolve().parents[1] / "ranking/prepare_local_manifest.py"
        env = os.environ.copy()
        env.pop("PYTHONHASHSEED", None)
        result = subprocess.run(
            [sys.executable, str(script), "--baseline", str(self.protocol_path.parent),
             "--builder-dir", str(self.protocol_path.parent),
             "--output-dir", str(self.protocol_path.parent / "manifest-output")],
            env=env, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("fresh process with PYTHONHASHSEED=0", result.stderr)
        self.assertFalse((self.protocol_path.parent / "manifest-output").exists())
