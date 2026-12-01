"""Invented-only tests of single-user/full-500 A0 orchestration; no MLX or labels."""
import copy
import csv
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from final.inference import official_a0_batch as batch
from final.inference.tests.test_official_pr37_bridge import (
    native_outcome, prepared_from_case,
)
from individual.xiayuqi.final_integration.test_saved_acceptance import invented_case


class FakeExecutor:
    calls = 0
    fail_at = None

    def __init__(self):
        self.calls = 0

    def run(self, state_path, identity, snapshot, prompt, timeout):
        self.calls += 1
        i = self.calls - 1
        if i == self.fail_at:
            return native_outcome(identity, status="timeout", raw="[partial",
                                  finish=None, eos=None, phase="generating")
        return native_outcome(identity)


class OfficialA0BatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.invented_template = invented_case()

    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.case = copy.deepcopy(self.invented_template)
        self.snapshot = self.root / batch.MODEL_REVISION
        self.snapshot.mkdir()
        document, mappings, policy, config, attempts = self.case
        # Yuqi's invented_case() deliberately pins a *synthetic* inventory.
        # This mocked batch uses the official frozen A0 inventory constant.
        # Align both sides of the contract without weakening check_config.
        # No real inventory/data is opened or replaced here.
        document["input_inventory_sha256"] = batch.INVENTORY_SHA256
        mappings["input_inventory_sha256"] = batch.INVENTORY_SHA256
        self.assertEqual(mappings["input_manifest_sha256"],
                         document["input_manifest_sha256"])
        self.policy = dict(policy)
        self.policy["status"] = "jointly_confirmed"
        self.policy["method_label"] = "final_qwen3_feature_only"
        self.input_document = document
        self.mappings = mappings
        self.frozen = {u["user_id"]: u for u in document["manifest"]["users"]}
        self.mapping_index = {u["user_id"]: u for u in mappings["users"]}
        self.controls = {u["user_id"]: u for u in document["controls"]}
        self.prepared = [prepared_from_case(self.case, i) for i in range(500)]
        for p in self.prepared:
            p["method_proposed"] = "final_qwen3_feature_only"
            p["prompt_sha256"] = "f" * 64
            p["prompt"] = "Invented-only alias ranked by three synthetic features"
        self.patches = [
            patch.object(batch, "PRIVATE_ROOT", self.root),
            patch.object(batch, "require_real_approval"),
            patch.object(batch, "checked_policy_file", return_value=self.policy),
            patch.object(batch, "verify_snapshot_bytes", return_value={
                "snapshot_revision": batch.MODEL_REVISION,
                "inventory_file_sha256": batch.PINNED_MODEL_INVENTORY_SHA256,
                "file_count": 9, "total_bytes": 8060896617,
            }),
            patch.object(batch, "load_a0_inputs", return_value=(
                object(), self.input_document, self.mappings,
                self.frozen, self.mapping_index, self.controls,
            )),
            patch.object(batch, "source_byte_pins", return_value={"test": "a"*64}),
            patch.object(batch, "prepare_user", side_effect=lambda _b,i:self.prepared[i]),
            patch.object(batch, "Executor", FakeExecutor),
        ]
        for p in self.patches:
            p.start()
            self.addCleanup(p.stop)

    def run_batch(self, name, count):
        return batch.run_frozen_a0(
            bundle_dir="/invented", mappings_path="/invented",
            policy_path="/invented", model_inventory_path="/invented",
            snapshot=self.snapshot,
            output_dir=self.root/name,
            authorization_reference=batch.OWNER_APPROVAL_REFERENCE,
            max_users=count, timeout_seconds=1,
        )

    def test_single_user_diagnostic_stores_only_one_terminal_attempt(self):
        FakeExecutor.fail_at = None
        report = self.run_batch("a0-official-diagnostic", 1)
        self.assertEqual(report["users_accounted_for"], 1)
        self.assertFalse(report["complete_submission"])
        self.assertEqual(report["prediction_rows_written"], 0)
        self.assertTrue((self.root/"a0-official-diagnostic"/"user-000"/"native_outcome.json").exists())
        self.assertFalse((self.root/"a0-official-diagnostic"/"predictions.csv").exists())

    def test_all_500_users_full_independent_acceptance(self):
        FakeExecutor.fail_at = None
        report = self.run_batch("a0-official-complete", 500)
        self.assertEqual(report["users_served"], 500)
        self.assertEqual(report["prediction_rows"], 5000)
        self.assertTrue(report["complete_submission"])
        folder = self.root/"a0-official-complete"
        with (folder/"predictions.csv").open(newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 5000)
        self.assertTrue(all(row["method"] == "final_qwen3_feature_only" for row in rows))
        self.assertEqual(len(json.loads((folder/"attempts.json").read_text())["records"]), 500)
        self.assertEqual((folder/"ledger.json").stat().st_mode & 0o777, 0o600)
        self.assertEqual(folder.stat().st_mode & 0o777, 0o700)
        self.assertNotIn("SYN_USER_", json.dumps(report))

    def test_final_independent_rejection_preserves_500_receipts(self):
        FakeExecutor.fail_at = None
        with patch.object(
            batch.independent, "validate_saved",
            side_effect=ValueError("invented independent rejection"),
        ):
            with self.assertRaisesRegex(ValueError, "invented independent rejection"):
                self.run_batch("a0-official-audit-reject", 500)
        folder = self.root / "a0-official-audit-reject"
        ledger = json.loads((folder / "ledger.json").read_text())
        self.assertEqual(ledger["terminal_records"], 500)
        self.assertEqual(ledger["phase"], "final_audit_or_publication_failed")
        self.assertEqual(ledger["final_failure_stage"], "independent_acceptance")
        self.assertEqual(ledger["last_exception_type"], "ValueError")
        self.assertFalse(ledger["independent_complete"])
        self.assertIsNotNone(ledger["finished_at"])
        self.assertFalse((folder / "attempts.json").exists())
        self.assertFalse((folder / "predictions.csv").exists())
        self.assertTrue((folder / "user-499" / "native_outcome.json").is_file())

    def test_final_predictions_write_failure_is_not_success_or_rerun(self):
        FakeExecutor.fail_at = None
        actual_open = batch.os.open

        def refuse_predictions(path, flags, mode=0o777):
            if Path(path).name == "predictions.csv":
                raise OSError("invented output I/O failure")
            return actual_open(path, flags, mode)

        with patch.object(batch.os, "open", side_effect=refuse_predictions):
            with self.assertRaisesRegex(OSError, "invented output I/O failure"):
                self.run_batch("a0-official-publish-fail", 500)
        folder = self.root / "a0-official-publish-fail"
        ledger = json.loads((folder / "ledger.json").read_text())
        self.assertEqual(ledger["terminal_records"], 500)
        self.assertEqual(ledger["phase"], "final_audit_or_publication_failed")
        self.assertEqual(ledger["final_failure_stage"], "predictions_publication")
        self.assertTrue(ledger["attempts_file_present"])
        self.assertFalse(ledger["predictions_file_present"])
        self.assertFalse(ledger["independent_complete"])
        self.assertTrue((folder / "attempts.json").is_file())
        self.assertFalse((folder / "predictions.csv").exists())
        self.assertTrue((folder / "user-499" / "receipt.json").is_file())

    def test_stop_at_timeout_no_resume_or_fabricated_predictions(self):
        FakeExecutor.fail_at = 2
        report = self.run_batch("a0-official-timeout", 500)
        self.assertFalse(report["complete_submission"])
        self.assertEqual(report["users_accounted_for"], 3)
        self.assertEqual(report["unserved_users"], 1)
        folder = self.root/"a0-official-timeout"
        self.assertFalse((folder/"predictions.csv").exists())
        self.assertFalse((folder/"user-003").exists())
        self.assertTrue((folder/"user-002"/"native_outcome.json").exists())
        self.assertEqual(json.loads((folder/"ledger.json").read_text())["phase"],
                         "stopped_incomplete")

    def test_directory_refusal_no_overwrite(self):
        FakeExecutor.fail_at = None
        self.run_batch("a0-official-existing", 1)
        with self.assertRaisesRegex(ValueError, "fresh owner-private"):
            self.run_batch("a0-official-existing", 1)

    def test_unauthorized_and_invalid_cohort_size(self):
        with patch.object(batch, "require_real_approval",
                          side_effect=PermissionError("no owner authorization")):
            with self.assertRaisesRegex(PermissionError, "no owner authorization"):
                self.run_batch("a0-official-denied", 1)
            self.assertFalse((self.root/"a0-official-denied").exists())
        with self.assertRaisesRegex(ValueError, "Only 1-user"):
            self.run_batch("a0-official-invalid", 2)


if __name__ == "__main__":
    unittest.main()
