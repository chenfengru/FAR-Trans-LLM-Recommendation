"""Synthetic cutoff, missing-metadata, leakage invariance and ceiling checks."""
import csv
import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from audit_coverage import (calculate_ndcg, coverage_record, future_truth, generate,
                            historical_inputs, verify_with_future_physically_absent)


class CoverageMath(unittest.TestCase):
    def test_partial_pool_ceiling_keeps_missed_truth_in_denominator(self):
        result = coverage_record(["A", "B", "C"], {"A", "Z"})
        self.assertEqual(result["candidate_recall"], 0.5)
        self.assertAlmostEqual(result["oracle_ndcg_at_10"], 1 / (1 + 1 / math.log2(3)))

    def test_top10_cap_with_more_than_ten_covered_positives(self):
        candidates = [str(i) for i in range(50)]
        result = coverage_record(candidates, set(candidates[:20]))
        self.assertEqual(result["candidate_recall"], 1)
        self.assertEqual(result["oracle_recall_at_10"], 0.5)
        self.assertEqual(result["oracle_ndcg_at_10"], 1)

    def test_empty_truth_and_no_covered_truth(self):
        self.assertIsNone(coverage_record(["A"], set())["candidate_recall"])
        self.assertEqual(coverage_record(["A"], set())["oracle_ndcg_at_10"], 0)
        self.assertEqual(coverage_record(["A"], {"B"})["oracle_ndcg_at_10"], 0)

    def test_independent_dcg_rank_discount(self):
        result = calculate_ndcg(["X", "A", "B"], {"A", "Z"})
        self.assertAlmostEqual(result["ndcg"], (1 / math.log2(3)) / (1 + 1 / math.log2(3)))


class TemporalFixture(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.data = Path(self.temp.name)
        self.assets = [{"ISIN": f"A{i:03}", "assetName": f"Asset {i}",
                        "assetCategory": "Stock", "assetSubCategory": "",
                        "sector": "", "industry": "", "marketID": "M",
                        "timestamp": "2021-05-31"} for i in range(60)]
        self.profiles = [{"customerID": "U", "customerType": "Mass", "riskLevel": "",
                          "investmentCapacity": "", "timestamp": "2021-05-31"}]
        self.prices = [{"ISIN": f"A{i:03}", "timestamp": "2021-05-31", "closePrice": "1"}
                       for i in range(60)]
        self.trades = [self.trade("1", "A000", "2021-05-31")]
        self.save()

    @staticmethod
    def trade(tid, isin, timestamp):
        return {"customerID": "U", "ISIN": isin, "transactionID": tid,
                "transactionType": "Buy", "timestamp": timestamp}

    def save(self):
        for name, rows in (("asset_information.csv", self.assets),
                           ("customer_information.csv", self.profiles),
                           ("close_prices.csv", self.prices), ("transactions.csv", self.trades)):
            with (self.data / name).open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)

    def test_cutoff_buy_is_truth_not_history_and_window_end_is_excluded(self):
        self.trades += [self.trade("2", "A059", "2021-06-01"),
                        self.trade("3", "A058", "2021-07-01")]
        self.save()
        assets, _, history = historical_inputs(self.data, "2021-06-01")
        self.assertEqual(dict(history["U"]), {"A000": 1})
        truth, _ = future_truth(self.data, ["U"], set(assets), "2021-06-01", "2021-07-01")
        self.assertEqual(truth["U"], {"A059"})

    def test_future_rows_do_not_change_cohort_features_or_ordered_candidates(self):
        before = generate(self.data, "2021-06-01")
        self.trades += [self.trade(str(i + 100), "A059", "2021-06-01") for i in range(100)]
        self.assets += [{**self.assets[0], "assetCategory": "Bond", "timestamp": "2021-06-01"},
                        {**self.assets[1], "assetName": "Future", "timestamp": "2022-01-01"}]
        self.profiles += [{**self.profiles[0], "riskLevel": "Aggressive", "timestamp": "2021-06-01"}]
        self.prices += [{"ISIN": "A000", "timestamp": "2021-06-01", "closePrice": "999"}]
        self.save()
        self.assertEqual(generate(self.data, "2021-06-01"), before)

    def test_future_only_missing_metadata_or_price_cannot_enter_pool_or_truth(self):
        self.assets[57]["timestamp"] = "2021-06-01"  # Boundary-only metadata.
        self.assets[58]["timestamp"] = "2021-06-02"  # Future-only metadata.
        self.assets = [row for row in self.assets if row["ISIN"] != "A059"]
        self.prices[56]["timestamp"] = "2021-06-01"  # Boundary-only price.
        self.trades += [self.trade(str(i + 10), f"A{i:03}", "2021-06-02")
                        for i in range(56, 60)]
        self.save()
        _, contexts, _, assets, _ = generate(self.data, "2021-06-01")
        forbidden = {"A056", "A057", "A058", "A059"}
        self.assertTrue(forbidden.isdisjoint(assets))
        self.assertTrue(forbidden.isdisjoint(a["id"] for a in contexts["U"]["candidate_assets"]))
        truth, _ = future_truth(self.data, ["U"], set(assets), "2021-06-01", "2021-07-01")
        self.assertEqual(truth["U"], set())

    def test_missing_category_is_not_filled_from_cutoff_or_future_snapshot(self):
        self.assets[0]["assetCategory"] = ""
        self.assets += [{**self.assets[0], "assetCategory": "FutureCategory",
                         "timestamp": "2021-06-01"}]
        self.save()
        _, contexts, _, assets, _ = generate(self.data, "2021-06-01")
        self.assertEqual(assets["A000"]["assetCategory"], "")
        historical = contexts["U"]["history"][0]
        self.assertEqual(historical["metadata_timestamp"], "2021-05-31")
        self.assertFalse(any(token.startswith("assetCategory=") for token in historical["attributes"]))

    def test_generation_matches_when_future_rows_are_physically_removed(self):
        self.trades += [self.trade("2", "A059", "2021-06-01")]
        self.assets += [{**self.assets[0], "assetCategory": "Future", "timestamp": "2021-06-01"}]
        self.save()
        expected = generate(self.data, "2021-06-01")
        with patch("audit_coverage.LOCAL", self.data):
            verify_with_future_physically_absent(self.data, "2021-06-01", expected)

    def test_labels_deduplicate_assets_and_exclude_negative_initial_positions(self):
        row = self.trade("2", "A001", "2021-06-01")
        self.trades += [row, dict(row), self.trade("3", "A001", "2021-06-02"),
                        self.trade("-4", "A002", "2021-06-02")]
        self.save()
        assets, _, _ = historical_inputs(self.data, "2021-06-01")
        truth, evidence = future_truth(self.data, ["U"], set(assets), "2021-06-01", "2021-07-01")
        self.assertEqual(truth["U"], {"A001"})
        self.assertEqual(len(evidence["U"]), 2)


if __name__ == "__main__":
    unittest.main()
