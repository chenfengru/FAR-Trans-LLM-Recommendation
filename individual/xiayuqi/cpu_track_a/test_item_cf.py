"""Invented records only; no datasets, labels, or model calls."""
import itertools
import math
import unittest

from .item_cf import Purchase as P, fit


class ItemCFTests(unittest.TestCase):
    def model(self):
        return fit([P("u1", "A", "2021-01-01"), P("u1", "B", "2021-01-01"),
                    P("u2", "A", "2021-01-02"), P("u2", "C", "2021-01-02"),
                    P("u3", "A", "2021-01-03"), P("u3", "B", "2021-01-03")],
                   ["A", "B", "C", "D"], cutoff="2021-03-01")

    def rank(self, model, user="u1", pool=("D", "C", "B", "A")):
        return model.rank(user, pool, k=4, expected_pool_size=4)

    def test_hand_calculated_cosine(self):
        m = self.model()
        self.assertAlmostEqual(m.similarity("A", "B"), 2 / math.sqrt(6))
        self.assertAlmostEqual(m.similarity("A", "C"), 1 / math.sqrt(3))
        self.assertEqual(m.similarity("B", "C"), 0)
        self.assertEqual(m.similarity("A", "A"), 0)
        self.assertEqual(m.similarity("A", "B"), m.similarity("B", "A"))

    def test_hand_calculated_ranking_and_repeat_eligibility(self):
        rows = self.rank(self.model())
        self.assertEqual([r.asset_id for r in rows], ["A", "B", "C", "D"])
        self.assertAlmostEqual(rows[0].score, 2 / math.sqrt(6))
        self.assertAlmostEqual(rows[2].score, 1 / math.sqrt(3))

    def test_duplicate_events_are_binary(self):
        events = [P("u", "A", "2021-01-01"), P("u", "B", "2021-01-02")]
        a = fit(events, ["A", "B"], cutoff="2021-03-01")
        b = fit(events * 7 + [P("u", "A", "2021-02-01")],
                ["B", "A"], cutoff="2021-03-01")
        self.assertEqual(a.history_sha256, b.history_sha256)
        self.assertEqual(dict(a.similarities), dict(b.similarities))

    def test_cutoff_day_and_future_rejected(self):
        for day in ("2021-03-01", "2021-03-02"):
            with self.assertRaises(ValueError):
                fit([P("u", "A", day)], ["A"], cutoff="2021-03-01")

    def test_ineligible_future_cannot_evade_time_check(self):
        with self.assertRaises(ValueError):
            fit([P("u", "X", "2021-03-01")], ["A"], cutoff="2021-03-01")

    def test_ineligible_history_does_not_change_model(self):
        a = fit([], ["A"], cutoff="2021-03-01")
        b = fit([P("u", "X", "2021-01-01")], ["A"], cutoff="2021-03-01")
        self.assertEqual(a.history_sha256, b.history_sha256)

    def test_cold_user_and_zero_scores_use_popularity(self):
        rows = self.rank(self.model(), "new")
        self.assertEqual([r.asset_id for r in rows], ["A", "B", "C", "D"])
        self.assertTrue(all(r.score == 0 for r in rows))

    def test_popularity_ties_use_original_string(self):
        m = fit([], ["02", "1", "A", "a"], cutoff="2021-03-01")
        self.assertEqual([r.asset_id for r in self.rank(m, pool=("a", "A", "1", "02"))],
                         ["02", "1", "A", "a"])

    def test_every_pool_permutation_has_identical_output(self):
        m = self.model()
        wanted = self.rank(m)
        for pool in itertools.permutations(["A", "B", "C", "D"]):
            self.assertEqual(self.rank(m, pool=pool), wanted)

    def test_population_input_order_does_not_change_hash_or_scores(self):
        events = [P("z", "B", "2021-01-01"), P("z", "A", "2021-01-01"),
                  P("a", "C", "2021-02-01"), P("a", "B", "2021-02-01")]
        a = fit(events, ["A", "B", "C", "D"], cutoff="2021-03-01")
        b = fit(reversed(events), ["D", "C", "B", "A"], cutoff="2021-03-01")
        self.assertEqual(a.history_sha256, b.history_sha256)
        self.assertEqual(self.rank(a, "z"), self.rank(b, "z"))

    def test_full_population_changes_co_purchase_estimate(self):
        base = [P("target", "A", "2021-01-01")]
        a = fit(base, ["A", "B"], cutoff="2021-03-01")
        b = fit(base + [P("other", "A", "2021-01-01"),
                        P("other", "B", "2021-01-01")],
                ["A", "B"], cutoff="2021-03-01")
        self.assertEqual(a.similarity("A", "B"), 0)
        self.assertGreater(b.similarity("A", "B"), 0)

    def test_pool_and_k_validation(self):
        m = self.model()
        for pool, k, size in [(("A", "A"), 1, 2), (("A", "X"), 1, 2),
                              (("A",), 2, 1), (("A",), True, 1),
                              (("A",), 1, 2)]:
            with self.assertRaises(ValueError):
                m.rank("u", pool, k=k, expected_pool_size=size)

    def test_production_shape_50_to_10(self):
        assets = [f"FAKE-{i:02}" for i in range(50)]
        m = fit([], assets, cutoff="2021-03-01")
        rows = m.rank("invented", reversed(assets))
        self.assertEqual(len(rows), 10)
        self.assertEqual([r.asset_id for r in rows], assets[:10])

    def test_bad_ids_and_dates_fail(self):
        for p in (P("", "A", "2021-01-01"), P("u", " A", "2021-01-01"),
                  P("u", "A", "20210101"), P("u", "A", "2021-02-30")):
            with self.assertRaises(ValueError):
                fit([p], ["A"], cutoff="2021-03-01")

    def test_model_mappings_are_immutable(self):
        m = self.model()
        with self.assertRaises(TypeError):
            m.buyers["A"] = 100

    def test_against_independent_dense_binary_reference(self):
        m = self.model()
        users = sorted(m.histories)
        vectors = {a: [int(a in m.histories[u]) for u in users] for a in m.eligible}
        for left, right in itertools.product(m.eligible, repeat=2):
            x, y = vectors[left], vectors[right]
            denom = math.sqrt(sum(x) * sum(y))
            expected = (sum(a*b for a, b in zip(x, y)) / denom
                        if denom and left != right else 0)
            self.assertAlmostEqual(m.similarity(left, right), expected)


if __name__ == "__main__":
    unittest.main()
