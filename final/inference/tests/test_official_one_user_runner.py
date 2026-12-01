"""No-model tests for the dormant official single-user Runner skeleton."""
import csv
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from final.inference import official_one_user_runner as runner
from final.inference.tests.test_official_pr37_bridge import (
    native_outcome, prepared_from_case,
)
from individual.xiayuqi.final_integration.test_saved_acceptance import invented_case


class OfficialOneUserRunnerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.invented_case = invented_case()

    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.case = self.invented_case
        self.prepared = prepared_from_case(self.case, 1)
        self.mapping = self.case[1]["users"][1]
        self.policy = self.case[2]
        self.attempt_id = self.case[4]["records"][1]["attempt_id"]

    def recording(self, mode="accepted", output=None):
        target = output or (self.root / ("official-one-" + mode))
        if mode == "accepted":
            native = native_outcome(self.attempt_id)
        elif mode == "invalid":
            native = native_outcome(self.attempt_id, raw="[invalid")
        elif mode == "no_eos":
            native = native_outcome(self.attempt_id, finish="length", eos=False)
        elif mode == "timeout":
            native = native_outcome(self.attempt_id, status="timeout",
                                   finish=None, eos=None, phase="generating")
        elif mode == "wrong_identity":
            native = native_outcome("wrong-attempt")
        else:
            raise AssertionError("invalid test mode")
        result = runner.record_one_native_outcome(
            self.prepared, self.mapping, native, self.policy, target,
            self.attempt_id, private_root=self.root, synthetic_test_only=True,
        )
        receipt = json.loads((target / "receipt.json").read_text())
        return result, receipt, target

    def test_accepted_private_receipt_matches_independent_check(self):
        result, receipt, folder = self.recording()
        self.assertEqual(result["status"], "mock_served")
        self.assertTrue(result["record_checked_by_independent_pr37"])
        self.assertEqual(result["model_calls"], 0)
        self.assertTrue(result["method_accepted"])
        with (folder / "mock_only_predictions.csv").open(newline="") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows), 10)
        self.assertEqual([r["rank"] for r in rows], list(map(str, range(1, 11))))
        self.assertEqual(os.stat(folder).st_mode & 0o777, 0o700)
        self.assertEqual(os.stat(folder / "receipt.json").st_mode & 0o777, 0o600)
        self.assertEqual(os.stat(folder / "mock_only_predictions.csv").st_mode & 0o777, 0o600)
        self.assertNotIn("SYN_USER_", json.dumps(result))

    def test_invalid_json_uses_original_control(self):
        result, receipt, folder = self.recording("invalid")
        self.assertTrue(result["fallback_used"])
        self.assertFalse(result["method_accepted"])
        self.assertEqual(receipt["attempt"]["final_asset_ids"],
                         self.case[0]["controls"][1]["control_top10"])

    def test_missing_eos_controls_but_raw_still_valid(self):
        result, receipt, folder = self.recording("no_eos")
        self.assertTrue(result["fallback_used"])
        self.assertIs(receipt["attempt"]["strict_raw_valid"], True)
        self.assertIs(receipt["attempt"]["native_complete"], False)

    def test_timeout_retains_unserved_receipt_without_csv(self):
        result, receipt, folder = self.recording("timeout")
        self.assertEqual(result["status"], "mock_unserved")
        self.assertTrue(result["operational_failure"])
        self.assertEqual(result["prediction_rows"], 0)
        self.assertFalse((folder / "mock_only_predictions.csv").exists())
        self.assertIsNone(receipt["attempt"]["final_asset_ids"])

    def test_bad_identity_is_not_accepted(self):
        result, receipt, folder = self.recording("wrong_identity")
        self.assertTrue(result["operational_failure"])
        self.assertIsNone(receipt["attempt"]["final_asset_ids"])

    def test_real_launch_refused_before_all_inputs(self):
        with self.assertRaisesRegex(PermissionError, "do not match reviewed authorization"):
            runner.launch_one_real(
                bundle_dir="/nonexistent-private", mappings_path="/missing",
                policy_path="/missing", output_dir=self.root / "official-one-real",
                snapshot="/missing", snapshot_manifest_sha256="0" * 64,
                authorization_reference="fake-team-approval",
            )

    def test_live_persist_refused_even_with_test_policy(self):
        with self.assertRaisesRegex(PermissionError, "awaits reviewed"):
            runner.record_one_native_outcome(
                self.prepared, self.mapping, native_outcome(self.attempt_id),
                self.policy, self.root / "official-one-live",
                self.attempt_id, private_root=self.root,
                synthetic_test_only=False,
            )

    def test_real_bundle_not_read_when_launch_refused(self):
        with patch.object(runner, "load_verified_bundle",
                          side_effect=AssertionError("should not read real data")) as loader:
            with self.assertRaises(PermissionError):
                runner.launch_one_real(
                    bundle_dir="/invented", mappings_path="/invented",
                    policy_path="/invented", output_dir="/invented",
                    snapshot="/invented", snapshot_manifest_sha256="a" * 64,
                    authorization_reference="invented",
                )
            loader.assert_not_called()

    def test_refuse_overwrite_and_outside_private_directory(self):
        _, _, target = self.recording("accepted")
        with self.assertRaisesRegex(ValueError, "fresh private"):
            self.recording("accepted", output=target)
        nested = self.root / "nest"
        nested.mkdir()
        with self.assertRaisesRegex(ValueError, "fresh private"):
            runner.record_one_native_outcome(
                self.prepared, self.mapping, native_outcome(self.attempt_id),
                self.policy, self.root / "official-one-outside",
                self.attempt_id, private_root=nested, synthetic_test_only=True,
            )

    def test_route_mismatch_refused_without_file(self):
        corrupted = dict(self.mapping, mapping_sha256="f" * 64)
        path = self.root / "official-one-mismatch"
        with self.assertRaisesRegex(ValueError, "Saved route"):
            runner.record_one_native_outcome(
                self.prepared, corrupted, native_outcome(self.attempt_id),
                self.policy, path, self.attempt_id,
                private_root=self.root, synthetic_test_only=True,
            )
        self.assertFalse(path.exists())


if __name__ == "__main__":
    unittest.main()
