"""Invented truth and original-asset rankings only; no real scoring."""
import copy
import unittest

from . import input_bridge as b
from .matched_scoring import compare_rankings


def fixture():
    assets = [f"FAKE-{i:02}" for i in range(60)]
    users = ["invented-one", "invented-empty"]
    pools = {user: assets[:50] for user in users}
    records = {
        "restricted_latest_buy": {
            user: {"pool_sha256": b.sha(b.canonical(pools[user])),
                   "ranking": assets[:10]} for user in users},
        "proposed_llm": {
            user: {"pool_sha256": b.sha(b.canonical(pools[user])),
                   "ranking": [assets[1], assets[0]] + assets[2:10]} for user in users},
    }
    return dict(users=users, eligible_assets=assets, ordered_pools=pools,
                method_records=records,
                truth={users[0]: [assets[0], assets[59]], users[1]: []},
                primary_method="proposed_llm", reference_method="restricted_latest_buy")


class MatchedScoringTests(unittest.TestCase):
    def test_hand_calculated_full_truth_and_empty_user_means(self):
        r = compare_rankings(**fixture())
        ref = r["metrics"]["restricted_latest_buy"]
        llm = r["metrics"]["proposed_llm"]
        self.assertAlmostEqual(ref["ndcg_at_10_nonempty"], 0.6131471927654584)
        self.assertAlmostEqual(ref["ndcg_at_10"], 0.3065735963827292)
        self.assertAlmostEqual(llm["ndcg_at_10_nonempty"], 0.38685280723454163)
        self.assertAlmostEqual(llm["ndcg_at_10"], 0.19342640361727081)
        self.assertEqual(ref["users"], 2)
        self.assertEqual(ref["nonempty_truth_users"], 1)
        self.assertAlmostEqual(r["primary_comparison"]["delta_ndcg_at_10"],
                               -0.11314719276545837)

    def test_out_of_pool_truth_is_not_removed_from_idcg(self):
        r = compare_rankings(**fixture())
        self.assertLess(r["metrics"]["restricted_latest_buy"]["ndcg_at_10_nonempty"], 1)

    def test_all_empty_truth_returns_null_nonempty_metric(self):
        kw = fixture()
        kw["truth"] = {u: [] for u in kw["users"]}
        r = compare_rankings(**kw)
        self.assertEqual(r["metrics"]["proposed_llm"]["ndcg_at_10"], 0)
        self.assertIsNone(r["metrics"]["proposed_llm"]["ndcg_at_10_nonempty"])
        self.assertIsNone(r["primary_comparison"]["delta_ndcg_at_10_nonempty"])

    def test_missing_truth_user_rejected_instead_of_assuming_empty(self):
        kw = fixture()
        del kw["truth"][kw["users"][1]]
        with self.assertRaises(ValueError):
            compare_rankings(**kw)

    def test_missing_method_user_rejected_not_dropped(self):
        kw = fixture()
        del kw["method_records"]["proposed_llm"][kw["users"][1]]
        with self.assertRaises(ValueError):
            compare_rankings(**kw)

    def test_wrong_pool_seal_rejected(self):
        kw = fixture()
        kw["method_records"]["proposed_llm"][kw["users"][0]]["pool_sha256"] = "0"*64
        with self.assertRaises(ValueError):
            compare_rankings(**kw)

    def test_duplicate_or_out_of_pool_rankings_rejected(self):
        for bad in (["FAKE-00"]*10, [f"FAKE-{i:02}" for i in range(50, 60)]):
            kw = fixture()
            kw["method_records"]["proposed_llm"][kw["users"][0]]["ranking"] = bad
            with self.assertRaises(ValueError):
                compare_rankings(**kw)

    def test_ineligible_or_duplicate_truth_rejected(self):
        for bad in (["INELIGIBLE"], ["FAKE-00", "FAKE-00"]):
            kw = fixture()
            kw["truth"][kw["users"][0]] = bad
            with self.assertRaises(ValueError):
                compare_rankings(**kw)

    def test_pool_order_changes_need_new_method_seals(self):
        kw = fixture()
        kw["ordered_pools"][kw["users"][0]] = list(reversed(kw["ordered_pools"][kw["users"][0]]))
        with self.assertRaises(ValueError):
            compare_rankings(**kw)

    def test_unknown_status_or_extra_record_field_rejected(self):
        kw = fixture()
        kw["method_records"]["proposed_llm"][kw["users"][0]]["status"] = "unserved"
        with self.assertRaises(ValueError):
            compare_rankings(**kw)

    def test_inputs_not_mutated_and_truth_order_does_not_change_truth_hash(self):
        kw = fixture()
        before = copy.deepcopy(kw)
        a = compare_rankings(**kw)
        self.assertEqual(kw, before)
        kw["truth"][kw["users"][0]].reverse()
        self.assertEqual(a["truth_sha256"], compare_rankings(**kw)["truth_sha256"])

    def test_primary_and_reference_must_be_predeclared_distinct_methods(self):
        for reference in ("missing", "proposed_llm"):
            kw = fixture()
            kw["reference_method"] = reference
            with self.assertRaises(ValueError):
                compare_rankings(**kw)


if __name__ == "__main__":
    unittest.main()
