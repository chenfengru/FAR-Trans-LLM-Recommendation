"""Fail-closed historical scoring tests using only invented fixtures."""

from copy import deepcopy
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from hw3.analysis import april300_authorized_accuracy as runner
from hw3.analysis.april300_accuracy_handoff import verify_predictions
from hw3.analysis.april300_baselines import BASELINE_METHODS
from hw3.evaluation import checks as c
from hw3.tests.april300_accuracy_fixture import make_case


AUTH_BODY = "Invented authorization text for a test fixture only."


def synthetic_comment():
    issue = "https://api.github.com/repos/chenfengru/FAR-Trans-LLM-Recommendation/issues/27"
    stamp = "2026-11-23T19:34:36Z"
    return {
        "id": 7111799152,
        "user": {"id": 232742402, "login": "chenfengru"},
        "html_url": "https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/27#issuecomment-7111799152",
        "issue_url": issue,
        "created_at": stamp,
        "updated_at": stamp,
        "body": AUTH_BODY,
    }


class AuthorizationTests(unittest.TestCase):
    def verify(self, comment):
        # Substitute only the exact body digest with an invented test value.
        with patch.object(runner, "AUTH_BODY_SHA256", c.sha(AUTH_BODY.encode())):
            return runner.validate_authorization(comment)

    def test_expected_comment_is_accepted_without_mutation(self):
        comment = synthetic_comment()
        before = deepcopy(comment)
        self.verify(comment)
        self.assertEqual(comment, before)

    def test_author_login_and_numeric_account_id_both_required(self):
        for field, fake in (("id", 0), ("login", "SYN-REVIEWER")):
            with self.subTest(field=field), self.assertRaises(c.InputError):
                comment = synthetic_comment()
                comment["user"][field] = fake
                self.verify(comment)

    def test_comment_id_url_and_issue_scope_are_exact(self):
        for field, fake in (("id", 0), ("html_url", "https://example.com/fake"),
                            ("issue_url", "https://example.com/other-issue")):
            with self.subTest(field=field), self.assertRaises(c.InputError):
                self.verify(dict(synthetic_comment(), **{field: fake}))

    def test_edited_or_scope_expanded_comment_is_refused(self):
        variants = (
            {"body": AUTH_BODY + " Permit the official final dataset."},
            {"updated_at": "2026-11-24T19:34:36Z"},
            {"created_at": "2026-11-24T19:34:36Z", "updated_at": "2026-11-24T19:34:36Z"},
        )
        for altered in variants:
            with self.subTest(fields=tuple(altered)), self.assertRaises(c.InputError):
                self.verify(dict(synthetic_comment(), **altered))

    def test_synthetic_comment_does_not_pass_unpatched_authorization(self):
        with self.assertRaises(c.InputError):
            runner.validate_authorization(synthetic_comment())


class AuthorizedHistoricalAccuracyTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.dataset = self.root / "historical"
        self.dataset.mkdir()
        self.output = self.root / "new-output"
        raw, pins = make_case(self.dataset)
        self.predictions = verify_predictions(*raw, pins=pins)
        self.original_csvs = {p.name: p.read_bytes() for p in self.dataset.iterdir()}
        self.csv_pins = {name: c.sha(raw) for name, raw in self.original_csvs.items()}

    def test_all_four_raw_bytes_match_immutable_pins(self):
        self.assertEqual(set(self.csv_pins), {"asset_information.csv", "close_prices.csv",
                                             "customer_information.csv", "transactions.csv"})
        self.assertEqual(runner.verify_csv_sources(self.dataset, self.csv_pins), self.csv_pins)
        with self.assertRaises(c.InputError):
            runner.verify_csv_sources(self.dataset, {key: value for key, value in self.csv_pins.items()
                                                    if key != "close_prices.csv"})
        for name in self.csv_pins:
            with self.subTest(name=name), self.assertRaises(c.InputError):
                runner.verify_csv_sources(self.dataset, dict(self.csv_pins, **{name: "0" * 64}))

    def test_line_ending_rewrite_cannot_silently_match_a_raw_pin(self):
        path = self.dataset / "transactions.csv"
        raw = self.original_csvs[path.name]
        self.assertIn(b"\r\n", raw)
        replacement = raw.replace(b"\r\n", b"\n")
        path.write_bytes(replacement)
        with self.assertRaises(c.InputError):
            runner.verify_csv_sources(self.dataset, self.csv_pins)
        self.assertEqual(path.read_bytes(), replacement)

    def test_linked_history_directory_and_same_bytes_linked_csv_are_refused(self):
        alias = self.root / "linked-history"
        alias.symlink_to(self.dataset, target_is_directory=True)
        with self.assertRaises(c.InputError):
            runner.verify_csv_sources(alias, self.csv_pins)
        original = self.dataset / "transactions.csv"
        hidden = self.root / "other-transactions.csv"
        original.rename(hidden)
        original.symlink_to(hidden)
        with self.assertRaises(c.InputError):
            runner.verify_csv_sources(self.dataset, self.csv_pins)

    def test_wrong_source_bytes_abort_before_truth_construction(self):
        path = self.dataset / "asset_information.csv"
        path.write_bytes(self.original_csvs[path.name] + b"\n")
        with patch.object(runner, "build_truth") as adapter:
            with self.assertRaises(c.InputError):
                runner.score_authorized(self.predictions, self.dataset, self.csv_pins)
            adapter.assert_not_called()

    def test_source_change_during_synthetic_scoring_prevents_success(self):
        def score_then_mutate(*args, **kwargs):
            result = actual(*args, **kwargs)
            path = self.dataset / "close_prices.csv"
            path.write_bytes(self.original_csvs[path.name] + b"\n")
            return result

        actual = runner.handoff.evaluate_accuracy
        with patch.object(runner.handoff, "evaluate_accuracy", side_effect=score_then_mutate):
            with self.assertRaisesRegex(c.InputError, "Historical CSV digest differs for close_prices"):
                runner.score_authorized(self.predictions, self.dataset, self.csv_pins)

    def test_historical_guard_allows_only_the_four_pinned_csv_reads(self):
        hook = runner.historical_guard(self.output, self.dataset, self.csv_pins)
        for name in self.csv_pins:
            with self.subTest(name=name):
                hook("open", (str(self.dataset / name), "r", os.O_RDONLY))
        for path in (self.root / "official-final" / "transactions.csv",
                     self.dataset / "hidden.csv", self.root / "historical-elsewhere" / "close_prices.csv",
                     self.root / "truth.json", self.root / "model.safetensors"):
            with self.subTest(path=path.name), self.assertRaises((c.InputError, PermissionError)):
                hook("open", (str(path), "r", os.O_RDONLY))

    def test_historical_guard_denies_network_model_and_outside_writes(self):
        hook = runner.historical_guard(self.output, self.dataset, self.csv_pins)
        hook("open", (str(self.output / "truth-private.json"), "x", os.O_WRONLY | os.O_CREAT))
        cases = (
            ("socket.connect", ()),
            ("import", ("mlx_lm",)),
            ("open", (str(self.dataset / "transactions.csv"), "a", os.O_WRONLY | os.O_APPEND)),
            ("open", (str(self.root / "sealed-inputs.json"), "w", os.O_WRONLY | os.O_TRUNC)),
            ("os.rename", (str(self.dataset / "transactions.csv"), str(self.output / "private.csv"), -1, -1)),
            ("os.mkdir", (str(self.root / "unsafe"), 0o700, -1)),
        )
        for event, args in cases:
            with self.subTest(event=event), self.assertRaises((c.InputError, PermissionError)):
                hook(event, args)

    def test_end_to_end_checks_all_12_methods_full_truth_and_original_fallback(self):
        before = c.canonical((self.predictions.inputs, self.predictions.normalized, self.predictions.native))
        summary, private, truth, baselines = runner.score_authorized(self.predictions, self.dataset, self.csv_pins)
        inputs = self.predictions.inputs
        truth_by_user = c.validate_truth(truth, inputs)
        self.assertEqual(truth["inputs_sha256"], self.predictions.pins["inputs"])
        self.assertEqual(list(truth_by_user), inputs["protocol"]["users"])
        self.assertEqual((summary["users"], summary["nonempty_truth_users"]), (4, 3))
        self.assertEqual(set(summary["methods"]),
                         {*BASELINE_METHODS, "control", "candidate_order", "llm_a0", "llm_a1"})
        self.assertEqual(set(baselines), set(BASELINE_METHODS))
        self.assertEqual(summary["maximum_starter_evaluator_score_difference"], 0)
        self.assertEqual(summary["generated_predictions"], 0)
        first, second, third, empty = private["users"]
        discount = 1 / math.log2(3)
        self.assertAlmostEqual(first["ndcg_at_10"]["llm_a0"], 1 / (1 + discount))
        self.assertAlmostEqual(first["ndcg_at_10"]["llm_a1"], discount / (1 + discount))
        self.assertEqual(second["rankings"]["llm_a1"], second["rankings"]["control"])
        self.assertEqual(summary["native_counts"]["A1"]["status_error"], 1)
        # The invented fixture includes a separate malformed A1 response.
        self.assertEqual(summary["native_counts"]["A1"]["control_fallback"], 2)
        self.assertEqual(summary["strict_invalid_output_categories"]["A1"], {"invalid_json": 1})
        self.assertEqual(third["coverage"]["in_pool_positive_count"], 0)
        self.assertEqual(empty["truth_count"], 0)
        self.assertTrue(all(score == 0 for score in empty["ndcg_at_10"].values()))
        self.assertEqual(c.canonical((self.predictions.inputs, self.predictions.normalized,
                                      self.predictions.native)), before)
        self.assertEqual({p.name: p.read_bytes() for p in self.dataset.iterdir()}, self.original_csvs)

    def test_synthetic_test_attestation_binds_runner_sources(self):
        sources = {"invented-source.py": "0" * 64}
        result = {"python": "3.10.11", "new_tests": 1, "total_tests": 2,
                  "failures": 0, "errors": 0, "skipped": 0, "source_sha256": sources}
        data = b"AUTH_TEST_RESULT " + c.canonical(result)
        path = self.root / "test-log.txt"
        path.write_bytes(data)
        self.assertEqual(runner.verify_test_log(path, c.sha(data), sources), (data, result))
        with self.assertRaises(c.InputError):
            runner.verify_test_log(path, c.sha(data), {"invented-source.py": "f" * 64})
        bad = b"AUTH_TEST_RESULT " + c.canonical(dict(result, failures=1))
        path.write_bytes(bad)
        with self.assertRaises(c.InputError):
            runner.verify_test_log(path, c.sha(bad), sources)

    def test_report_renders_only_aggregate_synthetic_results(self):
        from hw3.analysis.april300_historical_report import render_report

        summary, private, _, _ = runner.score_authorized(self.predictions, self.dataset, self.csv_pins)
        summary.update(preflight="PASS", source_revision="SYNTHETIC", authorization_reference="https://example.invalid",
                       actual_inference_runtime={"initial": 1, "resumed": 1, "active_seconds": 2,
                                                 "model_revision": "SYNTHETIC", "slots_sealed": 8, "workers": {}})
        report = render_report(summary).decode()
        self.assertIn("Top50 oracle", report)
        self.assertIn("10000", report)
        self.assertNotIn(private["users"][0]["user_id"], report)
        self.assertNotIn(private["users"][0]["rankings"]["control"][0], report)

    def test_end_to_end_synthetic_run_with_actual_audit_hook(self):
        # Isolate the permanent interpreter audit hook in a child process.
        script = """
from pathlib import Path
import sys
from hw3.analysis import april300_authorized_accuracy as runner
from hw3.analysis.april300_accuracy_handoff import verify_predictions
from hw3.evaluation import checks as c
from hw3.tests.april300_accuracy_fixture import make_case

output, dataset = map(Path, sys.argv[1:])
output.mkdir()
dataset.mkdir()
raw, pins = make_case(dataset)
predictions = verify_predictions(*raw, pins=pins)
csv_pins = {path.name: c.sha(path.read_bytes()) for path in dataset.iterdir()}
sys.addaudithook(runner.historical_guard(output, dataset, csv_pins))
summary, _, truth, _ = runner.score_authorized(predictions, dataset, csv_pins)
assert len(summary["methods"]) == 12 and summary["users"] == 4
assert summary["generated_predictions"] == 0 and len(truth["users"]) == 4
try:
    (dataset / "transactions.csv").open("ab")
except (c.InputError, PermissionError):
    print("invented CSV score and read-only audit passed")
else:
    raise AssertionError("Audit hook failed to guard CSV bytes")
"""
        proc = subprocess.run(
            [sys.executable, "-B", "-c", script, str(self.output), str(self.root / "new-invented-data")],
            capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout.strip(), "invented CSV score and read-only audit passed")


if __name__ == "__main__":
    unittest.main()
