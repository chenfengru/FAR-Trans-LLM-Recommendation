"""Synthetic-only six-method evaluation, pairing, accounting and timing evidence."""
import copy
import csv
import hashlib
import json
import math
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from audit_coverage import generate
import evaluate_runs as evaluator
from evaluate_runs import (BASELINES, PAIR_TIE_TOLERANCE, evaluate_artifacts, paired_comparisons,
                           phase_timings, validate_events, validate_private_output)
from feature_interface_v2 import historical_protocol


class PairedCalculationTests(unittest.TestCase):
    def setUp(self):
        self.users = ["toy-a", "toy-b", "toy-empty"]
        self.truth = {"toy-a": {"A"}, "toy-b": {"B"}, "toy-empty": set()}
        values = {"Popularity": [0.2, 0.4, 0], "CBF": [0.4, 0.4, 0],
                  "Latest buy": [0.2, 0.2, 0], "Latest buy or sell": [0.8, 0.2, 0],
                  "Deterministic control": [0.5, 0.5, 0], "LLM": [0.75, 0.25, 0]}
        self.scores = {name: dict(zip(self.users, scores)) for name, scores in values.items()}

    def test_fifteen_pairs_direction_and_empty_truth_denominators(self):
        pairs, private = paired_comparisons(self.users, self.truth, self.scores)
        self.assertEqual(len(pairs), 15)
        self.assertEqual(len(private), 45)
        primary = next(p for p in pairs if p["method"] == "LLM" and p["comparator"] == "Deterministic control")
        self.assertEqual(primary["all_users"], {"users": 3, "mean_difference": 0, "wins": 1, "ties": 1, "losses": 1})
        self.assertEqual(primary["nonempty_truth_users"], {"users": 2, "mean_difference": 0, "wins": 1, "ties": 0, "losses": 1})
        other = next(p for p in pairs if p["method"] == "LLM" and p["comparator"] == "Popularity")
        self.assertAlmostEqual(other["all_users"]["mean_difference"], 0.4 / 3)
        self.assertAlmostEqual(other["nonempty_truth_users"]["mean_difference"], 0.2)

    def test_classification_tolerance_does_not_round_the_mean(self):
        delta = PAIR_TIE_TOLERANCE / 2
        self.scores = {"control": dict(zip(self.users, [0.5, 0.5, 0])),
                       "llm": dict(zip(self.users, [0.5 + delta, 0.5, 0]))}
        pairs, _ = paired_comparisons(self.users, self.truth, self.scores)
        self.assertEqual(pairs[0]["all_users"]["ties"], 3)
        self.assertGreater(pairs[0]["all_users"]["mean_difference"], 0)

    def test_no_nonempty_users_reports_null_not_invented_zero(self):
        truth = {uid: set() for uid in self.users}
        scores = {"a": dict.fromkeys(self.users, 0), "b": dict.fromkeys(self.users, 0)}
        pair = paired_comparisons(self.users, truth, scores)[0][0]
        self.assertIsNone(pair["nonempty_truth_users"]["mean_difference"])
        self.assertEqual(pair["nonempty_truth_users"]["users"], 0)
        self.assertEqual(pair["all_users"]["ties"], 3)

    def test_pairing_rejects_missing_reordered_or_nonzero_empty_user(self):
        for mode in ("missing", "reordered", "empty"):
            scores = copy.deepcopy(self.scores)
            if mode == "missing":
                scores["LLM"].pop(self.users[-1])
            elif mode == "reordered":
                scores["LLM"] = dict(reversed(list(scores["LLM"].items())))
            else:
                scores["LLM"][self.users[-1]] = 1
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                paired_comparisons(self.users, self.truth, scores)


class OutcomeAndTimingTests(unittest.TestCase):
    def setUp(self):
        self.users = ["native", "fence", "invalid", "transport"]
        self.digest = "a" * 64
        self.events = [{"user_id": uid, "protocol_hash": self.digest,
                        "raw_output_valid": True, "parsed_output_valid": True,
                        "parsing_operations": [], "failed": False, "repaired": False, "fallback": None}
                       for uid in self.users]
        self.events[1].update(raw_output_valid=False, parsing_operations=["markdown_fence_extraction"], repaired=True)
        self.events[2].update(raw_output_valid=False, parsed_output_valid=False, failed=True, fallback="deterministic_control")
        self.events[3].update(raw_output_valid=False, parsed_output_valid=False, failed=True, fallback="cbf")

    def test_native_valid_parsing_failure_and_fallback_are_distinct(self):
        result = validate_events(self.events, self.users, self.digest, [{"user_id": "transport"}], 2)
        self.assertEqual(result["originally_valid_llm_outputs"], 1)
        self.assertEqual(result["valid_after_allowed_parsing"], 2)
        self.assertEqual(result["parsing_operation_cases"], 1)
        self.assertEqual(result["failed_cases"], 2)
        self.assertEqual(result["deterministic_control_fallback_cases"], 1)
        self.assertEqual(result["cbf_fallback_cases"], 1)
        self.assertFalse(self.events[1]["failed"])

    def test_v2_rejects_unsupported_operations_and_contradictions(self):
        for mutation in ("first-ten", "native-extraction", "unlogged", "no-fallback", "failed-parse"):
            events = copy.deepcopy(self.events)
            if mutation == "first-ten":
                events[1]["parsing_operations"] = ["take_first_ten"]
            elif mutation == "native-extraction":
                events[1]["raw_output_valid"] = True
            elif mutation == "unlogged":
                events[1]["parsing_operations"] = []
            elif mutation == "no-fallback":
                events[2]["fallback"] = None
            else:
                events[2]["failed"] = False
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                validate_events(events, self.users, self.digest, [], 2)

    def test_legacy_flags_never_invent_original_validity(self):
        events = [{"user_id": uid, "protocol_hash": self.digest, "failed": False,
                   "repaired": False, "fallback": None} for uid in self.users]
        result = validate_events(events, self.users, self.digest, [], 1)
        self.assertIsNone(result["originally_valid_llm_outputs"])
        self.assertIsNone(result["parsing_operations_total"])

    def timing_fixture(self, root):
        evidence = root / "timing-source.json"
        evidence.write_text(json.dumps({"generation": 12.0, "score": 3.0}), encoding="utf-8")
        digest = hashlib.sha256(evidence.read_bytes()).hexdigest()
        fields = {"scope": "whole_run", "evidence_file": evidence.name, "evidence_sha256": digest,
                  "measurement_description": "Synthetic timer with an explicitly defined phase"}
        return {"timing_schema_version": 2, "timings": {
            "inference": {**fields, "seconds": 12.0, "seconds_json_pointer": "/generation",
                          "scope": "method_specific", "method": "custom"},
            "scoring": {**fields, "seconds": 3.0, "seconds_json_pointer": "/score"}}}

    def test_phase_times_are_separate_evidence_bound_and_method_scoped(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            metadata = self.timing_fixture(root)
            result = phase_timings(metadata, "custom", root)
            self.assertEqual(result["inference"]["seconds"], 12)
            self.assertEqual(result["scoring"]["seconds"], 3)
            self.assertIsNone(result["legacy_unclassified"]["seconds"])
            self.assertIsNone(phase_timings(metadata, "cbf", root)["inference"]["seconds"])

    def test_bad_timing_hash_pointer_value_or_escape_is_rejected(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            for mutation in ("hash", "pointer", "value", "escape"):
                metadata = self.timing_fixture(root)
                measurement = metadata["timings"]["inference"]
                if mutation == "hash":
                    measurement["evidence_sha256"] = "0" * 64
                elif mutation == "pointer":
                    measurement["seconds_json_pointer"] = "/missing"
                elif mutation == "value":
                    measurement["seconds"] = 99
                else:
                    measurement["evidence_file"] = "../outside.json"
                with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                    phase_timings(metadata, "custom", root)

    def test_legacy_elapsed_is_unclassified_not_llm_or_scoring_time(self):
        result = phase_timings({"whole_run_elapsed_seconds": 4.0}, "custom", Path("."))
        self.assertEqual(result["legacy_unclassified"]["seconds"], 4)
        self.assertIsNone(result["inference"]["seconds"])
        self.assertIsNone(result["scoring"]["seconds"])
        with self.assertRaises(ValueError):
            phase_timings({"timings": {}}, "custom", Path("."))


class ExplicitPathIntegrationTests(unittest.TestCase):
    """A complete miniature schema with 100 invented users and one invented label."""
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.data = self.root / "independent-data-path"
        self.data.mkdir()
        assets = [{"ISIN": f"A{i:03}", "assetName": f"A{i:03}", "assetCategory": "Stock",
                   "timestamp": "2021-05-01"} for i in range(60)]
        profiles = [{"customerID": f"U{i:03}", "timestamp": "2021-05-01"} for i in range(100)]
        buys = [{"customerID": row["customerID"], "ISIN": "A000", "transactionID": str(i + 1),
                 "transactionType": "Buy", "timestamp": "2021-05-31"} for i, row in enumerate(profiles)]
        buys += [{"customerID": "U000", "ISIN": "A001", "transactionID": "999",
                  "transactionType": "Buy", "timestamp": "2021-06-02"}]
        prices = [{"ISIN": row["ISIN"], "timestamp": "2021-05-01", "closePrice": "1"} for row in assets]
        for filename, rows in (("asset_information.csv", assets), ("customer_information.csv", profiles),
                                ("transactions.csv", buys), ("close_prices.csv", prices)):
            with (self.data / filename).open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
        self.users, self.contexts, _, eligible, _ = generate(self.data, "2021-06-01")
        self.protocol = historical_protocol(self.data, self.users, eligible)
        self.fallback_user, self.parsing_user = [uid for uid in self.users if uid != "U000"][:2]
        document = {"schema_version": 1, "protocol_hash": self.protocol["protocol_hash"],
                    "cutoff_exclusive": "2021-06-01", "users": []}
        for uid in self.users:
            ids = [a["id"] for a in self.contexts[uid]["candidate_assets"]]
            document["users"].append({"user_id": uid, "candidate_ids": ids,
                "feature_rows": [{"candidate_id": isin, "prior_asset_buys": int(isin == "A000"),
                                  "category_affinity": 1.0, "normalized_popularity": float(isin == "A000")}
                                 for isin in ids]})
        self.manifest = self.root / "input-features.json"
        self.manifest.write_text(json.dumps(document), encoding="utf-8")
        self.manifest_sha = hashlib.sha256(self.manifest.read_bytes()).hexdigest()
        self.baseline = self.write_run("baseline")
        self.control = self.write_run("control")
        self.llm = self.write_run("llm")

    def write_run(self, kind):
        directory = self.root / f"separate-{kind}-path"
        directory.mkdir()
        (directory / "protocol.json").write_text(json.dumps(self.protocol), encoding="utf-8")
        (directory / "contexts.jsonl").write_text("".join(json.dumps(self.contexts[uid]) + "\n" for uid in self.users), encoding="utf-8")
        methods = BASELINES + (("custom",) if kind != "baseline" else ())
        per_user, predictions = [], []
        for uid in self.users:
            ids = [a["id"] for a in self.contexts[uid]["candidate_assets"]]
            for method in methods:
                ranking = ids[:10]
                if method == "custom" and (kind == "control" or uid == self.fallback_user):
                    ranking = ["A001", "A000", *ids[2:10]]
                elif method == "custom":
                    ranking = ["A000", "A002", "A001", *ids[3:10]]
                score = 0.0 if uid != "U000" else (
                    1 / math.log2(3) if method in BASELINES else (1.0 if kind == "control" else 0.5))
                per_user.append({"user_id": uid, "method": method, "relevant_count": int(uid == "U000"), "ndcg_at_10": score})
                predictions.extend({"method": method, "user_id": uid, "rank": rank, "ISIN": isin}
                                   for rank, isin in enumerate(ranking, start=1))
        for name, rows in (("per_user.csv", per_user), ("predictions.csv", predictions)):
            with (directory / name).open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
        metrics = {}
        for method in methods:
            value = 1 / math.log2(3) if method in BASELINES else (1.0 if kind == "control" else 0.5)
            metrics[method] = {"users": 100, "nonempty_truth_users": 1, "empty_truth_users": 99,
                               "ndcg_at_10": value / 100, "ndcg_at_10_nonempty": value}
        (directory / "metrics.json").write_text(json.dumps({"protocol_hash": self.protocol["protocol_hash"],
            "methods": metrics, "custom_failures": []}), encoding="utf-8")
        if kind != "baseline":
            events = []
            for uid in self.users:
                event = {"user_id": uid, "protocol_hash": self.protocol["protocol_hash"],
                         "failed": False, "repaired": False, "fallback": None}
                if kind == "llm":
                    event.update(raw_output_valid=True, parsed_output_valid=True, parsing_operations=[])
                    if uid == self.parsing_user:
                        event.update(raw_output_valid=False, repaired=True, parsing_operations=["markdown_fence_extraction"])
                    if uid == self.fallback_user:
                        event.update(raw_output_valid=False, parsed_output_valid=False, failed=True, fallback="deterministic_control")
                events.append(event)
            (directory / "evaluation-events.jsonl").write_text("".join(json.dumps(row) + "\n" for row in events), encoding="utf-8")
            metadata = {"protocol_hash": self.protocol["protocol_hash"], "manifest_sha256": self.manifest_sha}
            if kind == "llm":
                metadata["event_schema_version"] = 2
                metadata.update(OutcomeAndTimingTests.timing_fixture(self, directory))
            (directory / "evaluation-run.json").write_text(json.dumps(metadata), encoding="utf-8")
        return directory

    def evaluate(self, **changes):
        options = {"data_dir": self.data, "baseline_run": self.baseline, "control_run": self.control,
                   "llm_run": self.llm, "feature_manifest": self.manifest, "feature_manifest_sha256": self.manifest_sha}
        options.update(changes)
        with patch.dict(os.environ, {"PYTHONHASHSEED": "0"}):
            return evaluate_artifacts(**options)

    def test_six_methods_custom_data_paths_pairing_and_accounting(self):
        summary, private = self.evaluate()
        self.assertEqual(len(summary["rows"]), 6)
        self.assertEqual(len(summary["paired_comparisons"]), 15)
        self.assertEqual(len(private), 1500)
        primary = next(p for p in summary["paired_comparisons"] if p["method"] == "LLM" and p["comparator"] == "Deterministic control")
        self.assertAlmostEqual(primary["all_users"]["mean_difference"], -0.005)
        self.assertEqual(primary["all_users"]["ties"], 99)
        self.assertEqual(primary["nonempty_truth_users"]["mean_difference"], -0.5)
        llm = summary["rows"][-1]
        self.assertEqual((llm["originally_valid_llm_outputs"], llm["valid_after_allowed_parsing"]), (98, 99))
        self.assertEqual((llm["parsing_operation_cases"], llm["failed_cases"], llm["deterministic_control_fallback_cases"]), (1, 1, 1))
        self.assertEqual(llm["phase_timings"]["inference"]["seconds"], 12)
        self.assertEqual(llm["phase_timings"]["scoring"]["seconds"], 3)
        self.assertNotIn('"user_id"', json.dumps(summary))

    def test_source_line_ending_change_is_not_bypassed(self):
        path = self.data / "transactions.csv"
        path.write_bytes(path.read_bytes().replace(b"\r\n", b"\n"))
        with self.assertRaisesRegex(ValueError, "Source CSV hash differs"):
            self.evaluate()

    def test_control_protocol_difference_rejected_even_if_resealed(self):
        path = self.control / "protocol.json"
        protocol = json.loads(path.read_text())
        protocol["other_runtime"] = True
        protocol["protocol_hash"] = hashlib.sha256(json.dumps({k: v for k, v in protocol.items() if k != "protocol_hash"}, sort_keys=True).encode()).hexdigest()
        path.write_text(json.dumps(protocol), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Full protocol differs"):
            self.evaluate()

    def test_manifest_binding_and_legacy_llm_accounting_are_required(self):
        with self.assertRaisesRegex(ValueError, "feature-manifest"):
            self.evaluate(feature_manifest=None, feature_manifest_sha256=None)
        path = self.llm / "evaluation-run.json"
        original = json.loads(path.read_text())
        bad = dict(original, manifest_sha256="0" * 64)
        path.write_text(json.dumps(bad), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "same feature manifest"):
            self.evaluate()
        original.pop("event_schema_version")
        path.write_text(json.dumps(original), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "event_schema_version=2"):
            self.evaluate()

    def test_cross_run_provided_baseline_drift_rejected(self):
        path = self.control / "predictions.csv"
        with path.open(newline="", encoding="utf-8") as stream:
            rows = list(csv.DictReader(stream))
        selected = [row for row in rows if row["method"] == "popularity" and row["user_id"] == self.users[0]]
        selected[2]["ISIN"], selected[3]["ISIN"] = selected[3]["ISIN"], selected[2]["ISIN"]
        with path.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        with self.assertRaisesRegex(ValueError, "baselines changed"):
            self.evaluate()

    def test_baseline_only_marks_custom_not_run_without_fabricated_pairs(self):
        summary, private = self.evaluate(control_run=None, llm_run=None, feature_manifest=None, feature_manifest_sha256=None)
        self.assertEqual(summary["not_run_methods"], ["Deterministic control", "LLM"])
        self.assertEqual(len(summary["paired_comparisons"]), 6)
        self.assertEqual(len(private), 600)
        self.assertTrue(all(row["runtime"]["seconds"] is None for row in summary["rows"][:4]))

    def test_cli_explicit_paths_private_outputs_and_no_overwrite(self):
        output = self.root / "private-results"
        script = Path(__file__).with_name("evaluate_runs.py")
        command = [sys.executable, "-B", str(script), "--data-dir", str(self.data),
                   "--baseline-run", str(self.baseline), "--control-run", str(self.control), "--llm-run", str(self.llm),
                   "--feature-manifest", str(self.manifest), "--feature-manifest-sha256", self.manifest_sha,
                   "--output-dir", str(output)]
        completed = subprocess.run(command, env=dict(os.environ, PYTHONHASHSEED="0"), capture_output=True, text=True, timeout=30)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertNotIn("U000", completed.stdout)
        summary = json.loads((output / "summary.json").read_text())
        self.assertEqual(summary["pairs_available"], 15)
        private = [json.loads(line) for line in (output / "paired-per-user.jsonl").read_text().splitlines()]
        self.assertEqual(len(private), 1500)
        self.assertIn("user_id", private[0])
        with self.assertRaisesRegex(ValueError, "output exists"):
            validate_private_output(output)

    def test_incomplete_llm_contract_is_rejected_before_label_scan(self):
        path = self.llm / "evaluation-run.json"
        metadata = json.loads(path.read_text())
        metadata.pop("event_schema_version")
        path.write_text(json.dumps(metadata), encoding="utf-8")
        with patch.object(evaluator, "future_truth") as labels:
            with self.assertRaisesRegex(ValueError, "event_schema_version=2"):
                self.evaluate()
            labels.assert_not_called()

    def test_source_mutation_during_evaluation_rejected_without_result(self):
        original = evaluator.future_truth
        def change_after_label_read(*args, **kwargs):
            result = original(*args, **kwargs)
            path = self.data / "transactions.csv"
            path.write_bytes(path.read_bytes() + b"\n")
            return result
        with patch.object(evaluator, "future_truth", side_effect=change_after_label_read):
            with self.assertRaisesRegex(ValueError, "Source files changed during evaluation"):
                self.evaluate()

    def test_timing_evidence_mutation_during_evaluation_rejected(self):
        original = evaluator.future_truth
        def change_timing_after_preflight(*args, **kwargs):
            result = original(*args, **kwargs)
            path = self.llm / "timing-source.json"
            path.write_text(json.dumps({"generation": 99, "score": 3}), encoding="utf-8")
            return result
        with patch.object(evaluator, "future_truth", side_effect=change_timing_after_preflight):
            with self.assertRaisesRegex(ValueError, "Timing evidence file/hash differs"):
                self.evaluate()


if __name__ == "__main__":
    unittest.main()
