"""Invented-only tests for the separate official-input bridge; no Final data."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from final.inference import official_input_adapter as adapter


def invented_payloads(folder):
    users = [f"SYN_USER_{i:03d}" for i in range(500)]
    ids = [f"SYN_ASSET_{i:03d}" for i in range(50)]
    rows = [{"candidate_id": cid, "prior_asset_buys": i % 6,
             "category_affinity": 0.2, "normalized_popularity": 0.5}
            for i, cid in enumerate(ids)]
    (folder / "input-protocol.json").write_text(json.dumps({
        "schema": "fkn-final-original-asset-inputs-v1",
        "alias_status": "pending_not_assigned",
        "cutoff_exclusive": "2021-09-01", "users": users
    }), encoding="utf-8")
    (folder / "manifest.json").write_text(json.dumps({
        "users": [{"user_id": uid, "candidate_ids": ids, "feature_rows": rows}
                  for uid in users]
    }), encoding="utf-8")
    (folder / "control.jsonl").write_text("".join(
        json.dumps({"user_id": uid, "control_order": ids[::-1],
                    "control_top10": ids[::-1][:10]}) + "\n" for uid in users),
        encoding="utf-8")


VALIDATOR_RECEIPT = {
    "inventory_complete": True, "users": 500, "feature_rows": 25000,
    "control_orders": 500, "aliases_generated": 0,
}


class OfficialInputBridgeTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        invented_payloads(self.folder)
        # Only tests mock Yuqi's validator: production always calls it first.
        check = patch.object(adapter.official_inputs, "validate_bundle",
                             return_value=VALIDATOR_RECEIPT.copy())
        self.validator = check.start()
        self.addCleanup(check.stop)
        self.bundle = adapter.load_verified_bundle(self.folder)
        self.prepared = adapter.prepare_user(self.bundle, 0)

    def test_validator_called_before_access(self):
        self.validator.assert_called_once_with(
            self.folder.resolve(), adapter.INVENTORY_SHA256)
        self.assertEqual(len(self.bundle.users), 500)

    def test_alias_only_prompt_preserves_all_three_features(self):
        prepared = self.prepared
        self.assertEqual(prepared["aliases"], tuple(f"C{i:02d}" for i in range(1, 51)))
        self.assertEqual(len(set(prepared["inverse"].values())), 50)
        for key in ("prior_asset_buys", "category_affinity", "normalized_popularity"):
            self.assertIn(key, prepared["prompt"])
        self.assertNotIn("SYN_ASSET_", prepared["prompt"])
        self.assertNotIn("SYN_USER_", prepared["prompt"])
        self.assertNotIn("control_top10", prepared["prompt"])
        self.assertEqual(len(prepared["mapping_sha256"]), 64)
        self.assertEqual(prepared["inventory_sha256"], adapter.INVENTORY_SHA256)

    def test_strict_valid_json_decodes_once_to_originals(self):
        raw = json.dumps([f"C{i:02d}" for i in range(1, 11)])
        result = adapter.project(self.prepared, raw, native_complete=True)
        self.assertEqual(result["final_asset_ids"],
                         [f"SYN_ASSET_{i:03d}" for i in range(10)])
        self.assertTrue(result["strict_raw_valid"])
        self.assertTrue(result["method_accepted"])
        self.assertFalse(result["fallback_used"])

    def test_valid_json_no_eos_is_unaccepted_and_control(self):
        raw = json.dumps([f"C{i:02d}" for i in range(1, 11)])
        result = adapter.project(self.prepared, raw, native_complete=False)
        self.assertTrue(result["strict_raw_valid"])
        self.assertFalse(result["method_accepted"])
        self.assertTrue(result["fallback_used"])
        self.assertEqual(result["final_asset_ids"], list(self.prepared["control_top10"]))

    def test_malformed_and_out_of_pool_use_original_control(self):
        for raw in ("[invalid", json.dumps([f"C{i:02d}" for i in range(1, 10)] + ["C99"])):
            with self.subTest(raw=raw):
                result = adapter.project(self.prepared, raw, native_complete=True)
                self.assertFalse(result["strict_raw_valid"])
                self.assertEqual(result["final_asset_ids"], list(self.prepared["control_top10"]))
                self.assertTrue(result["fallback_used"])

    def test_operational_error_remains_unserved(self):
        raw = json.dumps([f"C{i:02d}" for i in range(1, 11)])
        result = adapter.project(self.prepared, raw, native_complete=True,
                                 operational_failure="invented_worker_failure")
        self.assertFalse(result["method_accepted"])
        self.assertFalse(result["fallback_used"])
        self.assertIsNone(result["final_asset_ids"])

    def test_wrong_pin_rejected_before_validation(self):
        self.validator.reset_mock()
        with self.assertRaisesRegex(ValueError, "Unreviewed official input inventory"):
            adapter.load_verified_bundle(self.folder, "0" * 64)
        self.validator.assert_not_called()

    def test_validator_failure_is_not_bypassed(self):
        self.validator.reset_mock()
        self.validator.side_effect = ValueError("Invented bad file hash")
        with self.assertRaisesRegex(ValueError, "bad file hash"):
            adapter.load_verified_bundle(self.folder)

    def test_bad_mapping_or_route_rejected(self):
        tampered = list(self.bundle.entries)
        bad = dict(tampered[0])
        bad["candidate_ids"] = ["SYN_ASSET_000"] * 50
        tampered[0] = bad
        broken = adapter.VerifiedOfficialInputs(
            self.bundle.inventory_sha256, self.bundle.users,
            tuple(tampered), self.bundle.controls,
            self.bundle.cutoff_exclusive, self.bundle.validation)
        with self.assertRaisesRegex(ValueError, "candidate/Control"):
            adapter.prepare_user(broken, 0)

    def test_user_index_bool_or_out_of_range_rejected(self):
        for index in (True, -1, 500, "0"):
            with self.subTest(index=index):
                with self.assertRaises(ValueError):
                    adapter.prepare_user(self.bundle, index)


if __name__ == "__main__":
    unittest.main()
