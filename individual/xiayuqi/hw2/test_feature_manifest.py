"""Synthetic feature arithmetic, source filtering, serialization and leakage tests."""
import copy
import csv
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from feature_manifest import (build_document, canonical_bytes, category_lookup,
                              construct_document, prompt_from_manifest, quantize_ratio,
                              read_shared_manifest, shared_rows, teacher)


class FeatureManifestTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name)
        self.ids = [f"A{i:03}" for i in range(60)]
        self.protocol = {"users": ["U"], "eligible_assets": self.ids,
                         "cutoff": "2021-06-01", "protocol_hash": "a" * 64}
        self.pools = {"U": self.ids[:50]}
        self.assets = [{"ISIN": isin, "assetName": isin, "assetCategory": "Stock",
                        "timestamp": "2021-05-30"} for isin in self.ids]
        self.assets[1]["assetCategory"] = "Bond"
        self.assets[2]["assetCategory"] = "Not_Available"
        self.assets += [{**self.assets[3], "assetCategory": "Bond"}]
        self.prices = [{"ISIN": isin, "timestamp": "2021-05-30", "closePrice": "1"} for isin in self.ids]
        self.profiles = [{"customerID": "U", "timestamp": "2021-05-30"}]
        self.trades = [self.trade("U", "A000", 1), self.trade("U", "A000", 2),
                       self.trade("U", "A001", 3), self.trade("U", "A002", 4),
                       self.trade("U", "A003", 5), self.trade("V", "A000", 1),
                       self.trade("W", "A001", 6)]
        self.save()

    @staticmethod
    def trade(user, isin, tid, date="2021-05-31", kind="Buy"):
        return {"customerID": user, "ISIN": isin, "transactionID": str(tid),
                "transactionType": kind, "timestamp": date}

    def save(self):
        for filename, rows in (("asset_information.csv", self.assets), ("close_prices.csv", self.prices),
                                ("customer_information.csv", self.profiles), ("transactions.csv", self.trades)):
            with (self.directory / filename).open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)

    def build(self):
        return build_document(self.directory, self.protocol, self.pools)

    def test_exact_counts_denominator_repeats_and_all_customer_popularity(self):
        document, counts, _ = self.build()
        rows = shared_rows(document, "U")
        self.assertEqual(rows[0], {"candidate_id": "A000", "prior_asset_buys": 2,
                                   "category_affinity": 0.4, "normalized_popularity": 1.0})
        self.assertEqual(rows[1]["category_affinity"], 0.2)
        self.assertEqual(rows[2]["normalized_popularity"], 0.5)
        self.assertEqual(counts["selected_user_unknown_category_buy_rows"], 2)
        self.assertEqual(counts["candidate_rows_affinity_differs_known_only_denominator"], 48)
        self.assertEqual(counts["historical_buying_customers_for_popularity"], 3)

    def test_missing_and_conflicting_latest_category_zero_without_backfill(self):
        self.assets += [{**self.assets[2], "timestamp": "2020-01-01", "assetCategory": "Stock"},
                        {**self.assets[3], "timestamp": "2021-06-01", "assetCategory": "Stock"}]
        self.save()
        document, counts, _ = self.build()
        rows = shared_rows(document, "U")
        self.assertEqual(rows[2]["category_affinity"], 0)
        self.assertEqual(rows[3]["category_affinity"], 0)
        self.assertEqual(counts["candidate_rows_missing_category"], 2)
        self.assertEqual(counts["candidate_rows_ambiguous_category"], 1)

    def test_category_whitespace_case_and_matching_duplicate_snapshot(self):
        self.assets += [{**self.assets[0], "assetCategory": " STOCK "}]
        self.save()
        categories, states = category_lookup(self.directory / "asset_information.csv", "2021-06-01")
        self.assertEqual(categories["A000"], "stock")
        self.assertEqual(states["A000"], "known")

    def test_cutoff_day_and_later_rows_do_not_change_features(self):
        before = canonical_bytes(self.build()[0])
        self.trades += [self.trade("U", "A001", 100, "2021-06-01"),
                        self.trade("X", "A000", 101, "2025-01-01")]
        self.assets += [{**self.assets[0], "assetCategory": "FUTURE", "timestamp": "2021-06-01"}]
        self.prices += [{"ISIN": "FUTURE", "timestamp": "2021-06-01", "closePrice": "99"}]
        self.save()
        self.assertEqual(canonical_bytes(self.build()[0]), before)

    def test_exact_duplicates_negative_ids_sells_and_cross_user_ids(self):
        before = canonical_bytes(self.build()[0])
        self.trades += [dict(self.trades[0]), self.trade("U", "A001", -1),
                        self.trade("U", "A001", 12, kind="Sell")]
        self.save()
        self.assertEqual(canonical_bytes(self.build()[0]), before)
        self.assertEqual(shared_rows(self.build()[0], "U")[0]["normalized_popularity"], 1)

    def test_no_truth_loader_called(self):
        with patch.object(teacher, "load_data", side_effect=AssertionError("No truth construction")):
            self.build()

    def test_pool_normalization_not_global_max(self):
        self.trades += [self.trade(f"EXTRA{i}", "A059", 100 + i) for i in range(5)]
        self.save()
        document, counts, _ = self.build()
        self.assertEqual(shared_rows(document, "U")[0]["normalized_popularity"], 1)
        self.assertEqual(counts["global_max_distinct_buyers"], 5)
        self.assertEqual(counts["candidate_rows_popularity_differs_global_max"], 4)
        self.assertEqual(counts["candidate_rows_popularity_differs_global_max_after_rounding"], 4)

    def test_zero_popularity_denominator_keeps_all_fifty(self):
        pools = {"U": self.ids[10:]}
        document, counts, _ = build_document(self.directory, self.protocol, pools)
        self.assertEqual(counts["candidate_rows_popularity_zero_pool_max"], 50)
        self.assertTrue(all(row["normalized_popularity"] == 0 for row in shared_rows(document, "U")))

    def test_no_history_denominator(self):
        categories = {isin: "stock" for isin in self.ids}
        document, counts, _ = construct_document(self.protocol, self.pools, self.ids, {}, categories, {})
        self.assertEqual(counts["users_with_no_retained_buys"], 1)
        self.assertTrue(all(row["category_affinity"] == 0 for row in shared_rows(document, "U")))

    def test_half_even_rounding_exact_ties_and_repeating_ratios(self):
        self.assertEqual(quantize_ratio(1, 3), (0.333333, True))
        self.assertEqual(quantize_ratio(1, 4), (0.25, False))
        self.assertEqual(quantize_ratio(1, 2000000), (0.0, True))
        self.assertEqual(quantize_ratio(3, 2000000), (0.000002, True))
        self.assertEqual(quantize_ratio(0, 0), (0.0, False))

    def test_single_serialized_manifest_reader_both_consumers(self):
        document, _, _ = self.build()
        content = canonical_bytes(document)
        path = self.directory / "manifest.json"
        path.write_bytes(content)
        digest = hashlib.sha256(content).hexdigest()
        control = read_shared_manifest(path, digest, self.protocol, self.pools)
        llm = read_shared_manifest(path, digest, self.protocol, self.pools)
        rows = shared_rows(control, "U")
        transmitted = json.loads(prompt_from_manifest(llm, "U").split("Rows:\n")[1])
        self.assertEqual(transmitted, [[r["candidate_id"], r["prior_asset_buys"], r["category_affinity"],
                                       r["normalized_popularity"]] for r in rows])
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            read_shared_manifest(path, "0" * 64, self.protocol, self.pools)
        changed_pools = {"U": list(reversed(self.pools["U"]))}
        with self.assertRaisesRegex(ValueError, "pool/order"):
            read_shared_manifest(path, digest, self.protocol, changed_pools)

    def test_repeatability_and_inputs_not_mutated(self):
        protocol, pools = copy.deepcopy(self.protocol), copy.deepcopy(self.pools)
        self.assertEqual(canonical_bytes(self.build()[0]), canonical_bytes(self.build()[0]))
        self.assertEqual(self.protocol, protocol)
        self.assertEqual(self.pools, pools)

    def test_missing_metadata_and_no_earlier_positive_price_cannot_enter_features(self):
        self.assets = [row for row in self.assets if row["ISIN"] != "A059"]
        self.prices[-2]["timestamp"] = "2021-06-01"
        self.save()
        with self.assertRaisesRegex(ValueError, "eligibility differs"):
            self.build()


if __name__ == "__main__":
    unittest.main()
