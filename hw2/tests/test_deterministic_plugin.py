"""Synthetic plugin-contract tests only; not a real 100-user experiment."""
import hashlib
import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from hw2.ranking import deterministic_plugin as plugin


class PluginContractTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        tmp = Path(self.tmp.name)
        self.protocol_path = tmp / "protocol.json"
        self.manifest_path = tmp / "manifest.json"
        self.candidates = [f"A{i:03}" for i in range(50)]
        self.rows = [dict(candidate_id=i, prior_asset_buys=0,
                          category_affinity=0.0, normalized_popularity=0.0)
                     for i in self.candidates]
        self.rows[3]["prior_asset_buys"] = 5
        self.protocol = dict(users=["U1"], cutoff="2021-06-01",
                             eligible_assets=sorted(self.candidates))
        body = json.dumps(self.protocol, sort_keys=True).encode()
        self.protocol["protocol_hash"] = hashlib.sha256(body).hexdigest()
        self.protocol_path.write_text(json.dumps(self.protocol))
        self.manifest = dict(schema_version=1, protocol_hash=self.protocol["protocol_hash"],
                             cutoff_exclusive="2021-06-01",
                             users=[dict(user_id="U1", candidate_ids=self.candidates,
                                         feature_rows=self.rows)])
        self.save_manifest()

    def save_manifest(self):
        self.manifest_path.write_text(json.dumps(self.manifest), encoding="utf-8")
        self.env = dict(FAR_TRANS_FEATURE_MANIFEST=str(self.manifest_path),
                        FAR_TRANS_BASELINE_PROTOCOL=str(self.protocol_path),
                        FAR_TRANS_MANIFEST_SHA256=hashlib.sha256(self.manifest_path.read_bytes()).hexdigest())

    def test_teacher_style_file_import(self):
        # Mirrors Starter.load_plugin(importlib.util.spec_from_file_location()).
        path = Path(__file__).resolve().parents[1] / "ranking/deterministic_plugin.py"
        spec = importlib.util.spec_from_file_location("student_extension", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.assertTrue(callable(module.rerank))
        self.assertFalse(hasattr(module, "encode"))

    def test_valid_plugin_ranking(self):
        with patch.dict(os.environ, self.env):
            ranking = plugin.rerank({"user_id": "U1", "cutoff": "2021-06-01"}, self.candidates)
        self.assertEqual(len(ranking), 10)
        self.assertEqual(ranking[0], "A003")
        self.assertEqual(ranking[1:], [c for c in self.candidates if c != "A003"][:9])

    def test_reject_reordered_candidates(self):
        with patch.dict(os.environ, self.env):
            with self.assertRaises(ValueError):
                plugin.rerank({"user_id": "U1", "cutoff": "2021-06-01"}, list(reversed(self.candidates)))

    def test_reject_protocol_mismatch(self):
        self.manifest["protocol_hash"] = "0" * 64
        self.save_manifest()
        with patch.dict(os.environ, self.env):
            with self.assertRaises(ValueError):
                plugin.rerank({"user_id": "U1", "cutoff": "2021-06-01"}, self.candidates)

    def test_reject_changed_manifest_sha(self):
        self.manifest_path.write_text(self.manifest_path.read_text() + " ")
        with patch.dict(os.environ, self.env):
            with self.assertRaises(ValueError):
                plugin.rerank({"user_id": "U1", "cutoff": "2021-06-01"}, self.candidates)

    def test_reject_future_leakage_field(self):
        self.rows[0]["future_truth"] = True
        self.save_manifest()
        with patch.dict(os.environ, self.env):
            with self.assertRaises(ValueError):
                plugin.rerank({"user_id": "U1", "cutoff": "2021-06-01"}, self.candidates)

    def test_reject_nonmatching_cutoff(self):
        with patch.dict(os.environ, self.env):
            with self.assertRaises(ValueError):
                plugin.rerank({"user_id": "U1", "cutoff": "2021-07-01"}, self.candidates)

    def test_recheck_manifest_after_successful_load(self):
        with patch.dict(os.environ, self.env):
            plugin.rerank({"user_id": "U1", "cutoff": "2021-06-01"}, self.candidates)
            self.manifest_path.write_text(self.manifest_path.read_text() + " ")
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                plugin.rerank({"user_id": "U1", "cutoff": "2021-06-01"}, self.candidates)

    def test_recheck_protocol_after_successful_load(self):
        with patch.dict(os.environ, self.env):
            plugin.rerank({"user_id": "U1", "cutoff": "2021-06-01"}, self.candidates)
            self.protocol["cutoff"] = "2022-01-01"
            self.protocol_path.write_text(json.dumps(self.protocol))
            with self.assertRaisesRegex(ValueError, "internally valid"):
                plugin.rerank({"user_id": "U1", "cutoff": "2021-06-01"}, self.candidates)

    def test_reject_boolean_schema_version(self):
        self.manifest["schema_version"] = True
        self.save_manifest()
        with patch.dict(os.environ, self.env), self.assertRaises(ValueError):
            plugin._load_contract()

    def test_reject_nonobject_user_entry(self):
        self.manifest["users"] = [None]
        self.save_manifest()
        with patch.dict(os.environ, self.env), self.assertRaises(ValueError):
            plugin._load_contract()


if __name__ == "__main__":
    unittest.main()
