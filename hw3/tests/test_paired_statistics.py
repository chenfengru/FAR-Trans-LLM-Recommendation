"""Hand-calculated and seeded synthetic tests; no real labels or model outputs."""
import copy
import random
import unittest
from unittest.mock import patch

from hw3.evaluation import checks as c
from hw3.evaluation import independent_eval as e
from hw3.evaluation import paired_statistics as s
from hw3.tests.synthetic_evaluator_fixture import bind_synthetic, make_example, raw_for_assets


def table(vv=0, vi=0, iv=0, ii=0):
    return dict(valid_valid=vv, valid_invalid=vi, invalid_valid=iv, invalid_invalid=ii)


class ExactMcNemarTests(unittest.TestCase):
    def test_hand_calculated_discordant_examples(self):
        # b=6,c=0: 2/2**6=1/32; b=5,c=0: 1/16.
        # b=3,c=1: 2*(C(4,0)+C(4,1))/2**4=5/8.
        for counts, expected, fraction, delta in (
                (table(vv=4, vi=6), 0.03125, "1/32", 0.6),
                (table(vv=3, vi=5, ii=2), 0.0625, "1/16", 0.5),
                (table(vv=2, vi=3, iv=1, ii=2), 0.625, "5/8", 0.25)):
            with self.subTest(counts=counts):
                result = s.exact_mcnemar(counts)
                self.assertEqual(result["two_sided_p_value"], expected)
                self.assertEqual(result["p_value_exact_fraction"], fraction)
                self.assertEqual(result["invalidity_difference_a1_minus_a0"], delta)
                self.assertEqual(result["discordant_pairs"], counts["valid_invalid"] + counts["invalid_valid"])
                self.assertEqual(result["validity_transitions_a0_to_a1"], counts)

    def test_identical_balanced_and_single_pair_outcomes(self):
        for counts in (table(vv=3, ii=2), table(vi=4, iv=4), table(vv=1), table(vi=1), table(ii=1)):
            with self.subTest(counts=counts):
                self.assertEqual(s.exact_mcnemar(counts)["two_sided_p_value"], 1.0)
        self.assertEqual(s.exact_mcnemar(table(vv=3, ii=2))["invalidity_difference_a1_minus_a0"], 0.0)
        self.assertEqual(s.exact_mcnemar(table(vi=1))["invalidity_difference_a1_minus_a0"], 1.0)

    def test_arm_swap_preserves_p_and_reverses_invalidity_direction(self):
        forward = s.exact_mcnemar(table(vv=7, vi=6, iv=1, ii=2))
        reverse = s.exact_mcnemar(table(vv=7, vi=1, iv=6, ii=2))
        self.assertEqual(forward["two_sided_p_value"], reverse["two_sided_p_value"])
        self.assertEqual(forward["invalidity_rate_a0"], reverse["invalidity_rate_a1"])
        self.assertEqual(forward["invalidity_difference_a1_minus_a0"], -reverse["invalidity_difference_a1_minus_a0"])

    def test_empty_table_is_undefined_not_a_no_discordance_result(self):
        result = s.exact_mcnemar(table())
        self.assertEqual(result["users"], 0)
        self.assertEqual(result["discordant_pairs"], 0)
        for key in ("two_sided_p_value", "p_value_exact_fraction", "invalidity_rate_a0",
                    "invalidity_rate_a1", "invalidity_difference_a1_minus_a0"):
            self.assertIsNone(result[key])

    def test_invalid_table_and_exact_large_discordant_tail(self):
        for invalid in ({}, {**table(), "extra": 0}, table(vi=-1), table(vv=True), table(iv=1.0)):
            with self.subTest(invalid=invalid), self.assertRaises(c.InputError):
                s.exact_mcnemar(invalid)
        result = s.exact_mcnemar(table(vi=100))
        self.assertEqual(result["p_value_exact_fraction"], f"1/{2**99}")
        self.assertEqual(result["two_sided_p_value"], 2**-99)


class PairedBootstrapTests(unittest.TestCase):
    def test_enumerated_user_pairs_and_hand_calculated_percentiles(self):
        # Enumerate all four length-two resamples: (0,0),(0,1),(1,0),(1,1).
        # Differences [0,1] -> means [0,.5,.5,1]; linear 2.5/97.5%=.0375,.9625.
        with patch.object(s.random, "Random") as random_class:
            random_class.return_value.randrange.side_effect = [0, 0, 0, 1, 1, 0, 1, 1]
            result = s.paired_bootstrap([0, 0], [0, 1], seed=123, resamples=4)
            self.assertEqual(random_class.return_value.randrange.call_count, 8)
        self.assertEqual(result["mean_difference"], 0.5)
        self.assertAlmostEqual(result["ci95_percentile"][0], 0.0375)
        self.assertAlmostEqual(result["ci95_percentile"][1], 0.9625)

    def test_identical_arms_remain_paired_and_zero(self):
        result = s.paired_bootstrap([0, 1, 0.25, 0.75], [0, 1, 0.25, 0.75], resamples=101)
        self.assertEqual(result["mean_difference"], 0.0)
        self.assertEqual(result["ci95_percentile"], [0.0, 0.0])
        self.assertTrue(result["degenerate_interval"])

    def test_arm_swap_reverses_mean_and_interval_endpoints(self):
        a0, a1 = [0, 0.2, 0.7, 1], [0.3, 0.7, 0.4, 0.9]
        forward = s.paired_bootstrap(a0, a1, seed=123, resamples=997)
        reverse = s.paired_bootstrap(a1, a0, seed=123, resamples=997)
        self.assertAlmostEqual(forward["mean_difference"], -reverse["mean_difference"])
        self.assertAlmostEqual(forward["ci95_percentile"][0], -reverse["ci95_percentile"][1])
        self.assertAlmostEqual(forward["ci95_percentile"][1], -reverse["ci95_percentile"][0])

    def test_seeded_reproducibility_local_rng_and_proposed_defaults(self):
        before = random.getstate()
        first = s.paired_bootstrap([0, 0.25, 0.5], [1, 0, 0.75], seed=123, resamples=257)
        self.assertEqual(first, s.paired_bootstrap([0, 0.25, 0.5], [1, 0, 0.75], seed=123, resamples=257))
        self.assertEqual(before, random.getstate())
        self.assertEqual((s.BOOTSTRAP_SEED, s.BOOTSTRAP_RESAMPLES), (20261121, 10_000))

    def test_empty_single_user_and_constant_difference_intervals(self):
        empty = s.paired_bootstrap([], [], resamples=127)
        self.assertEqual(empty["resamples_performed"], 0)
        for key in ("mean_difference", "ci95_percentile", "degenerate_interval"):
            self.assertIsNone(empty[key])
        single = s.paired_bootstrap([0.25], [0.75], resamples=127)
        self.assertEqual(single["mean_difference"], 0.5)
        self.assertEqual(single["ci95_percentile"], [0.5, 0.5])
        self.assertEqual(single["resamples_performed"], 127)
        constant = s.paired_bootstrap([0, 0, 0], [0.1, 0.1, 0.1], resamples=127)
        self.assertEqual(constant["ci95_percentile"][0], constant["ci95_percentile"][1])
        self.assertTrue(constant["degenerate_interval"])

    def test_bad_parameters_scores_and_quantiles_are_rejected(self):
        for kwargs in ({"seed": True}, {"seed": -1}, {"seed": 0.5}, {"resamples": 0},
                       {"resamples": 1}, {"resamples": True}, {"resamples": 2.5}):
            with self.subTest(kwargs=kwargs), self.assertRaises(c.InputError):
                s.paired_bootstrap([0], [1], **kwargs)
        for a0, a1 in (([0], []), ([True], [0]), ([float("nan")], [0]), ([0], [float("inf")]), ([0], [1.1])):
            with self.subTest(a0=a0, a1=a1), self.assertRaises(c.InputError):
                s.paired_bootstrap(a0, a1)
        self.assertAlmostEqual(s.linear_percentile([0, 1, 2, 3], 0.025), 0.075)
        self.assertAlmostEqual(s.linear_percentile([0, 1, 2, 3], 0.975), 2.925)
        with self.assertRaises(c.InputError):
            s.linear_percentile([], 0.5)


class StatisticalIntegrationTests(unittest.TestCase):
    def test_four_user_example_retains_fallback_and_separate_population_sizes(self):
        inputs, attempts, truth = make_example()
        result, rows = e.evaluate(inputs, attempts, truth, bootstrap_resamples=257)
        stats = result["inferential_statistics"]
        self.assertEqual(stats["raw_invalidity"]["discordant_pairs"], 2)
        self.assertEqual(stats["raw_invalidity"]["two_sided_p_value"], 1.0)
        self.assertEqual(stats["raw_invalidity"]["validity_transitions_a0_to_a1"], result["validity_transitions_a0_to_a1"])
        for name, subset in (("all_users", rows), ("nonempty_truth", [r for r in rows if r["truth_count"]])):
            expected = s.paired_bootstrap([r["arms"]["A0"]["ndcg_at_10"] for r in subset],
                                          [r["arms"]["A1"]["ndcg_at_10"] for r in subset], resamples=257)
            self.assertEqual(stats["ndcg_bootstrap"][name], expected)
        self.assertEqual(stats["ndcg_bootstrap"]["all_users"]["users"], 4)
        self.assertEqual(stats["ndcg_bootstrap"]["nonempty_truth"]["users"], 3)
        self.assertEqual(rows[1]["arms"]["A1"]["ranking_source"], "control_fallback_asset_ids")

    def test_empty_cohort_full_evaluator_returns_explicit_undefined_metrics(self):
        inputs, attempts, truth = make_example()
        inputs["protocol"]["users"] = []
        inputs["users"] = []
        attempts["records"] = []
        truth["users"] = []
        bind_synthetic(inputs, attempts, truth)
        summary, rows = e.evaluate(inputs, attempts, truth)
        self.assertEqual(rows, [])
        self.assertIsNone(summary["arms"]["A0"]["raw_invalid_rate"])
        self.assertIsNone(summary["arms"]["A1"]["ndcg_at_10_all_users"])
        self.assertIsNone(summary["both_raw_valid"]["fraction_of_all_users"])
        self.assertIsNone(summary["inferential_statistics"]["raw_invalidity"]["two_sided_p_value"])
        self.assertIsNone(summary["inferential_statistics"]["ndcg_bootstrap"]["all_users"]["ci95_percentile"])

    def test_no_nonempty_truth_and_identical_outcomes_are_degenerate_not_equivalent(self):
        inputs, attempts, truth = make_example()
        frozen = {r["user_id"]: r for r in inputs["users"]}
        for record in attempts["records"]:
            user = frozen[record["user_id"]]
            record["raw_text"] = raw_for_assets(user, record["arm"], user["candidate_ids"][:10])
        for row in truth["users"]:
            row["relevant_asset_ids"] = []
        summary, _ = e.evaluate(inputs, attempts, truth, bootstrap_resamples=127)
        result = summary["inferential_statistics"]
        self.assertEqual(result["raw_invalidity"]["discordant_pairs"], 0)
        self.assertEqual(result["raw_invalidity"]["two_sided_p_value"], 1.0)
        self.assertEqual(result["ndcg_bootstrap"]["all_users"]["ci95_percentile"], [0.0, 0.0])
        self.assertIsNone(result["ndcg_bootstrap"]["nonempty_truth"]["ci95_percentile"])

    def test_march_and_april_keep_distinct_windows_without_pooling_users(self):
        march = make_example()
        april = copy.deepcopy(march)
        april[0]["protocol"].update(cutoff="2021-04-01", end_exclusive="2021-05-01")
        bind_synthetic(*april)
        results = [e.evaluate(*documents, bootstrap_resamples=127)[0] for documents in (march, april)]
        self.assertEqual([r["users"] for r in results], [4, 4])
        self.assertEqual([r["inferential_statistics"]["window"]["cutoff"] for r in results],
                         ["2021-03-01", "2021-04-01"])
        self.assertTrue(all(r["inferential_statistics"]["ndcg_bootstrap"]["all_users"]["users"] == 4 for r in results))
        self.assertIn("exploratory", results[1]["inferential_statistics"]["endpoint_roles_for_review"]["ndcg_nonempty"])


if __name__ == "__main__":
    unittest.main()
