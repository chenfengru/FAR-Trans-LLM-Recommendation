"""Exercise the pinned Starter and independent nDCG on invented April fixtures only."""

import ast
import csv
import hashlib
import math
from pathlib import Path
import subprocess
import tempfile
from types import ModuleType
import unittest

from third_party.teacher_far_trans import starter


EVALUATOR = "b8482abff60492c0104164309efed70e91349e43"
EVALUATOR_SHA256 = "c808b807605d5af1e64fa706c0082802218d47a1bbf015cb7109f7354d157903"
CHECKS_SHA256 = "601c19199c03c1233af07a468ea8dbcc3ba9497c387e750d517b63f93fa3ee60"
ROOT = Path(__file__).resolve().parents[2]
CUTOFF = "2021-04-01"
USERS = ("fixture-user", "fixture-empty")
POOL = tuple(f"fixture-asset-{n:02}" for n in range(50))
OUTSIDE = "fixture-asset-50"
INELIGIBLE = "fixture-no-asof-price"


def fixture_transaction(number, day, asset, kind="Buy", user=USERS[0]):
    return (str(number), day, asset, kind, user)


def write_csv(path, header, rows):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        writer.writerows(rows)


def pinned_source(filename, checksum):
    source = subprocess.check_output(["git", "-C", str(ROOT), "show",
                                      f"{EVALUATOR}:hw3/evaluation/{filename}"])
    if hashlib.sha256(source).hexdigest() != checksum:
        raise AssertionError(f"Unexpected PR #18 source bytes for {filename}")
    return source


class SyntheticAprilTruthTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.directory = Path(work.name)
        eligible = (*POOL, OUTSIDE)
        write_csv(self.directory / "asset_information.csv", ("ISIN", "timestamp"),
                  [(asset, "2021-03-01") for asset in (*eligible, INELIGIBLE)])
        write_csv(self.directory / "customer_information.csv", ("customerID", "timestamp"),
                  [(user, "2021-03-01") for user in USERS])
        write_csv(self.directory / "close_prices.csv", ("ISIN", "timestamp", "closePrice"),
                  [(asset, "2021-03-31", "1.0") for asset in eligible] + [
                      (INELIGIBLE, "2021-03-31", "0.0"),
                      (INELIGIBLE, "2021-04-01", "1.0"),
                  ])

    def read_truth(self, *transactions):
        write_csv(self.directory / "transactions.csv",
                  ("transactionID", "timestamp", "ISIN", "transactionType", "customerID"), transactions)
        assets, _, history, truth, end, excluded = starter.load_data(self.directory, CUTOFF, 30)
        self.assertEqual(end, "2021-05-01")
        self.assertEqual(set(assets), set(POOL) | {OUTSIDE})
        return {user: set(truth.get(user, ())) for user in USERS}, history, excluded

    def test_april_start_included_may_start_excluded(self):
        truth, history, _ = self.read_truth(fixture_transaction(1, "2021-03-31T23:59:59", POOL[0]),
                                            fixture_transaction(2, "2021-04-01T00:00:00", POOL[1]),
                                            fixture_transaction(3, "2021-04-30T23:59:59", POOL[2]),
                                            fixture_transaction(4, "2021-05-01T00:00:00", POOL[3]))
        self.assertEqual(truth[USERS[0]], {POOL[1], POOL[2]})
        self.assertEqual(set(history[USERS[0]]), {POOL[0]})

    def test_exact_full_row_duplicates_and_binary_relevance(self):
        original = fixture_transaction(1, CUTOFF, POOL[0])
        truth, _, excluded = self.read_truth(original, original,
                                             fixture_transaction(1, CUTOFF, POOL[1]),
                                             fixture_transaction(2, CUTOFF, POOL[0]))
        self.assertEqual(excluded["exact_duplicate_rows"], 1)
        self.assertEqual(truth[USERS[0]], {POOL[0], POOL[1]})

    def test_only_buy_eligible_assets_and_nonnegative_ids(self):
        truth, _, excluded = self.read_truth(fixture_transaction(1, CUTOFF, POOL[0], "Sell"),
                                             fixture_transaction(2, CUTOFF, INELIGIBLE),
                                             fixture_transaction(-1, CUTOFF, POOL[1]),
                                             fixture_transaction(3, CUTOFF, OUTSIDE))
        self.assertEqual(excluded["reconstructed_initial_position_rows"], 1)
        self.assertEqual(truth[USERS[0]], {OUTSIDE})

    def test_previous_purchase_still_relevant_and_empty_users_present(self):
        truth, history, _ = self.read_truth(fixture_transaction(1, "2021-03-04", POOL[0]),
                                            fixture_transaction(2, CUTOFF, POOL[0]),
                                            fixture_transaction(3, CUTOFF, OUTSIDE, user="outside-cohort"))
        self.assertEqual(set(history[USERS[0]]), {POOL[0]})
        self.assertEqual(list(truth), list(USERS))
        self.assertEqual(truth, {USERS[0]: {POOL[0]}, USERS[1]: set()})
        self.assertEqual(starter.ndcg10(POOL[:10], truth[USERS[1]]), 0.0)

    def test_full_eligible_truth_idcg_in_starter_and_pinned_pr18(self):
        truth, _, _ = self.read_truth(fixture_transaction(1, CUTOFF, POOL[0]),
                                      fixture_transaction(2, CUTOFF, OUTSIDE))
        ranking = list(POOL[:10])
        expected = 1.0 / (1.0 + 1.0 / math.log2(3))
        self.assertAlmostEqual(starter.ndcg10(ranking, truth[USERS[0]]), expected)

        checks = ModuleType("pinned_pr18_checks")
        exec(compile(pinned_source("checks.py", CHECKS_SHA256), "checks.py", "exec"), checks.__dict__)
        source = pinned_source("independent_eval.py", EVALUATOR_SHA256)
        function, = (node for node in ast.parse(source).body
                     if isinstance(node, ast.FunctionDef) and node.name == "ndcg10")
        namespace = {"math": math, "c": checks}
        exec(compile(ast.Module(body=[function], type_ignores=[]), "pinned PR #18 nDCG", "exec"), namespace)
        independent = namespace["ndcg10"]
        self.assertAlmostEqual(independent(ranking, truth[USERS[0]]), expected)
        self.assertEqual(independent(ranking, truth[USERS[1]]), 0.0)
