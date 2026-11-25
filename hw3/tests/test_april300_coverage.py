"""Hand-worked candidate coverage and oracle checks on invented inputs only."""

import copy
import math
import unittest

from hw3.analysis.april300_coverage import analyze_coverage
from hw3.evaluation import checks
from hw3.evaluation.independent_eval import ndcg10
from hw3.tests.synthetic_evaluator_fixture import arm_input, make_example
from third_party.teacher_far_trans import starter


OUTSIDE = "SYN-OUTSIDE-POOL"


def normalized_truth(inputs, positives):
    return {
        "schema": checks.TRUTH_SCHEMA,
        "protocol_hash": inputs["protocol"]["protocol_hash"],
        "inputs_sha256": checks.sha(checks.canonical(inputs)),
        "users": [
            {"user_id": user, "relevant_asset_ids": sorted(positives.get(user, ()))}
            for user in inputs["protocol"]["users"]
        ],
    }


class April300CoverageTests(unittest.TestCase):
    def setUp(self):
        self.inputs, _, _ = make_example()
        self.users = self.inputs["protocol"]["users"]
        self.pool = self.inputs["users"][0]["candidate_ids"]

    def test_hand_worked_macro_micro_and_oracle_cohort_means(self):
        first, second, third, fourth = self.users
        truth = normalized_truth(self.inputs, {
            first: [self.pool[3], OUTSIDE],
            second: [self.pool[7], self.pool[19], self.pool[27]],
            third: [OUTSIDE],
        })
        before = tuple(checks.canonical(doc) for doc in (self.inputs, truth))
        summary, rows = analyze_coverage(self.inputs, truth)
        self.assertEqual(list(rows), self.users)
        self.assertEqual(summary["users"], 4)
        self.assertEqual(summary["nonempty_truth_users"], 3)
        self.assertEqual(summary["empty_truth_users"], 1)
        self.assertEqual(summary["users_with_zero_in_pool_positives"], 2)
        self.assertEqual(summary["nonempty_truth_users_with_zero_in_pool_positives"], 1)
        self.assertEqual(summary["eligible_relevant_user_asset_pairs"], 6)
        self.assertEqual(summary["in_top50_relevant_user_asset_pairs"], 4)
        self.assertEqual(summary["outside_top50_relevant_user_asset_pairs"], 2)
        self.assertEqual(summary["macro_top50_recall_nonempty_truth"], (0.5 + 1 + 0) / 3)
        self.assertEqual(summary["micro_top50_recall"], 4 / 6)
        first_ceiling = 1 / (1 + 1 / math.log2(3))
        self.assertAlmostEqual(rows[first]["oracle_top50_ndcg_at_10"], first_ceiling)
        self.assertEqual(rows[second]["oracle_top50_ndcg_at_10"], 1)
        self.assertEqual(rows[third]["oracle_top50_ndcg_at_10"], 0)
        self.assertEqual(rows[third]["out_of_pool_positive_count"], 1)
        self.assertEqual(rows[third]["top50_recall"], 0)
        self.assertEqual(rows[fourth]["oracle_top50_ndcg_at_10"], 0)
        self.assertIsNone(rows[fourth]["top50_recall"])
        self.assertAlmostEqual(summary["oracle_top50_ndcg_at_10_all_users"], (first_ceiling + 1) / 4)
        self.assertAlmostEqual(summary["oracle_top50_ndcg_at_10_nonempty_truth"], (first_ceiling + 1) / 3)
        self.assertEqual(tuple(checks.canonical(doc) for doc in (self.inputs, truth)), before)

    def test_ceiling_uses_full_truth_and_applies_only_to_top50(self):
        uid = self.users[0]
        relevant = {self.pool[48], self.pool[49], OUTSIDE}
        _, rows = analyze_coverage(self.inputs, normalized_truth(self.inputs, {uid: relevant}))
        ceiling = rows[uid]["oracle_top50_ndcg_at_10"]
        d2, d3 = 1 / math.log2(3), 1 / math.log2(4)
        self.assertAlmostEqual(ceiling, (1 + d2) / (1 + d2 + d3))
        attaining = self.pool[-2:] + self.pool[:8]
        reordered = self.pool[:2] + self.pool[-2:] + self.pool[2:8]
        unrestricted = [OUTSIDE] + self.pool[-2:] + self.pool[:7]
        for scorer in (starter.ndcg10, ndcg10):
            self.assertAlmostEqual(scorer(attaining, relevant), ceiling)
            self.assertLess(scorer(reordered, relevant), ceiling)
            self.assertEqual(scorer(unrestricted, relevant), 1)
            self.assertGreater(scorer(unrestricted, relevant), ceiling)

    def test_oracle_caps_gain_and_idcg_at_ten(self):
        uid = self.users[0]
        relevant = self.pool[-12:] + [OUTSIDE]
        _, rows = analyze_coverage(self.inputs, normalized_truth(self.inputs, {uid: relevant}))
        self.assertEqual(rows[uid]["truth_count"], 13)
        self.assertEqual(rows[uid]["in_pool_positive_count"], 12)
        self.assertEqual(rows[uid]["top50_recall"], 12 / 13)
        self.assertEqual(rows[uid]["oracle_top50_ndcg_at_10"], 1)

    def test_oracle_uses_each_users_own_frozen_pool(self):
        uid = self.users[0]
        frozen = self.inputs["users"][0]
        # Make the same asset an eligible in-pool positive for just the first user.
        frozen["candidate_ids"][-1] = OUTSIDE
        frozen["feature_rows"][-1]["candidate_id"] = OUTSIDE
        for name, arm in frozen["arms"].items():
            frozen["arms"][name] = arm_input(
                frozen["candidate_ids"], frozen["feature_rows"], arm["aliases_by_position"]
            )
        truth = normalized_truth(self.inputs, {uid: [OUTSIDE], self.users[1]: [OUTSIDE]})
        summary, rows = analyze_coverage(self.inputs, truth)
        self.assertEqual(rows[uid]["oracle_top50_ndcg_at_10"], 1)
        self.assertEqual(rows[self.users[1]]["oracle_top50_ndcg_at_10"], 0)
        self.assertEqual(summary["micro_top50_recall"], 0.5)

    def test_all_empty_truth_has_zero_all_user_oracle_and_undefined_recall(self):
        summary, rows = analyze_coverage(self.inputs, normalized_truth(self.inputs, {}))
        self.assertEqual(summary["empty_truth_users"], 4)
        self.assertIsNone(summary["macro_top50_recall_nonempty_truth"])
        self.assertIsNone(summary["micro_top50_recall"])
        self.assertIsNone(summary["oracle_top50_ndcg_at_10_nonempty_truth"])
        self.assertEqual(summary["oracle_top50_ndcg_at_10_all_users"], 0)
        self.assertEqual(summary["users_with_zero_in_pool_positives"], 4)
        self.assertEqual(summary["nonempty_truth_users_with_zero_in_pool_positives"], 0)
        self.assertTrue(all(row["top50_recall"] is None for row in rows.values()))

    def test_retains_all_300_frozen_users_with_empty_truth_rows(self):
        users = [f"SYN-COVERAGE-{i:03d}" for i in range(300)]
        row = self.inputs["users"][0]
        self.inputs["protocol"]["users"] = users
        self.inputs["users"] = [dict(copy.deepcopy(row), user_id=uid) for uid in users]
        truth = normalized_truth(self.inputs, {users[-1]: [self.pool[-1]]})
        summary, rows = analyze_coverage(self.inputs, truth)
        self.assertEqual(list(rows), users)
        self.assertEqual(summary["users"], 300)
        self.assertEqual(summary["empty_truth_users"], 299)
        self.assertEqual(summary["nonempty_truth_users"], 1)
        self.assertEqual(summary["oracle_top50_ndcg_at_10_all_users"], 1 / 300)
        self.assertEqual(summary["oracle_top50_ndcg_at_10_nonempty_truth"], 1)

    def test_truth_with_wrong_binding_order_or_eligible_universe_is_rejected(self):
        valid = normalized_truth(self.inputs, {})
        for case in ("protocol pin", "input pin", "user order", "ineligible truth", "missing user"):
            with self.subTest(case=case):
                altered = copy.deepcopy(valid)
                if case == "protocol pin":
                    altered["protocol_hash"] = "0" * 64
                elif case == "input pin":
                    altered["inputs_sha256"] = "0" * 64
                elif case == "user order":
                    altered["users"].reverse()
                elif case == "ineligible truth":
                    altered["users"][0]["relevant_asset_ids"] = ["SYN-NOT-ELIGIBLE"]
                else:
                    altered["users"].pop()
                with self.assertRaises(checks.InputError):
                    analyze_coverage(self.inputs, altered)


if __name__ == "__main__":
    unittest.main()
