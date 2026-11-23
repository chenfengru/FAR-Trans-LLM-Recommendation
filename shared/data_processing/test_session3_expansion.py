"""Synthetic tests of selection, point-in-time filtering, and candidate parity."""
import csv
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace

spec = importlib.util.spec_from_file_location("audit", Path(__file__).with_name("audit_session3_expansion.py"))
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def write(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


class ExpansionTests(unittest.TestCase):
    def fixture(self, root, future=False):
        assets = [dict(ISIN=f"X{i:02}", timestamp="2021-01-01", assetCategory="Stock",
                       assetSubCategory="Not_Available", sector="S", industry="I", marketID="M",
                       assetName="Synthetic") for i in range(55)]
        profiles = [dict(customerID=f"U{i:03}", timestamp="2021-01-01") for i in range(10)]
        prices = [dict(ISIN=r["ISIN"], timestamp="2021-01-02", closePrice="1") for r in assets]
        trades = [dict(customerID=f"U{i:03}", ISIN="X00", timestamp="2021-02-01",
                       transactionID=str(i), transactionType="Buy") for i in range(10)]
        trades += [dict(trades[0]), dict(trades[0], transactionID="-1"),
                   dict(trades[0], transactionID="20", transactionType="Sell")]
        if future:
            assets.append(dict(assets[0], timestamp="2021-03-01", assetCategory="Future"))
            profiles.append(dict(customerID="FUTURE", timestamp="2021-03-01"))
            prices.append(dict(prices[0], timestamp="2021-03-01", closePrice="999"))
            trades.append(dict(trades[0], timestamp="2021-03-01", transactionID="999"))
        for name, rows in (("asset_information.csv", assets), ("customer_information.csv", profiles),
                           ("close_prices.csv", prices), ("transactions.csv", trades)):
            write(root / name, rows)

    def test_future_rows_cannot_change_history_or_pools(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            self.fixture(Path(a))
            self.fixture(Path(b), future=True)
            first = audit.historical(Path(a), "2021-03-01")
            second = audit.historical(Path(b), "2021-03-01")
            self.assertEqual(first, second)
            self.assertEqual(audit.describe(first, sorted(first["eligible"])),
                             audit.describe(second, sorted(second["eligible"])))

    def test_instructor_historical_and_candidate_parity(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.fixture(root, future=True)
            state = audit.historical(root, "2021-03-01")
            assets, profiles, history, _, _, _ = audit.starter.load_data(root, "2021-03-01", 31)
            self.assertEqual(state["assets"], assets)
            self.assertEqual(state["profiles"], profiles)
            self.assertEqual(state["history"], history)
            users = audit.select(state["eligible"], 5)
            summary, pools = audit.describe(state, users)
            # Pool construction is compared directly without computing any metric.
            tokens = {i: audit.starter.tokens(r) for i, r in assets.items()}
            for user in users:
                expected = audit.starter.order(audit.starter.content_scores(history[user], tokens))[:50]
                self.assertEqual(pools[user], expected)
                self.assertEqual(len(set(pools[user])), 50)
            self.assertEqual(summary["historical_exclusions"],
                             {"exact_duplicate_rows": 1, "initial_position_rows": 1})
            self.assertEqual(sum(history["U000"].values()), 1)
            self.assertEqual(state["events"]["U000"], 2)

    def test_selection_nested_disjoint_and_order_independent(self):
        users = [f"U{i}" for i in range(30)]
        first = audit.select(users, 10)
        self.assertEqual(first, audit.select(reversed(users), 10))
        self.assertEqual(first, audit.select(users, 20)[:10])
        self.assertFalse(set(first) & set(audit.select(users, 10, excluded=first)))
        with self.assertRaises(ValueError):
            audit.select(users, 31)

    def test_ambiguous_category_not_backfilled(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.fixture(root)
            rows = list(audit.starter.rows(root / "asset_information.csv"))
            rows += [dict(rows[0], assetCategory="Bond"),
                     dict(rows[0], timestamp="2021-04-01", assetCategory="Stock")]
            write(root / "asset_information.csv", rows)
            state = audit.historical(root, "2021-03-01")
            self.assertIsNone(state["category"]["X00"])
            summary, _ = audit.describe(state, ["U000"])
            self.assertEqual(summary["unknown_history_buy_rows"], 1)
            self.assertEqual(summary["eligible_missing_or_ambiguous_category"], 1)

    def test_private_output_rejects_publishable_or_existing_target(self):
        with self.assertRaises(ValueError):
            audit.private_target(audit.ROOT / "docs/session3-private-test")
        with self.assertRaises(ValueError):
            audit.private_target(audit.ROOT.parent / "external-private-test")
        with patch.object(audit.subprocess, "check_output", return_value=b""), \
             patch.object(audit.subprocess, "run", return_value=SimpleNamespace(returncode=0)), \
             patch.object(Path, "exists", return_value=True):
            with self.assertRaises(ValueError):
                audit.private_target(audit.ROOT / "outputs/synthetic-existing")


if __name__ == "__main__":
    unittest.main()
