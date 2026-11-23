"""Synthetic CSV tests for the April300 truth adapter and its Starter binding."""

from copy import deepcopy
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from hw3.analysis import april300_truth_adapter as adapter
from hw3.evaluation import checks
from hw3.tests.synthetic_evaluator_fixture import make_example
from third_party.teacher_far_trans import starter


class April300TruthAdapterTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory(prefix="apr300-synthetic-truth-")
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.inputs, _, _ = make_example()
        self.protocol = self.inputs["protocol"]
        self.protocol.update(cutoff=adapter.CUTOFF, end_exclusive=adapter.END_EXCLUSIVE)
        self.users = self.protocol["users"]
        self.assets = self.inputs["users"][0]["candidate_ids"]
        self.outside = "SYN-OUTSIDE-POOL"

    def _write(self, filename, fields, rows):
        with (self.root / filename).open("w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(fields)
            writer.writerows(rows)

    def _fixture(self, events, *, eligible=None, profiles=None):
        eligible = self.protocol["eligible_assets"] if eligible is None else eligible
        profiles = self.users if profiles is None else profiles
        self._write("asset_information.csv", ["ISIN", "timestamp"],
                    [(a, "2021-03-01") for a in eligible] + [("SYN-UNPRICED", "2021-03-01")])
        self._write("customer_information.csv", ["customerID", "timestamp"],
                    [(u, "2021-03-01") for u in profiles])
        self._write("close_prices.csv", ["ISIN", "timestamp", "closePrice"],
                    [(a, "2021-03-31", "1.0") for a in eligible]
                    + [("SYN-UNPRICED", "2021-04-01", "1.0")])
        self._write("transactions.csv", ["transactionID", "customerID", "ISIN", "timestamp", "transactionType"],
                    events)

    def test_half_open_iso_calendar_days_follow_starter(self):
        user = self.users[0]
        self._fixture([
            (1, user, self.assets[0], "2021-03-31T23:59:59", "Buy"),
            (2, user, self.assets[1], "2021-04-01T00:00:00+14:00", "Buy"),
            (3, user, self.assets[2], "2021-04-30T23:59:59-08:00", "Buy"),
            (4, user, self.assets[3], "2021-05-01T00:00:00+14:00", "Buy"),
        ])
        truth = adapter.build_truth(self.root, self.inputs)
        self.assertEqual(truth["users"][0]["relevant_asset_ids"], self.assets[1:3])
        loaded = starter.load_data(self.root, "2021-04-01", 30)
        self.assertEqual(loaded[4], "2021-05-01")
        self.assertEqual(set(truth["users"][0]["relevant_asset_ids"]), loaded[3][user])
        self.assertEqual(adapter.truth_from_starter(loaded, self.inputs), truth)

    def test_filters_rows_and_keeps_repeated_and_out_of_pool_buys(self):
        user = self.users[0]
        same = (1, user, self.assets[0], "2021-04-02", "Buy")
        self._fixture([
            (0, user, self.assets[0], "2021-03-29", "Buy"),
            same,
            same,
            (1, user, self.outside, "2021-04-02", "Buy"),
            (2, user, self.assets[0], "2021-04-03", "Buy"),
            (3, user, self.assets[1], "2021-04-03", "Sell"),
            (-4, user, self.assets[2], "2021-04-03", "Buy"),
            (5, user, "SYN-UNPRICED", "2021-04-03", "Buy"),
        ])
        loaded = starter.load_data(self.root, "2021-04-01", 30)
        self.assertEqual(loaded[5], {"exact_duplicate_rows": 1,
                                     "reconstructed_initial_position_rows": 1})
        truth = adapter.build_truth(self.root, self.inputs)
        self.assertEqual(truth["users"][0]["relevant_asset_ids"], [self.assets[0], self.outside])
        self.assertEqual(truth, adapter.truth_from_starter(loaded, self.inputs))

    def test_retains_frozen_order_and_empty_users(self):
        self.users.reverse()
        self.inputs["users"].reverse()
        self._fixture([
            (1, self.users[1], self.assets[0], "2021-04-03", "Buy"),
            (2, "SYN-USER-EXTRA", self.assets[1], "2021-04-03", "Buy"),
        ], profiles=self.users + ["SYN-USER-EXTRA"])
        truth = adapter.build_truth(self.root, self.inputs)
        self.assertEqual([row["user_id"] for row in truth["users"]], self.users)
        self.assertEqual([row["relevant_asset_ids"] for row in truth["users"]],
                         [[], self.assets[:1], [], []])

    def test_all_300_users_and_full_763_asset_universe_are_retained(self):
        template = self.inputs["users"][0]
        users = [f"SYN-USER-{i:03d}" for i in range(300)]
        self.protocol["users"] = users
        self.users = users
        self.inputs["users"] = [dict(template, user_id=user) for user in users]
        additional = [f"SYN-ELIGIBLE-{i:04d}" for i in range(712)]
        self.protocol["eligible_assets"] = sorted(self.protocol["eligible_assets"] + additional)
        self.assertEqual(len(self.protocol["eligible_assets"]), 763)
        self._fixture([(1, users[-1], additional[-1], "2021-04-20", "Buy")])
        truth = adapter.build_truth(self.root, self.inputs)
        self.assertEqual([row["user_id"] for row in truth["users"]], users)
        self.assertEqual(sum(not row["relevant_asset_ids"] for row in truth["users"]), 299)
        self.assertEqual(truth["users"][-1]["relevant_asset_ids"], [additional[-1]])

    def test_different_eligible_universe_and_missing_frozen_profile_are_rejected(self):
        self._fixture([], eligible=self.protocol["eligible_assets"] + ["SYN-EXTRA-ASSET"])
        with self.assertRaisesRegex(checks.InputError, "asset universes differ"):
            adapter.build_truth(self.root, self.inputs)
        self._fixture([], profiles=self.users[1:])
        with self.assertRaisesRegex(checks.InputError, "pre-cutoff Starter profile"):
            adapter.build_truth(self.root, self.inputs)

    def test_wrong_or_noncanonical_window_rejected_before_csv_load(self):
        self.protocol["end_exclusive"] = "2021-05-02"
        with self.assertRaisesRegex(checks.InputError, "frozen April window"):
            adapter.build_truth(self.root, self.inputs)
        self.protocol["cutoff"] = "20210401"
        with self.assertRaisesRegex(checks.InputError, "Invalid ISO date"):
            adapter.build_truth(self.root, self.inputs)

    def test_preloaded_starter_state_with_wrong_end_is_rejected(self):
        self._fixture([])
        wrong_end = starter.load_data(self.root, "2021-04-01", 31)
        with self.assertRaisesRegex(checks.InputError, "window ends differ"):
            adapter.truth_from_starter(wrong_end, self.inputs)

    def test_truth_bytes_and_hash_are_stable_and_inputs_are_bound(self):
        self._fixture([(1, self.users[0], self.outside, "2021-04-09", "Buy")])
        truth = adapter.build_truth(self.root, self.inputs)
        self.assertEqual(checks.canonical(truth), checks.canonical(adapter.build_truth(self.root, self.inputs)))
        self.assertEqual(truth["inputs_sha256"], checks.sha(checks.canonical(self.inputs)))
        self.assertEqual(truth["protocol_hash"], self.protocol["protocol_hash"])
        modified = deepcopy(self.inputs)
        modified["protocol"]["protocol_hash"] = "1" * 64
        with self.assertRaisesRegex(checks.InputError, "Truth input binding differs"):
            checks.validate_truth(truth, modified)
        corrupted = dict(truth, inputs_sha256="0" * 64)
        with self.assertRaisesRegex(checks.InputError, "Truth input binding differs"):
            checks.validate_truth(corrupted, self.inputs)


if __name__ == "__main__":
    unittest.main()
