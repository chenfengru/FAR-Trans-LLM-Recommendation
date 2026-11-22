"""Portable normalized-fixture checks; these are NOT native Journal executions."""
import copy
import contextlib
import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from hw3.evaluation import checks as c
from hw3.evaluation import independent_eval as e
from hw3.evaluation.audit_saved_native import audit_saved_native, IncompleteNativeRun
from hw3.tests.native_status_support import CASES, normalized_fixture, source_pins, NATIVE_REVISION


class IndependentExceptionalStatusTests(unittest.TestCase):
    def test_all_proposed_normalized_status_cases_parse_independently(self):
        for observation in CASES:
            with self.subTest(observation=observation["name"]):
                inputs, attempts, _ = normalized_fixture(observation)
                c.validate_inputs(inputs)
                paired = c.validate_attempts(attempts, inputs)
                self.assertEqual(len(paired), 2 * len(inputs["protocol"]["users"]))
                for record in paired.values():
                    valid, _, _ = c.classify_raw(record, c.ALIASES)
                    self.assertEqual(valid, observation["raw_valid"])

    def test_complete_truncated_json_and_native_completion_are_different_concepts(self):
        # Native completion here is an EXPECTATION read from pinned source, not a measured Journal result.
        for observation in CASES:
            if observation["name"] in ("length_complete", "length_with_eos_complete", "stop_without_eos_complete"):
                inputs, attempts, truth = normalized_fixture(observation)
                summary, _ = e.evaluate(inputs, attempts, truth, bootstrap_resamples=2)
                self.assertFalse(observation["native_complete"])
                self.assertEqual(summary["arms"]["A0"]["raw_valid_count"], len(inputs["users"]))
                self.assertEqual(summary["arms"]["A1"]["control_fallback_count"], 0)

    def test_error_timeout_unknown_and_transport_text_use_control_without_mapping(self):
        for observation in CASES:
            if observation["status"] != "error":
                continue
            with self.subTest(observation=observation["name"]):
                inputs, attempts, truth = normalized_fixture(observation)
                with patch.object(c, "inverse_valid", side_effect=AssertionError("Failure fallback was inverse mapped")):
                    summary, rows = e.evaluate(inputs, attempts, truth, bootstrap_resamples=2)
                self.assertEqual(summary["users"], 4)
                self.assertTrue(all(summary["arms"][a]["raw_invalid_count"] == 4 for a in c.ARMS))
                self.assertTrue(all(r["arms"][a]["asset_ids"] == inputs["users"][i]["control_asset_ids"]
                                    for i, r in enumerate(rows) for a in c.ARMS))

    def test_missing_or_duplicate_pairs_abort_before_truth_or_scoring(self):
        for mode in ("missing", "duplicate"):
            inputs, attempts, _ = normalized_fixture(CASES[0])
            if mode == "missing":
                attempts["records"].pop()
            else:
                attempts["records"].append(copy.deepcopy(attempts["records"][0]))
            before = copy.deepcopy(attempts)
            with patch.object(c, "validate_truth", side_effect=AssertionError("Truth touched before pair validation")), \
                 patch.object(e, "ndcg10", side_effect=AssertionError("Scored incomplete pairs")), \
                 self.assertRaisesRegex(c.InputError, "Missing user-arm|duplicate user-arm"):
                e.evaluate(inputs, attempts, None, bootstrap_resamples=2)
            self.assertEqual(attempts, before)

    def test_no_missing_rows_are_synthesized_from_unknown_native_status(self):
        inputs, attempts, _ = normalized_fixture(CASES[0])
        attempts["records"][0]["status"] = "native-not-reserved"
        with self.assertRaisesRegex(c.InputError, "Unknown normalized attempt status"):
            c.validate_attempts(attempts, inputs)

    def test_matrix_defines_fifteen_users_and_distinct_expected_native_raw_counts(self):
        self.assertEqual(len(CASES), 15)
        self.assertEqual(sum(row["native_complete"] for row in CASES), 5)
        self.assertEqual(sum(row["raw_valid"] for row in CASES), 4)
        self.assertEqual(sum(not row["raw_valid"] for row in CASES), 11)

    def test_pinned_native_and_evaluator_sources_are_unmodified(self):
        root = os.environ.get("HW3_NATIVE_ROOT")
        if not root:
            self.skipTest("Source-only check requires HW3_NATIVE_ROOT; not native Journal execution")
        pins = source_pins(root)
        self.assertEqual(pins["native_revision"], NATIVE_REVISION)
        self.assertIn("hw3/inference/attempt_journal.py", pins["files"]["native"])

    def test_incomplete_saved_directory_is_not_a_native_success(self):
        inputs, _, _ = normalized_fixture(CASES[0])
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(IncompleteNativeRun):
                audit_saved_native(Path(directory), inputs, {})
            with self.assertRaisesRegex(c.InputError, "inventory differs"):
                audit_saved_native(Path(directory), inputs, {"SYN-absent": "0"*64})

    @unittest.skipUnless(os.name == "nt", "Native Windows refusal check only")
    def test_mac_driver_refuses_windows_before_any_native_import_or_artifact_creation(self):
        from hw3.tests.run_native_status_audit import main
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "must-not-exist"
            with contextlib.redirect_stderr(io.StringIO()) as log, self.assertRaises(SystemExit) as result:
                main(["--native-root", "SYN-not-opened", "--output-dir", str(output)])
            self.assertEqual(result.exception.code, 2)
            self.assertIn("UNEXECUTED", log.getvalue())
            self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
