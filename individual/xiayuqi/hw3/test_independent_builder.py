"""Synthetic temporal, arithmetic, strict-comparison and private-output regressions."""
import copy
import csv
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import independent_builder as own
from diagnose_summation import legacy_function, sequential_sum


def fixture(root, future=False):
    assets = [dict(ISIN=f"SYN-{i:02}", timestamp="2021-01-01", assetCategory="Stock",
                   assetSubCategory="Not_Available", sector="Sector", industry="Industry",
                   marketID="Market", assetName="Synthetic") for i in range(55)]
    assets += [dict(assets[1], assetCategory="Bond"), dict(assets[2], assetCategory="")]
    profiles = [dict(customerID=f"SYN-U{i}", timestamp="2021-01-01") for i in range(3)]
    prices = [dict(ISIN=r["ISIN"], timestamp="2021-01-02", closePrice="1") for r in assets[:55]]
    trades = []
    for user in profiles:
        for i in (0, 0, 0, 0, 1, 2):
            trades.append(dict(customerID=user["customerID"], ISIN=f"SYN-{i:02}",
                               timestamp="2021-02-01", transactionID=str(len(trades)), transactionType="Buy"))
    trades += [dict(trades[0]), dict(trades[0], transactionID="-1"),
               dict(trades[0], transactionID="99", transactionType="Sell")]
    if future:
        assets += [dict(assets[0], timestamp="2021-03-01", assetCategory="Future")]
        profiles += [dict(customerID="FUTURE", timestamp="2021-03-01")]
        prices += [dict(ISIN="FUTURE", timestamp="2021-03-01", closePrice="not-a-number")]
        trades += [dict(trades[0], timestamp="2021-03-01", transactionID="not-an-integer")]
    for filename, rows in zip(own.SOURCES, (trades, assets, profiles, prices)):
        with (root / filename).open("w", newline="", encoding="utf-8") as out:
            writer = csv.DictWriter(out, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)


def synthetic_bundle():
    ids = [f"SYN-{i:02}" for i in range(50)]
    rows = [{"candidate_id": i, "prior_asset_buys": 0, "category_affinity": 0.0,
             "normalized_popularity": 0.5} for i in ids]
    return {"protocol": {"users": ["SYN-U"], "eligible_assets": list(ids),
                         "cutoff": "2021-03-01", "end_exclusive": "2021-04-01", "source_sha256": {}},
            "manifest": {"users": [{"user_id": "SYN-U", "candidate_ids": ids, "feature_rows": rows}]}}


class IndependentTests(unittest.TestCase):
    def test_future_rows_and_bad_future_fields_cannot_change_inputs(self):
        with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
            fixture(Path(first))
            fixture(Path(second), future=True)
            self.assertEqual(own.history(Path(first), "2021-03-01"), own.history(Path(second), "2021-03-01"))

    def test_dedup_initial_sell_category_ambiguity_and_repeats(self):
        with tempfile.TemporaryDirectory() as directory:
            fixture(Path(directory))
            assets, profiles, buys, categories = own.history(Path(directory), "2021-03-01")
            self.assertEqual(len(assets), 55)
            self.assertEqual(set(profiles), set(buys))
            self.assertIsNone(categories["SYN-01"])
            self.assertIsNone(categories["SYN-02"])
            self.assertEqual(buys["SYN-U0"]["SYN-00"], 4)
            pools = {u: sorted(assets)[:50] for u in profiles}
            entries = own.feature_entries(sorted(profiles), pools, buys, categories)
            rows = entries[0]["feature_rows"]
            self.assertEqual(rows[0]["prior_asset_buys"], 4)  # never cap feature count
            self.assertEqual(rows[0]["category_affinity"], 0.666667)  # denominator includes two unknown buys
            self.assertEqual(rows[1]["category_affinity"], 0.0)
            self.assertEqual(rows[0]["normalized_popularity"], 1.0)

    def test_half_even_and_bad_ratios(self):
        self.assertEqual(own.ratio(1, 128), 0.007812)
        self.assertEqual(own.ratio(3, 128), 0.023438)
        self.assertEqual(own.ratio(0, 0), 0.0)
        with self.assertRaises(ValueError):
            own.ratio(True, 1)

    def test_selection_disjoint_nested_and_exact_users_guard(self):
        eligible = {f"SYN-U{i}" for i in range(20)}
        dev = own.select(eligible, 5)
        self.assertEqual(dev, own.select(eligible, 10)[:5])
        self.assertFalse(set(dev) & set(own.select(eligible, 5, excluded=dev)))
        with self.assertRaises(ValueError):
            own.select(eligible, 21)
        with tempfile.TemporaryDirectory() as directory:
            fixture(Path(directory))
            teacher = own.load_module(own.ROOT / "third_party/teacher_far_trans/starter.py", "selection_teacher")
            with self.assertRaises(ValueError):
                own.build(Path(directory), "2021-03-01", "2021-04-01", 3, teacher, expected_users=["WRONG"])

    def test_ordering_mismatch_is_not_membership_or_feature_value_mismatch(self):
        a, b = synthetic_bundle(), synthetic_bundle()
        row = b["manifest"]["users"][0]
        for key in ("candidate_ids", "feature_rows"):
            row[key][0], row[key][1] = row[key][1], row[key][0]
        before = own.canonical(b)
        result, details = own.compare(a, b)
        self.assertEqual(result["same_membership"], 1)
        self.assertEqual(result["same_order"], 0)
        self.assertEqual(result["same_serialized_features"], 0)
        self.assertEqual(result["feature_value_differences"], 0)
        self.assertEqual(details[0]["first_position_zero_based"], 0)
        self.assertEqual(before, own.canonical(b))  # no comparator normalization
        self.assertNotEqual(own.fingerprints(a)["cohort"], own.fingerprints(b)["cohort"])

    def test_membership_and_numerical_mismatches_are_separate(self):
        a, b = synthetic_bundle(), synthetic_bundle()
        b["manifest"]["users"][0]["feature_rows"][0]["normalized_popularity"] = 0.6
        r, _ = own.compare(a, b)
        self.assertEqual(r["same_order"], 1)
        self.assertEqual(r["feature_value_differences"], 1)
        b = copy.deepcopy(a)
        b["protocol"]["eligible_assets"].append("SYN-Z")
        b["manifest"]["users"][0]["candidate_ids"][0] = "SYN-Z"
        b["manifest"]["users"][0]["feature_rows"][0]["candidate_id"] = "SYN-Z"
        r, _ = own.compare(a, b)
        self.assertFalse(r["eligible_assets_equal"])
        self.assertEqual(r["membership_only_mismatches"], 1)

    def test_mixed_pins_bad_features_and_duplicate_candidates_fail_closed(self):
        a, b = synthetic_bundle(), synthetic_bundle()
        b["protocol"]["source_sha256"] = {"fake": "0" * 64}
        with self.assertRaises(ValueError):
            own.compare(a, b)
        for invalid in (True, float("nan"), 0.1234567, -0.1):
            b = copy.deepcopy(a)
            b["manifest"]["users"][0]["feature_rows"][0]["category_affinity"] = invalid
            with self.assertRaises(ValueError):
                own.fingerprints(b)
        b = copy.deepcopy(a)
        b["manifest"]["users"][0]["candidate_ids"][0] = "SYN-01"
        with self.assertRaises(ValueError):
            own.fingerprints(b)

    def test_runtime_sum_near_tie_preserves_teacher_rule(self):
        teacher = own.load_module(own.ROOT / "third_party/teacher_far_trans/starter.py", "tie_teacher")
        values = [0.1, 0.2, 0.3]
        self.assertGreater(sequential_sum(values), 0.6)
        expected = ["SYN-Z", "SYN-A"] if sys.version_info < (3, 12) else ["SYN-A", "SYN-Z"]
        self.assertEqual(teacher.order({"SYN-Z": sum(values), "SYN-A": 0.6}), expected)
        self.assertEqual(teacher.order({"SYN-Z": 0.6, "SYN-A": 0.6}), ["SYN-A", "SYN-Z"])

    def test_token_iteration_changes_binary64_without_changing_teacher(self):
        teacher = own.load_module(own.ROOT / "third_party/teacher_far_trans/starter.py", "token_teacher")
        before = dict(teacher.content_scores.__globals__)
        forward = legacy_function(teacher, {"sum": sequential_sum, "set": lambda x: sorted(set(x))})
        backward = legacy_function(teacher, {"sum": sequential_sum, "set": lambda x: list(reversed(sorted(set(x))))})
        features = {"SYN-A": ["a", "b", "c"], "SYN-B": ["a", "b"], "SYN-C": ["b", "c", "d"],
                    "SYN-D": ["a", "d"], "SYN-E": ["a", "b", "c", "d", "e"]}
        history = {"SYN-A": 4, "SYN-B": 3, "SYN-C": 2, "SYN-D": 1}
        self.assertNotEqual(forward(history, features)["SYN-A"].hex(), backward(history, features)["SYN-A"].hex())
        self.assertEqual(before, teacher.content_scores.__globals__)

    def test_comparator_rejects_changed_summary_hash(self):
        from compare_environments import compare_runs
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            own.save(root / "summary.json", {"synthetic": True})
            with self.assertRaises(ValueError):
                compare_runs(root, root, "0" * 64, "0" * 64)

    def test_private_output_rejects_external_public_and_existing_paths(self):
        for path in (own.ROOT / "docs/synthetic-private", own.ROOT.parent / "synthetic-external"):
            with self.assertRaises(ValueError):
                own.private_directory(path)
        with patch.object(Path, "exists", return_value=True):
            with self.assertRaises(ValueError):
                own.private_directory(own.ROOT / "outputs/synthetic-existing")


if __name__ == "__main__":
    unittest.main()
