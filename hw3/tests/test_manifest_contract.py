"""Synthetic protocol/selection contract tests, no FAR-Trans or runtime imports."""
import unittest
from hw3.manifest.build import select_users, build_protocol

class ManifestContractTests(unittest.TestCase):
    def setUp(self):
        self.eligible = {f"SYN-USER-{i:03d}" for i in range(500)}

    def test_selection_repeatable_and_nested(self):
        a = select_users(self.eligible, 100, seed=42)
        self.assertEqual(a, select_users(set(reversed(sorted(self.eligible))), 100, seed=42))
        self.assertEqual(a, select_users(self.eligible, 300, seed=42)[:100])
        self.assertEqual(len(set(a)), 100)

    def test_disjoint_april_excluding_march(self):
        march = select_users(self.eligible, 100, seed=42)
        april = select_users(self.eligible, 300, seed=42, excluded=set(march))
        self.assertFalse(set(march) & set(april))
        self.assertEqual(len(april), 300)

    def test_reject_invalid_sample_size_or_seed(self):
        with self.assertRaises(ValueError):
            select_users(self.eligible, 10000, seed=42)
        with self.assertRaises(ValueError):
            select_users(self.eligible, 10, seed=True)
        with self.assertRaises(ValueError):
            select_users(self.eligible, 0)

    def test_march_31days_april_30days_are_explicit(self):
        users = select_users(self.eligible, 100)
        assets = {f"A-{i:03d}" for i in range(60)}
        hashes = {"transactions.csv": "a" * 64}
        march = build_protocol("2021-03-01", "2021-04-01", users, assets, hashes, seed=42, excluded=set())
        april = build_protocol("2021-04-01", "2021-05-01", users, assets, hashes, seed=42, excluded=set())
        self.assertEqual(march["cutoff"], "2021-03-01")
        self.assertEqual(march["end_exclusive"], "2021-04-01")
        self.assertEqual(april["end_exclusive"], "2021-05-01")
        self.assertNotEqual(march["protocol_hash"], april["protocol_hash"])
        self.assertEqual(march["candidate_count"], 50)

    def test_invalid_windows_and_small_asset_universe(self):
        users = ["SYN-U"]
        assets = {f"A{i}" for i in range(50)}
        for start, end in (("2021-04-01", "2021-03-01"), ("2021-03-01", "2021-03-01"),
                           ("2021-13-01", "2021-14-01"), ("2021-3-1", "2021-04-01")):
            with self.subTest(start=start, end=end), self.assertRaises(ValueError):
                build_protocol(start, end, users, assets, {}, seed=42, excluded=set())
        with self.assertRaises(ValueError):
            build_protocol("2021-03-01", "2021-04-01", users, set(), {}, seed=42, excluded=set())

if __name__ == "__main__":
    unittest.main()
