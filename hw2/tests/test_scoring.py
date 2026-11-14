"""Synthetic-only tests for Chen's deterministic score, without real user data."""
import copy
import math
import unittest

from hw2.ranking.scoring import SCALE, rank_top10, score_candidate_rows


class ScoringTests(unittest.TestCase):
    def setUp(self):
        self.ids = [f"A{i:03d}" for i in range(50)]
        self.rows = [
            {"candidate_id": cid, "prior_asset_buys": 0,
             "category_affinity": 0.0, "normalized_popularity": 0.0}
            for cid in self.ids
        ]

    def test_score_formula_and_rank(self):
        self.rows[0].update(prior_asset_buys=2, category_affinity=0.4,
                            normalized_popularity=0.5)
        self.rows[1].update(prior_asset_buys=0, category_affinity=0.8,
                            normalized_popularity=0.9)
        self.rows[2].update(prior_asset_buys=4, category_affinity=0.3,
                            normalized_popularity=0.2)
        scores = dict(score_candidate_rows(self.ids, self.rows))
        self.assertEqual(scores[self.ids[0]], 4_700_000)
        self.assertEqual(scores[self.ids[1]], 5_100_000)
        self.assertEqual(scores[self.ids[2]], 4_500_000)
        self.assertEqual(rank_top10(self.ids, self.rows)[:3],
                         [self.ids[1], self.ids[0], self.ids[2]])

    def test_count_cap(self):
        self.rows[0].update(prior_asset_buys=99, category_affinity=1,
                            normalized_popularity=1)
        self.rows[1].update(prior_asset_buys=3, category_affinity=1,
                            normalized_popularity=1)
        scores = score_candidate_rows(self.ids, self.rows)
        self.assertEqual(scores[0][1], 9 * SCALE)
        self.assertEqual(scores[0][1], scores[1][1])

    def test_ties_keep_cbf_order(self):
        for row in self.rows:
            row.update(prior_asset_buys=0, category_affinity=0.3,
                       normalized_popularity=0.4)
        self.assertEqual(rank_top10(self.ids, self.rows), self.ids[:10])

    def test_six_decimal_ties_are_exact(self):
        self.rows[0].update(category_affinity=0.333333,
                            normalized_popularity=0.666667)
        self.rows[1].update(category_affinity=0.333334,
                            normalized_popularity=0.666666)
        scores = score_candidate_rows(self.ids, self.rows)
        self.assertEqual(scores[0][1], scores[1][1])
        self.assertEqual(rank_top10(self.ids, self.rows)[:2], self.ids[:2])

    def test_does_not_mutate_feature_rows(self):
        before = copy.deepcopy(self.rows)
        rank_top10(self.ids, self.rows)
        self.assertEqual(self.rows, before)

    def test_reject_leaked_future_label(self):
        self.rows[0]["future_truth"] = True
        with self.assertRaises(ValueError):
            rank_top10(self.ids, self.rows)

    def test_reject_candidate_order_mismatch(self):
        self.rows[0]["candidate_id"] = "unknown"
        with self.assertRaises(ValueError):
            rank_top10(self.ids, self.rows)

    def test_reject_duplicate_candidates(self):
        self.ids[1] = self.ids[0]
        with self.assertRaises(ValueError):
            rank_top10(self.ids, self.rows)

    def test_reject_unquantized_value(self):
        self.rows[0]["category_affinity"] = 0.1234567
        with self.assertRaises(ValueError):
            rank_top10(self.ids, self.rows)

    def test_reject_invalid_counts_and_numbers(self):
        for field, bad in (
            ("prior_asset_buys", True), ("prior_asset_buys", -1),
            ("category_affinity", math.nan),
            ("normalized_popularity", math.inf),
            ("normalized_popularity", 1.1),
            ("category_affinity", True),
        ):
            with self.subTest(field=field, value=bad):
                previous = self.rows[0][field]
                self.rows[0][field] = bad
                with self.assertRaises(ValueError):
                    rank_top10(self.ids, self.rows)
                self.rows[0][field] = previous


if __name__ == "__main__":
    unittest.main()
