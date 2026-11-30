"""Model-free one-user integration tests; local MLX run is separate."""
import csv
import io
import json
from pathlib import Path
import tempfile
import unittest

from final.inference.three_feature_smoke import run
from individual.xiayuqi.final_integration.fixture import make_fixture
from final.inference.three_feature_adapter import prepare


class FakeExecutor:
    def __init__(self, mode="valid"):
        self.mode = mode
        self.calls = 0

    def run(self, state_path, identity, snapshot, prompt, timeout, **kwargs):
        self.calls += 1
        self.last_prompt = prompt
        self.last_identity = identity
        if self.mode == "failure":
            return {"status": "error", "failure_reason": "mocked_gpu_error",
                    "state": {"phase": "error", "raw": "[", "complete": None},
                    "termination_confirmed": True, "exitcode": 0}
        raw = json.dumps([f"C{i:02d}" for i in range(1, 11)])
        if self.mode == "invalid":
            raw = "[not-json"
        if self.mode == "no_eos":
            complete = False
        else:
            complete = True
        return {"status": "completed", "failure_reason": None,
                "state": {"phase": "finished", "raw": raw, "complete": complete,
                          "rendered_token_ids_sha256": "synthetic_mock_only"},
                "termination_confirmed": True, "exitcode": 0}


class Top50RunnerTests(unittest.TestCase):
    def execute(self, mode):
        with tempfile.TemporaryDirectory() as d:
            output = Path(d) / "single-user"
            executor = FakeExecutor(mode)
            try:
                run(output, snapshot="synthetic_model", timeout=1,
                    executor=executor, discovery=lambda root, backend: {})
            except RuntimeError:
                pass
            receipt = json.loads((output / "receipt.json").read_text())
            csv_path = output / "synthetic_top50_predictions.csv"
            rows = list(csv.DictReader(io.StringIO(csv_path.read_text()))) if csv_path.exists() else None
            return receipt, rows, executor

    def test_real_three_feature_prompt_path_and_original_asset_ids(self):
        receipt, rows, exe = self.execute("valid")
        self.assertEqual(receipt["status"], "completed")
        self.assertEqual(exe.calls, 1)
        self.assertIn("prior_asset_buys", exe.last_prompt)
        self.assertIn("category_affinity", exe.last_prompt)
        self.assertIn("normalized_popularity", exe.last_prompt)
        self.assertNotIn("SYN_ASSET_", exe.last_prompt)
        self.assertEqual(len(rows), 10)
        self.assertEqual([x["rank"] for x in rows], [str(i) for i in range(1, 11)])
        fixture, _ = make_fixture()
        prepared = prepare(fixture)
        self.assertEqual([x["ISIN"] for x in rows],
                         [prepared["inverse"][f"C{i:02d}"] for i in range(1, 11)])
        self.assertTrue(receipt["attempts"][0]["method_accepted"])
        self.assertFalse(receipt["attempts"][0]["fallback_used"])
        self.assertIs(receipt["attempts"][0]["operational_failure"], False)

    def test_invalid_returned_uses_original_space_control(self):
        receipt, rows, _ = self.execute("invalid")
        prepared = prepare(make_fixture()[0])
        self.assertEqual(receipt["status"], "completed")
        self.assertEqual([x["ISIN"] for x in rows], list(prepared["control_top10"]))
        self.assertFalse(receipt["attempts"][0]["strict_raw_valid"])
        self.assertTrue(receipt["attempts"][0]["fallback_used"])

    def test_no_eos_is_valid_syntax_but_control_fallback(self):
        receipt, rows, _ = self.execute("no_eos")
        self.assertTrue(receipt["attempts"][0]["strict_raw_valid"])
        self.assertFalse(receipt["attempts"][0]["native_complete"])
        self.assertFalse(receipt["attempts"][0]["method_accepted"])
        self.assertTrue(receipt["attempts"][0]["fallback_used"])
        self.assertEqual([x["ISIN"] for x in rows], list(prepare(make_fixture()[0])["control_top10"]))

    def test_operational_failure_unserved_no_csv(self):
        receipt, rows, _ = self.execute("failure")
        self.assertEqual(receipt["status"], "error")
        self.assertIsNone(rows)
        self.assertTrue(receipt["attempts"][0]["operational_failure"])
        self.assertFalse(receipt["attempts"][0]["fallback_used"])


if __name__ == "__main__":
    unittest.main()
