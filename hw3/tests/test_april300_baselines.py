"""Synthetic end-to-end checks for the unchanged Starter baseline semantics."""

import csv
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from hw3.analysis.april300_baselines import BASELINE_METHODS, STARTER_METHODS, build_baselines
from hw3.evaluation import checks
from hw3.tests.synthetic_evaluator_fixture import arm_input
from third_party.teacher_far_trans import starter


CUTOFF = "2021-04-01"
ASSETS = [f"SYN-ASSET-{i:02d}" for i in range(55)]
USERS = ["SYN-B", "SYN-A", "SYN-COLD"]
TOP50 = ASSETS[5:][::-1]
TRANSACTION_COLUMNS = ("customerID", "ISIN", "transactionID", "transactionType", "timestamp")


def write_csv(directory, name, columns, rows):
    with (directory / name).open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(columns)
        writer.writerows(rows)


def input_fixture():
    rows = [
        dict(candidate_id=asset, prior_asset_buys=0, category_affinity=0.0, normalized_popularity=0.0)
        for asset in TOP50
    ]
    return {
        "schema": checks.INPUT_SCHEMA,
        "protocol": {
            "protocol_hash": "f" * 64, "cutoff": CUTOFF, "end_exclusive": "2021-05-01",
            "users": USERS, "eligible_assets": ASSETS, "candidate_count": 50, "k": 10, "exclude_seen": False,
        },
        "users": [
            dict(user_id=uid, candidate_ids=TOP50, feature_rows=rows, control_asset_ids=TOP50[:10],
                 arms={"A0": arm_input(TOP50, rows, checks.ALIASES),
                       "A1": arm_input(TOP50, rows, checks.ALIASES[1:] + checks.ALIASES[:1])})
            for uid in USERS
        ],
    }


class April300BaselineTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.data_dir = Path(directory.name)
        self.inputs = input_fixture()
        self.asset_rows = [
            (asset, "2021-03-01", asset, "growth" if i in {2, 6, 8, 9, 51, 52} else "cash")
            for i, asset in enumerate(ASSETS)
        ] + [("SYN-NO-PRICE", "2021-03-01", "SYN-NO-PRICE", "cash")]
        self.profile_rows = [(uid, "2021-03-01") for uid in [*USERS, "SYN-OUTSIDE-COHORT"]]
        self.price_rows = [(asset, "2021-03-01", "1") for asset in ASSETS]
        self.transactions = [
            ("SYN-A", ASSETS[2], 1, "Buy", "2021-03-30"),
            ("SYN-A", ASSETS[8], 2, "Buy", "2021-03-20T18:00:00"),
            ("SYN-A", ASSETS[6], 3, "Buy", "2021-03-20T01:00:00"),
            ("SYN-A", ASSETS[52], 4, "Sell", "2021-03-31"),
            ("SYN-A", ASSETS[51], 5, "Transfer", "2021-03-31"),
            ("SYN-A", ASSETS[0], -1, "Buy", "2021-03-31"),
            ("SYN-A", "SYN-NO-PRICE", 6, "Buy", "2021-03-31"),
            ("SYN-B", ASSETS[3], 7, "Buy", "2021-03-01"),
            ("SYN-B", ASSETS[5], 8, "Buy", "2021-03-02"),
            ("SYN-B", ASSETS[5], 8, "Buy", "2021-03-02"),
            ("SYN-B", ASSETS[5], 9, "Buy", "2021-03-02"),
            ("SYN-OUTSIDE-COHORT", ASSETS[1], 10, "Buy", "2021-03-01"),
            ("SYN-OUTSIDE-COHORT", ASSETS[5], 11, "Buy", "2021-03-01"),
        ]
        self.write_fixture()

    def write_fixture(self):
        write_csv(self.data_dir, "asset_information.csv", ("ISIN", "timestamp", "assetName", "assetCategory"),
                  self.asset_rows)
        write_csv(self.data_dir, "customer_information.csv", ("customerID", "timestamp"), self.profile_rows)
        write_csv(self.data_dir, "close_prices.csv", ("ISIN", "timestamp", "closePrice"), self.price_rows)
        write_csv(self.data_dir, "transactions.csv", TRANSACTION_COLUMNS, self.transactions)

    def starter_reference(self):
        assets, profiles, history, _, _, _ = starter.load_data(self.data_dir, CUTOFF, 30)
        features = {asset: starter.tokens(row) for asset, row in assets.items()}
        popularity = starter.popularity_scores(history, assets)
        contexts, rankings = starter.contexts_for(
            USERS, assets, profiles, history, features, popularity, CUTOFF, len(ASSETS), False
        )
        recent = starter.recency_rankings(contexts, popularity, starter.scan_recent_events(self.data_dir, CUTOFF, assets))
        for uid in USERS:
            rankings[uid].update(recent[uid])
        return contexts, rankings

    def test_unrestricted_rankings_equal_original_starter(self):
        _, reference = self.starter_reference()
        result = build_baselines(self.data_dir, self.inputs)
        for method in STARTER_METHODS:
            self.assertEqual(result[f"starter_{method}_unrestricted"],
                             {uid: reference[uid][method] for uid in USERS})

    def test_top50_cbf_keeps_full_scores_and_original_ties(self):
        contexts, _ = self.starter_reference()
        result = build_baselines(self.data_dir, self.inputs)
        for uid in USERS:
            ordered = [row["id"] for row in contexts[uid]["candidate_assets"]]
            self.assertEqual(result["starter_cbf_top50"][uid], [asset for asset in ordered if asset in TOP50][:10])
        # The out-of-pool historical growth purchase contributes to the scored
        # profile, including the equally scored in-pool metadata neighbors.
        self.assertEqual(result["starter_cbf_top50"]["SYN-A"][:5], [ASSETS[i] for i in (6, 8, 9, 51, 52)])

    def test_popularity_counts_distinct_buyers_and_breaks_ties_by_asset_id(self):
        result = build_baselines(self.data_dir, self.inputs)
        self.assertEqual(result["starter_popularity_unrestricted"]["SYN-A"][:7],
                         [ASSETS[i] for i in (5, 1, 2, 3, 6, 8, 0)])
        self.assertEqual(result["starter_popularity_top50"]["SYN-A"][:5],
                         [ASSETS[i] for i in (5, 6, 8, 7, 9)])
        for scope in ("unrestricted", "top50"):
            self.assertEqual(result[f"starter_cbf_{scope}"]["SYN-COLD"],
                             result[f"starter_popularity_{scope}"]["SYN-COLD"])

    def test_original_recency_uses_day_ties_any_kind_and_in_scope_fill(self):
        result = build_baselines(self.data_dir, self.inputs)
        self.assertEqual(result["starter_latest_buy_unrestricted"]["SYN-A"][:4],
                         [ASSETS[i] for i in (2, 6, 8, 5)])
        self.assertEqual(result["starter_latest_buy_top50"]["SYN-A"][:4],
                         [ASSETS[i] for i in (6, 8, 5, 7)])
        self.assertEqual(result["starter_latest_buy_or_sell_unrestricted"]["SYN-A"][:6],
                         [ASSETS[i] for i in (51, 52, 2, 6, 8, 5)])
        self.assertEqual(result["starter_latest_buy_or_sell_top50"]["SYN-A"][:6],
                         [ASSETS[i] for i in (51, 52, 6, 8, 5, 7)])

    def test_every_method_keeps_frozen_users_and_eligible_scope(self):
        result = build_baselines(self.data_dir, self.inputs)
        self.assertEqual(tuple(result), BASELINE_METHODS)
        for method, users in result.items():
            with self.subTest(method=method):
                self.assertEqual(list(users), USERS)
                for ranking in users.values():
                    self.assertEqual(len(set(ranking)), 10)
                    self.assertLessEqual(set(ranking), set(TOP50 if method.endswith("_top50") else ASSETS))

    def test_future_rows_inert_and_truth_loader_never_called(self):
        with patch.object(starter, "load_data", side_effect=AssertionError("truth loader called")):
            before = build_baselines(self.data_dir, self.inputs)
            self.transactions += [
                ("SYN-A", ASSETS[54], 12, "Buy", "2021-04-01"),
                ("SYN-A", ASSETS[53], 13, "Sell", "2021-04-20"),
            ]
            self.asset_rows.append((ASSETS[6], "2021-04-01", ASSETS[6], "future category"))
            self.price_rows.append(("SYN-NO-PRICE", "2021-04-01", "1"))
            self.write_fixture()
            self.assertEqual(build_baselines(self.data_dir, self.inputs), before)

    def test_historical_universe_drift_is_rejected(self):
        self.price_rows = self.price_rows[1:]
        self.write_fixture()
        with self.assertRaisesRegex(checks.InputError, "eligible universe differs"):
            build_baselines(self.data_dir, self.inputs)

    def test_frozen_user_unavailable_at_cutoff_is_rejected(self):
        self.profile_rows = [(uid, CUTOFF if uid == "SYN-B" else day) for uid, day in self.profile_rows]
        self.write_fixture()
        with self.assertRaisesRegex(checks.InputError, "Frozen user absent"):
            build_baselines(self.data_dir, self.inputs)
