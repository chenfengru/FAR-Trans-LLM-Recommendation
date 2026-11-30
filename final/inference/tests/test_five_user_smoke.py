"""Five-user fail-closed orchestration tests without importing MLX."""
import csv
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from final.inference.three_feature_smoke import run as actual_single_user_run

from final.inference.five_user_smoke import run
from individual.xiayuqi.final_integration.fixture import make_fixture
from final.inference.executor import atomic_json


def mocked_run_factory(fallback_index=None, failure_index=None, bad_csv_index=None):
    observed = []
    fixture, _ = make_fixture()

    def run_one(output, snapshot, timeout, executor, user_index):
        observed.append(user_index)
        output = Path(output)
        output.mkdir(parents=True, exist_ok=False)
        user = fixture["users"][user_index]
        if user_index == failure_index:
            atomic_json(output / "receipt.json", {
                "status": "error", "attempts": [{"status": "error", "operational_failure": True}]})
            raise RuntimeError("mock_operational_failure")
        fallback = user_index == fallback_index
        ids = user["control_top10"] if fallback else user["candidate_ids"][:10]
        if user_index == bad_csv_index:
            ids = [ids[0]] * 10
        csv_buffer = io.StringIO(newline="")
        writer = csv.writer(csv_buffer)
        writer.writerow(["method", "user_id", "rank", "ISIN"])
        writer.writerows(("synthetic_qwen3_top50_three_features", user["user_id"], i + 1, asset)
                         for i, asset in enumerate(ids))
        (output / "synthetic_top50_predictions.csv").write_text(csv_buffer.getvalue(), encoding="utf-8")
        state = {"status": "completed", "attempts": [{
            "status": "completed", "operational_failure": False,
            "method_accepted": not fallback, "fallback_used": fallback,
            "termination_confirmed": True, "generated_tokens": 40,
            "elapsed_seconds": .01}]}
        atomic_json(output / "receipt.json", state)
        return state
    return run_one, observed


class FiveUserSmokeTests(unittest.TestCase):
    def execute(self, **kwargs):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "batch"
            fake, observed = mocked_run_factory(**kwargs)
            error = None
            try:
                run(out, snapshot="invented", timeout=1, run_one_user=fake, executor=object())
            except (RuntimeError, ValueError) as exc:
                # Both operational failures and rejected prediction CSVs are
                # expected fail-closed paths; assert their persisted receipts.
                error = str(exc)
            batch = json.loads((out / "batch_receipt.json").read_text())
            combined = out / "synthetic_five_user_predictions.csv"
            rows = list(csv.DictReader(combined.open(newline=""))) if combined.exists() else None
            per_user = [p.is_file() for p in (out / f"user_{i:02d}" / "receipt.json" for i in range(5))]
            return batch, rows, observed, error, per_user

    def test_actual_single_user_projection_accepted_by_batch(self):
        class MockExecutor:
            def run(self, state_path, identity, snapshot, prompt, timeout, **kwargs):
                return {"status": "completed", "failure_reason": None,
                        "state": {"identity": identity, "phase": "finished",
                                  "raw": json.dumps([f"C{i:02d}" for i in range(1, 11)]),
                                  "complete": True, "generated_tokens": 40},
                        "termination_confirmed": True, "exitcode": 0}

        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "batch"
            with patch("final.inference.three_feature_smoke.discover",
                       side_effect=lambda root, backend: {}):
                receipt = run(output, snapshot="synthetic_model", timeout=1,
                              executor=MockExecutor(), run_one_user=actual_single_user_run)
            self.assertEqual(receipt["status"], "completed")
            self.assertEqual(receipt["completed_users"], 5)
            self.assertEqual(receipt["accepted_users"], 5)
            self.assertEqual(receipt["fallback_users"], 0)
            self.assertEqual(receipt["prediction_rows"], 50)
            for i in range(5):
                child = json.loads((output / f"user_{i:02d}" / "receipt.json").read_text())
                self.assertIs(child["attempts"][0]["operational_failure"], False)

    def test_five_completed_independent_users_and_50_rows(self):
        batch, rows, indices, error, files = self.execute()
        self.assertIsNone(error)
        self.assertEqual(indices, list(range(5)))
        self.assertEqual(files, [True] * 5)
        self.assertEqual(batch["status"], "completed")
        self.assertEqual(batch["completed_users"], 5)
        self.assertEqual(batch["accepted_users"], 5)
        self.assertEqual(batch["fallback_users"], 0)
        self.assertEqual(len(rows), 50)
        self.assertEqual(len(set(x["user_id"] for x in rows)), 5)

    def test_format_fallback_is_counted_not_mislabeled_as_accepted(self):
        batch, rows, indices, error, _ = self.execute(fallback_index=2)
        self.assertIsNone(error)
        self.assertEqual(batch["status"], "completed")
        self.assertEqual(batch["accepted_users"], 4)
        self.assertEqual(batch["fallback_users"], 1)
        self.assertEqual(len(rows), 50)

    def test_operational_failure_stops_dispatch_and_no_combined_csv(self):
        batch, rows, indices, error, files = self.execute(failure_index=2)
        self.assertIn("mock_operational_failure", error)
        self.assertEqual(indices, [0, 1, 2])
        self.assertEqual(files, [True, True, True, False, False])
        self.assertIsNone(rows)
        self.assertEqual(batch["status"], "partial_failed")
        self.assertEqual(batch["completed_users"], 2)
        self.assertEqual(batch["users"][2]["status"], "error")

    def test_duplicate_original_assets_fail_closed_without_combined(self):
        batch, rows, indices, error, _ = self.execute(bad_csv_index=3)
        self.assertIn("Out-of-pool/duplicate", error)
        self.assertEqual(indices, [0, 1, 2, 3])
        self.assertIsNone(rows)
        self.assertEqual(batch["status"], "partial_failed")
        self.assertEqual(batch["completed_users"], 3)


if __name__ == "__main__":
    unittest.main()
