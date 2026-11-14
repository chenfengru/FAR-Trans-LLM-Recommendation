"""Reject mismatched or incomplete synthetic runs without dropping difficult users."""
import copy
import csv
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from evaluate_runs import (BASELINES, HERE, markdown, timing, validate_contexts,
                           validate_events, validate_predictions, validate_protocol,
                           validate_run, validate_scores)


def seal(protocol):
    protocol.pop("protocol_hash", None)
    protocol["protocol_hash"] = hashlib.sha256(json.dumps(protocol, sort_keys=True).encode()).hexdigest()
    return protocol


class EvaluatorTests(unittest.TestCase):
    def setUp(self):
        (HERE / "local").mkdir(parents=True, exist_ok=True)
        self.users = [f"synthetic-user-{i:03}" for i in range(100)]
        self.candidates = [f"asset-{i:03}" for i in range(50)]
        self.protocol = seal({
            "users": self.users, "cutoff": "2021-06-01", "end_exclusive": "2021-07-01",
            "candidate_count": 50, "k": 10, "cohort_selection": "warm", "exclude_seen": False,
            "empty_truth_policy": "zero in primary mean; nonempty mean also reported"})
        self.contexts = {uid: {"user_id": uid, "candidate_assets": [{"id": i} for i in self.candidates],
                                "eligible_asset_ids": self.candidates + ["eligible-outside-pool"]}
                         for uid in self.users}
        self.truth = {uid: {"asset-000"} if uid == self.users[0] else set() for uid in self.users}
        self.methods = BASELINES + ("custom",)
        self.prediction_rows = [
            {"method": method, "user_id": uid, "rank": str(rank), "ISIN": isin}
            for uid in self.users for method in self.methods
            for rank, isin in enumerate(self.candidates[:10], start=1)]
        self.scores = [{"user_id": uid, "method": method,
                        "relevant_count": str(int(bool(self.truth[uid]))),
                        "ndcg_at_10": str(float(bool(self.truth[uid])))}
                       for uid in self.users for method in self.methods]
        self.metrics = {"protocol_hash": self.protocol["protocol_hash"], "custom_failures": [],
                        "methods": {m: {"users": 100, "nonempty_truth_users": 1,
                                        "empty_truth_users": 99, "ndcg_at_10": 0.01,
                                        "ndcg_at_10_nonempty": 1.0} for m in self.methods}}
        self.events = [{"user_id": uid, "protocol_hash": self.protocol["protocol_hash"],
                        "failed": False, "fallback": None, "repaired": False} for uid in self.users]

    def predictions(self, rows=None):
        return validate_predictions(rows if rows is not None else self.prediction_rows,
                                    self.users, self.contexts, self.methods)

    def test_valid_predictions_and_empty_users_are_retained(self):
        predictions = self.predictions()
        result = validate_scores(self.scores, self.metrics, self.users, self.methods,
                                 self.truth, predictions)
        self.assertEqual(result["custom"]["empty_truth_users"], 99)
        self.assertEqual(result["custom"]["ndcg_at_10"], 0.01)

    def test_hash_prefix_or_unsealed_protocol_rejected(self):
        for value in (self.protocol["protocol_hash"][:12], "0" * 64):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "protocol_hash"):
                validate_protocol({**self.protocol, "protocol_hash": value})

    def test_resealed_protocol_with_reordered_users_rejected(self):
        changed = copy.deepcopy(self.protocol)
        changed["users"].reverse()
        with self.assertRaisesRegex(ValueError, "user order"):
            validate_protocol(seal(changed), self.protocol)

    def test_fewer_than_100_or_duplicate_users_rejected(self):
        for users in (self.users[:-1], self.users[:-1] + [self.users[0]]):
            with self.subTest(size=len(users)), self.assertRaisesRegex(ValueError, "100 unique"):
                validate_protocol(seal({**self.protocol, "users": users}))

    def test_context_candidate_order_and_user_order_are_checked(self):
        rows = copy.deepcopy(list(self.contexts.values()))
        rows[0]["candidate_assets"].reverse()
        with self.assertRaisesRegex(ValueError, "ordered CBF"):
            validate_contexts(rows, self.users, self.contexts)
        with self.assertRaisesRegex(ValueError, "user order"):
            validate_contexts(list(reversed(list(self.contexts.values()))), self.users, self.contexts)

    def test_missing_empty_user_predictions_rejected(self):
        rows = [r for r in self.prediction_rows if r["user_id"] != self.users[-1]]
        with self.assertRaisesRegex(ValueError, "Missing/extra"):
            self.predictions(rows)

    def test_reordered_prediction_users_rejected(self):
        with self.assertRaisesRegex(ValueError, "users/order"):
            self.predictions(list(reversed(self.prediction_rows)))

    def test_duplicate_prediction_and_invalid_rank_rejected(self):
        rows = copy.deepcopy(self.prediction_rows)
        rows[1]["ISIN"] = rows[0]["ISIN"]
        with self.assertRaisesRegex(ValueError, "unique"):
            self.predictions(rows)
        rows = copy.deepcopy(self.prediction_rows)
        rows[0]["rank"] = "2"
        with self.assertRaisesRegex(ValueError, "rank sequence"):
            self.predictions(rows)

    def test_custom_cannot_use_eligible_asset_outside_pool(self):
        rows = copy.deepcopy(self.prediction_rows)
        next(r for r in rows if r["method"] == "custom")["ISIN"] = "eligible-outside-pool"
        with self.assertRaisesRegex(ValueError, "outside fixed"):
            self.predictions(rows)

    def test_ineligible_prediction_rejected(self):
        rows = copy.deepcopy(self.prediction_rows)
        rows[0]["ISIN"] = "unknown"
        with self.assertRaisesRegex(ValueError, "Ineligible"):
            self.predictions(rows)

    def test_missing_empty_truth_score_rejected(self):
        with self.assertRaisesRegex(ValueError, "empty users"):
            validate_scores(self.scores[:-1], self.metrics, self.users, self.methods,
                            self.truth, self.predictions())

    def test_empty_truth_nonzero_or_aggregate_tampering_rejected(self):
        rows = copy.deepcopy(self.scores)
        rows[-1]["ndcg_at_10"] = "1"
        with self.assertRaisesRegex(ValueError, "per-user nDCG"):
            validate_scores(rows, self.metrics, self.users, self.methods, self.truth, self.predictions())
        metrics = copy.deepcopy(self.metrics)
        metrics["methods"]["custom"]["ndcg_at_10"] = 1
        with self.assertRaisesRegex(ValueError, "ndcg_at_10"):
            validate_scores(self.scores, metrics, self.users, self.methods, self.truth, self.predictions())

    def test_explicit_failure_fallback_repair_counts(self):
        self.events[0].update(failed=True, fallback="cbf")
        self.events[1].update(failed=True, repaired=True)
        result = validate_events(self.events, self.users, self.protocol["protocol_hash"],
                                 [{"user_id": self.users[0], "error": "invalid model output"}])
        self.assertEqual((result["failed_cases"], result["fallback_cases"], result["repaired_cases"]), (2, 1, 1))
        self.assertEqual(result["starter_cbf_fallback_cases"], 1)

    def test_missing_event_or_hidden_starter_fallback_rejected(self):
        with self.assertRaisesRegex(ValueError, "every user"):
            validate_events(self.events[:-1], self.users, self.protocol["protocol_hash"], [])
        with self.assertRaisesRegex(ValueError, "Unreported"):
            validate_events(self.events, self.users, self.protocol["protocol_hash"],
                            [{"user_id": self.users[0], "error": "bad"}])

    def test_fallback_requires_failed_flag_and_full_hash(self):
        self.events[0]["fallback"] = "cbf"
        with self.assertRaisesRegex(ValueError, "failed original"):
            validate_events(self.events, self.users, self.protocol["protocol_hash"], [])
        self.events[0].update(failed=True, protocol_hash="prefix")
        with self.assertRaisesRegex(ValueError, "protocol_hash"):
            validate_events(self.events, self.users, self.protocol["protocol_hash"], [])

    def write_run(self, directory):
        for name, value in (("protocol.json", self.protocol), ("metrics.json", self.metrics),
                            ("evaluation-run.json", {"protocol_hash": self.protocol["protocol_hash"],
                                                     "whole_run_elapsed_seconds": 3.5})):
            (directory / name).write_text(json.dumps(value), encoding="utf-8")
        for name, rows in (("contexts.jsonl", list(self.contexts.values())),
                           ("evaluation-events.jsonl", self.events)):
            (directory / name).write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        for name, rows in (("predictions.csv", self.prediction_rows), ("per_user.csv", self.scores)):
            with (directory / name).open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)

    def test_separate_custom_run_integration_and_claimed_fallback_output(self):
        with tempfile.TemporaryDirectory(dir=HERE / "local") as name:
            directory = Path(name)
            self.write_run(directory)
            result, counts, metadata, _ = validate_run(directory, self.protocol, self.contexts, self.truth, True)
            self.assertEqual(result["custom"]["users"], 100)
            self.assertEqual(counts["failed_cases"], 0)
            self.assertEqual(timing(metadata, "custom")["scope"], "whole run")
            self.events[0].update(failed=True, fallback="cbf")
            custom = [r for r in self.prediction_rows if r["method"] == "custom"]
            custom[1]["ISIN"], custom[2]["ISIN"] = custom[2]["ISIN"], custom[1]["ISIN"]
            self.write_run(directory)
            with self.assertRaisesRegex(ValueError, "fallback does not match"):
                validate_run(directory, self.protocol, self.contexts, self.truth, True)

    def test_timing_not_invented_and_custom_not_run(self):
        self.assertEqual(timing({}, "custom"), {"seconds": None, "scope": "not measured"})
        self.assertEqual(timing({"whole_run_elapsed_seconds": 5}, "cbf")["scope"], "whole run")
        self.assertEqual(timing({"method_elapsed_seconds": {"custom": 2}}, "custom")["scope"], "method-specific")
        for invalid in (-1, float("nan"), True):
            with self.assertRaises(ValueError):
                timing({"whole_run_elapsed_seconds": invalid}, "custom")
        text = markdown({"rows": [{"method": "LLM", "status": "not run"}],
                         "protocol_hash": self.protocol["protocol_hash"], "evaluation_elapsed_seconds": 0})
        self.assertIn("| LLM | not run | —", text)

    def test_deterministic_fallback_requires_matching_control_run(self):
        with tempfile.TemporaryDirectory(dir=HERE / "local") as name:
            directory = Path(name)
            self.events[0].update(failed=True, fallback="deterministic_control")
            self.write_run(directory)
            with self.assertRaisesRegex(ValueError, "Provide control run"):
                validate_run(directory, self.protocol, self.contexts, self.truth, True)
            reference_predictions = self.predictions()
            _, counts, _, _ = validate_run(directory, self.protocol, self.contexts, self.truth,
                                           True, reference_predictions)
            self.assertEqual(counts["deterministic_control_fallback_cases"], 1)
            reference_predictions[(self.users[0], "custom")] = list(reversed(self.candidates[:10]))
            with self.assertRaisesRegex(ValueError, "deterministic fallback does not match"):
                validate_run(directory, self.protocol, self.contexts, self.truth,
                             True, reference_predictions)


if __name__ == "__main__":
    unittest.main()
