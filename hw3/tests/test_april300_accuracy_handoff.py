"""Synthetic integration covering both score implementations and sealed handoff failures."""

from copy import deepcopy
import math
from pathlib import Path
import tempfile
import unittest

from hw3.analysis.april300_accuracy_handoff import evaluate_accuracy, safety_hook, verify_predictions
from hw3.analysis.april300_baselines import BASELINE_METHODS, build_baselines
from hw3.analysis.april300_truth_adapter import build_truth
from hw3.evaluation import checks as c
from hw3.evaluation import paired_statistics
from hw3.tests.april300_accuracy_fixture import make_case


class AprilAccuracyHandoffTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.raw, self.pins = make_case(self.directory)
        self.predictions = verify_predictions(*self.raw, pins=self.pins)
        self.truth = build_truth(self.directory, self.predictions.inputs)
        self.baselines = build_baselines(self.directory, self.predictions.inputs)
        self.summary, self.private = evaluate_accuracy(self.predictions, self.truth, self.baselines)

    def test_hand_worked_full_universe_ndcg_and_common_denominator(self):
        r = self.private["users"][0]
        discount = 1 / math.log2(3)
        self.assertAlmostEqual(r["ndcg_at_10"]["llm_a0"], 1 / (1 + discount))
        self.assertAlmostEqual(r["ndcg_at_10"]["llm_a1"], discount / (1 + discount))
        self.assertEqual(self.summary["users"], 4)
        self.assertEqual(self.summary["nonempty_truth_users"], 3)
        self.assertEqual(self.summary["maximum_starter_evaluator_score_difference"], 0)
        self.assertEqual(set(self.summary["methods"]),
                         {*BASELINE_METHODS, "control", "candidate_order", "llm_a0", "llm_a1"})
        for key in self.summary["methods"]:
            self.assertEqual(self.private["users"][3]["ndcg_at_10"][key], 0)
            self.assertAlmostEqual(self.summary["methods"][key]["ndcg_at_10_all_users"],
                                   self.summary["methods"][key]["ndcg_at_10_nonempty"] * 3 / 4)

    def test_valid_looking_operational_error_uses_original_control(self):
        r = self.private["users"][1]
        self.assertEqual(r["rankings"]["llm_a1"], r["rankings"]["control"])
        self.assertNotEqual(r["rankings"]["candidate_order"], r["rankings"]["control"])
        self.assertIn("interrupted_reservation", r["case_categories"])
        self.assertNotIn("invalid_model_output", r["case_categories"])
        self.assertEqual(r["ndcg_at_10"]["llm_a1"], 1)
        self.assertEqual(self.summary["native_counts"]["A1"]["interrupted_completion_unknown_no_retry"], 1)
        self.assertEqual(self.summary["coverage"]["nonempty_truth_users_with_zero_in_pool_positives"], 1)

    def test_paired_bootstrap_b_10000_and_seed_20261121(self):
        rows = self.private["users"]
        a0, a1 = ([r["ndcg_at_10"][f"llm_{arm}"] for r in rows] for arm in ("a0", "a1"))
        expected = paired_statistics.paired_bootstrap(a0, a1, seed=20261121, resamples=10_000)
        result = self.summary["a1_minus_a0_paired_bootstrap"]["all_users"]
        self.assertEqual(result, expected)
        diffs = self.summary["paired_differences"]["llm_a1_minus_llm_a0"]["all_users"]
        self.assertEqual((diffs["positive"], diffs["negative"], diffs["zero"]), (1, 1, 2))
        self.assertEqual(self.private["case_examples"]["a1_lower_ndcg"], rows[0]["user_id"])
        self.assertEqual(self.private["case_examples"]["a1_higher_ndcg"], rows[1]["user_id"])

    def test_all_three_input_hashes_are_mandatory(self):
        for index, name in enumerate(("inputs", "normalized", "native")):
            with self.subTest(name=name):
                altered = list(self.raw)
                altered[index] += b"\n"
                with self.assertRaisesRegex(c.InputError, f"Prediction {name} checksum"):
                    verify_predictions(*altered, pins=self.pins)

    def test_contract_and_exact_routing_must_match_even_with_recomputed_byte_pin(self):
        bad_contract = dict(self.pins, contract="0" * 64)
        with self.assertRaisesRegex(c.InputError, "Native export contract"):
            verify_predictions(*self.raw, pins=bad_contract)
        for kind in ("duplicate", "missing", "order"):
            with self.subTest(kind=kind):
                attempts = c.loads(self.raw[1])
                if kind == "duplicate":
                    attempts["records"].append(deepcopy(attempts["records"][0]))
                elif kind == "missing":
                    attempts["records"].pop()
                else:
                    attempts["records"].reverse()
                altered = c.canonical(attempts)
                with self.assertRaises(c.InputError):
                    verify_predictions(self.raw[0], altered, self.raw[2],
                                       pins=dict(self.pins, normalized=c.sha(altered)))

    def test_constrained_baseline_must_remain_in_pool(self):
        invalid = deepcopy(self.baselines)
        rank = invalid["starter_cbf_top50"][self.private["users"][0]["user_id"]]
        rank[0] = "SYN-OUTSIDE-POOL"
        with self.assertRaisesRegex(ValueError, "candidate list"):
            evaluate_accuracy(self.predictions, self.truth, invalid)

    def test_unrestricted_accuracy_can_exceed_top50_oracle(self):
        rows = self.private["users"]
        uid = rows[2]["user_id"]  # only positive lies outside the pool
        unrestricted = deepcopy(self.baselines)
        rank = unrestricted["starter_popularity_unrestricted"][uid]
        rank[:] = ["SYN-OUTSIDE-POOL"] + [a for a in rank if a != "SYN-OUTSIDE-POOL"][:9]
        _, private = evaluate_accuracy(self.predictions, self.truth, unrestricted)
        self.assertEqual(private["users"][2]["coverage"]["oracle_top50_ndcg_at_10"], 0)
        self.assertEqual(private["users"][2]["ndcg_at_10"]["starter_popularity_unrestricted"], 1)

    def test_audit_guard_refuses_external_csv_model_and_outcome_paths(self):
        fresh = self.directory.resolve() / "new-analysis"
        synthetic = fresh / "invented-csv"
        hook = safety_hook(fresh, synthetic)
        hook("open", (str(synthetic / "transactions.csv"), "r", 0))
        for name in ("transactions.csv", "model.safetensors", "truth.json"):
            with self.subTest(name=name), self.assertRaises(c.InputError):
                hook("open", (str(fresh.parent / name), "r", 0))
        sealed_only = safety_hook(fresh, None)
        with self.assertRaises(c.InputError):
            sealed_only("open", (str(synthetic / "transactions.csv"), "r", 0))
        with self.assertRaises(PermissionError):
            hook("import", ("mlx",))
        with self.assertRaises(PermissionError):
            hook("socket.connect", ())

    def test_all_300_paired_users_retained_in_full_pipeline(self):
        with tempfile.TemporaryDirectory() as name:
            directory = Path(name)
            raw, pins = make_case(directory, users=300)
            predictions = verify_predictions(*raw, pins=pins)
            truth = build_truth(directory, predictions.inputs)
            baselines = build_baselines(directory, predictions.inputs)
            summary, private = evaluate_accuracy(predictions, truth, baselines)
        self.assertEqual(summary["users"], 300)
        self.assertEqual(summary["nonempty_truth_users"], 225)
        self.assertEqual(summary["native_counts"]["A1"]["interrupted_completion_unknown_no_retry"], 75)
        self.assertEqual(summary["paired_differences"]["llm_a0_minus_control"]["all_users"]["n"], 300)
        self.assertEqual([row["user_id"] for row in private["users"]], predictions.inputs["protocol"]["users"])
