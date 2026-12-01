"""Inert one-user mock rehearsal, verified against Yuqi's PR #37 check_record."""
import csv
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from individual.xiayuqi.final_integration import saved_acceptance as independent
from individual.xiayuqi.final_integration.test_saved_acceptance import invented_case
from final.inference.official_one_user_mock import (
    InertMockExecutor, run_mock_one,
)
from final.inference.tests.test_official_pr37_bridge import prepared_from_case


class OfficialOneUserMockTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.invented_template = invented_case()

    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.private = Path(self.temp.name)
        self.case = self.invented_template
        self.index = 1  # invented original IDs: SYN_ASSET_*, never aliases
        self.prepared = prepared_from_case(self.case, self.index)
        self.prepared["prompt"] = (
            "Invented three-feature mock. Only C01..C50 aliases and historical "
            "numeric fields are presented; rank ten distinct aliases."
        )
        self.policy = self.case[2]

    def run_mode(self, mode, target=None):
        executor = InertMockExecutor(mode)
        target = target or self.private / (mode + "-mock")
        result = run_mock_one(self.prepared, target, executor,
                              self.policy, private_root=self.private)
        receipt = json.loads((target / "receipt.json").read_text())
        record = receipt["normalized_record"]
        entry = self.case[0]["manifest"]["users"][self.index]
        mapping = self.case[1]["users"][self.index]
        control = self.case[0]["controls"][self.index]
        independent.check_record(record, entry, mapping, control, self.policy)
        return result, receipt, target

    def test_accepted_writes_private_receipt_and_mock_csv(self):
        result, receipt, target = self.run_mode("accepted")
        self.assertEqual(result["status"], "mock_served")
        self.assertEqual(result["executor_calls"], 1)
        self.assertEqual(result["model_calls"], 0)
        self.assertTrue(result["method_accepted"])
        self.assertEqual(result["prediction_rows"], 10)
        with (target / "mock_only_predictions.csv").open(newline="") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows), 10)
        self.assertEqual(set(rows[0]), {"method", "user_id", "rank", "ISIN"})
        self.assertTrue(all(row["method"] == "synthetic_acceptance_only" for row in rows))
        self.assertTrue(all(row["ISIN"].startswith("SYN_ASSET_") for row in rows))
        self.assertEqual(os.stat(target).st_mode & 0o777, 0o700)
        self.assertEqual(os.stat(target / "receipt.json").st_mode & 0o777, 0o600)
        self.assertEqual(os.stat(target / "mock_only_predictions.csv").st_mode & 0o777, 0o600)
        self.assertNotIn("SYN_USER_", json.dumps(result))

    def test_invalid_json_stays_original_space_control(self):
        result, receipt, target = self.run_mode("invalid")
        self.assertFalse(result["strict_raw_valid"])
        self.assertFalse(result["method_accepted"])
        self.assertTrue(result["fallback_used"])
        self.assertEqual(receipt["normalized_record"]["final_asset_ids"],
                         self.case[0]["controls"][self.index]["control_top10"])
        self.assertEqual(result["prediction_rows"], 10)

    def test_missing_eos_has_control_and_separate_validity(self):
        result, receipt, _ = self.run_mode("no_eos")
        self.assertTrue(result["strict_raw_valid"])
        self.assertFalse(result["native_complete"])
        self.assertFalse(result["method_accepted"])
        self.assertTrue(result["fallback_used"])
        self.assertEqual(receipt["normalized_record"]["finish_reason"], "length")

    def test_timeout_is_unserved_without_prediction_csv(self):
        result, receipt, target = self.run_mode("timeout")
        self.assertEqual(result["status"], "mock_unserved")
        self.assertTrue(result["operational_failure"])
        self.assertEqual(result["prediction_rows"], 0)
        self.assertFalse((target / "mock_only_predictions.csv").exists())
        self.assertIsNone(receipt["normalized_record"]["final_asset_ids"])

    def test_mismatched_child_identity_fail_closed(self):
        result, receipt, target = self.run_mode("bad_identity")
        self.assertEqual(receipt["normalized_record"]["status"], "error")
        self.assertTrue(result["operational_failure"])
        self.assertEqual(result["prediction_rows"], 0)
        self.assertFalse((target / "mock_only_predictions.csv").exists())

    def test_real_executor_and_real_user_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "Only InertMockExecutor"):
            run_mock_one(self.prepared, self.private / "blocked-mock",
                         object(), self.policy, private_root=self.private)
        bad = dict(self.prepared, user_id="REAL_USER_123")
        with self.assertRaisesRegex(ValueError, "Invented model-only"):
            run_mock_one(bad, self.private / "blocked-mock",
                         InertMockExecutor(), self.policy, private_root=self.private)

    def test_pending_or_production_policy_rejected(self):
        for value in ("pending", "jointly_confirmed"):
            bad = dict(self.policy, status=value)
            with self.subTest(status=value), self.assertRaises(ValueError):
                run_mock_one(self.prepared, self.private / "blocked-mock",
                             InertMockExecutor(), bad, private_root=self.private)

    def test_outside_private_root_and_overwrite_rejected(self):
        nested = self.private / "private"
        nested.mkdir()
        with self.assertRaisesRegex(ValueError, "mock-only private"):
            run_mock_one(self.prepared, self.private / "outside-mock",
                         InertMockExecutor(), self.policy, private_root=nested)
        _, _, target = self.run_mode("accepted")
        with self.assertRaisesRegex(ValueError, "mock-only private"):
            run_mock_one(self.prepared, target,
                         InertMockExecutor(), self.policy, private_root=self.private)


if __name__ == "__main__":
    unittest.main()
