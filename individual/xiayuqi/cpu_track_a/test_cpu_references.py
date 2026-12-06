"""Three declared CPU references; invented inputs only."""
import copy
import inspect
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from . import cpu_references as r
from . import input_bridge as b
from .test_input_bridge import CUTOFF, prepared, source_bytes


class CPUReferenceTests(unittest.TestCase):
    def categories(self):
        return [{"ISIN": a, "timestamp": "2021-01-01", "assetCategory": cat}
                for a, cat in [("S01", "Equity"), ("S02", "Bond"), ("S00", "Bond")]]

    def make(self, users=None):
        bundle, data, receipts = prepared(selected_users=users)
        result = r.prepare_references(bundle, data, receipts, self.categories(),
                                      expected_manifest_sha256=bundle["manifest_sha256"],
                                      selected_users=users)
        return bundle, result

    def test_three_methods_aligned_and_separately_sealed(self):
        bundle, result = self.make()
        payload = result["payload"]
        self.assertEqual(payload["primary_reference"], "restricted_latest_buy")
        self.assertEqual(payload["exploratory_references"], ["item_cf", "three_feature_control"])
        for inp, ref in zip(bundle["records"], payload["records"]):
            self.assertEqual(ref["ordered_pool_sha256"], inp["ordered_pool_sha256"])
            self.assertEqual(ref["user_id"], inp["payload"]["user_id"])
            for ranking in ref["rankings"].values():
                self.assertEqual(len(set(ranking)), 10)
                self.assertTrue(set(ranking) <= set(inp["payload"]["ordered_candidates"]))
        self.assertEqual(result["sha256"], b.sha(b.canonical(payload)))

    def test_hand_checked_control_features_and_rank(self):
        _, result = self.make()
        ref = result["payload"]["records"][0]
        rows = ref["control_feature_rows"]
        self.assertEqual(rows[0], {"candidate_id": "S02", "prior_asset_buys": 1,
                                  "category_affinity": 0.5, "normalized_popularity": 0.5})
        self.assertEqual(rows[1]["normalized_popularity"], 1.0)
        self.assertEqual(ref["rankings"]["three_feature_control"][:2], ["S01", "S02"])

    def test_exact_half_even_quantization(self):
        self.assertEqual(r.ratio(1, 128), 0.007812)
        self.assertEqual(r.ratio(3, 128), 0.023438)
        self.assertEqual(r.ratio(0, 0), 0.0)

    def test_category_conflicts_unknowns_and_full_denominator(self):
        rows = self.categories() + [
            {"ISIN": "S01", "timestamp": "2021-02-01", "assetCategory": "Equity"},
            {"ISIN": "S01", "timestamp": "2021-02-01", "assetCategory": "Bond"},
            {"ISIN": "S03", "timestamp": "2021-02-01", "assetCategory": "Not_Available"}]
        cats = r.categories_asof(rows, CUTOFF)
        self.assertIsNone(cats["S01"])
        self.assertIsNone(cats["S03"])
        features = r.control_features(["A", "B"], {"A": 2, "B": 1},
                                     {"A": "bond", "B": None}, {"A": 2, "B": 1})
        self.assertEqual(features[0]["category_affinity"], 0.666667)
        self.assertEqual(features[1]["category_affinity"], 0.0)

    def test_subset_does_not_change_population_fitted_cf(self):
        _, full = self.make()
        _, subset = self.make(["alice"])
        self.assertEqual(full["payload"]["item_cf_history_sha256"],
                         subset["payload"]["item_cf_history_sha256"])
        self.assertEqual(full["payload"]["records"][0]["rankings"]["item_cf"],
                         subset["payload"]["records"][0]["rankings"]["item_cf"])

    def test_source_pinned_category_reader_date_gate(self):
        text = ("ISIN,timestamp,assetCategory\nS01,2021-01-01,Equity\n"
                "FUTURE,2021-05-01,DO-NOT-USE\n").encode()
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "asset_information.csv"
            p.write_bytes(text)
            rows = r.read_categories(p, cutoff=CUTOFF, expected_sha256=b.sha(text))
            self.assertEqual(rows, [{"ISIN": "S01", "timestamp": "2021-01-01",
                                     "assetCategory": "Equity"}])
            with self.assertRaises(ValueError):
                r.read_categories(p, cutoff=CUTOFF, expected_sha256="0"*64)

    def test_future_category_and_changed_scorer_fail_closed(self):
        with self.assertRaises(ValueError):
            r.categories_asof([{"ISIN": "S01", "timestamp": CUTOFF,
                                "assetCategory": "Equity"}], CUTOFF)
        with patch.object(r, "CONTROL_SOURCE_LF_SHA256", "0"*64):
            with self.assertRaises(ValueError):
                self.make()

    def test_no_prompt_mutation_and_wrong_manifest_rejected(self):
        bundle, data, receipts = prepared()
        before = copy.deepcopy(bundle)
        r.prepare_references(bundle, data, receipts, self.categories(),
                             expected_manifest_sha256=bundle["manifest_sha256"])
        self.assertEqual(bundle, before)
        self.assertNotIn("truth", inspect.signature(r.prepare_references).parameters)
        with self.assertRaises(ValueError):
            r.prepare_references(bundle, data, receipts, self.categories(),
                                 expected_manifest_sha256="0"*64)


if __name__ == "__main__":
    unittest.main()
