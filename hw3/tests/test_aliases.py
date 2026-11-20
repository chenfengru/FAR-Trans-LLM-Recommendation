"""Synthetic tests for Chen's HW3 alias helper. No real FAR-Trans rows."""
import json
import unittest

from hw3.id_swap.aliases import (
    CANDIDATE_COUNT,
    alias_feature_rows,
    build_alias_assignment,
    decode_strict_completion,
    mapping_sha256,
)


class TestIdSwapAliases(unittest.TestCase):
    def setUp(self):
        self.asset_ids = [f"FAKE-ASSET-{index:02d}" for index in range(CANDIDATE_COUNT)]
        self.rows = [
            {
                "candidate_id": asset,
                "prior_asset_buys": index % 4,
                "category_affinity": round(index / CANDIDATE_COUNT, 6),
                "normalized_popularity": round((CANDIDATE_COUNT - index) / CANDIDATE_COUNT, 6),
            }
            for index, asset in enumerate(self.asset_ids)
        ]

    def test_a0_identity_aliases_are_ordered(self):
        mapping = build_alias_assignment(self.asset_ids)
        self.assertEqual(mapping.aliases_by_position[0], "C01")
        self.assertEqual(mapping.aliases_by_position[-1], "C50")
        self.assertEqual(mapping.candidate_ids, tuple(self.asset_ids))
        self.assertEqual(len(mapping.alias_to_asset), CANDIDATE_COUNT)
        self.assertEqual(mapping.alias_to_asset["C01"], self.asset_ids[0])

    def test_a1_permuted_aliases_keep_same_vocabulary_and_asset_positions(self):
        a0 = build_alias_assignment(self.asset_ids)
        a1 = build_alias_assignment(self.asset_ids, permutation_seed=3101)
        a2 = build_alias_assignment(self.asset_ids, permutation_seed=3101)
        self.assertNotEqual(a0.aliases_by_position, a1.aliases_by_position)
        self.assertEqual(a1.aliases_by_position, a2.aliases_by_position)
        self.assertEqual(set(a0.aliases_by_position), set(a1.aliases_by_position))
        self.assertEqual(a0.candidate_ids, a1.candidate_ids)
        for asset in self.asset_ids:
            self.assertEqual(a1.alias_to_asset[a1.asset_to_alias[asset]], asset)
        self.assertNotEqual(mapping_sha256(a0), mapping_sha256(a1))

    def test_only_candidate_id_changes_in_feature_rows(self):
        a1 = build_alias_assignment(self.asset_ids, permutation_seed=3101)
        aliased = alias_feature_rows(a1, self.rows)
        for original, row, alias in zip(self.rows, aliased, a1.aliases_by_position):
            self.assertEqual(row["candidate_id"], alias)
            self.assertEqual(set(row), set(original))
            for field in ("prior_asset_buys", "category_affinity", "normalized_popularity"):
                self.assertEqual(row[field], original[field])
        self.assertEqual(self.rows[0]["candidate_id"], self.asset_ids[0])
        aliased[0]["prior_asset_buys"] = 99
        self.assertNotEqual(aliased[0]["prior_asset_buys"], self.rows[0]["prior_asset_buys"])

    def test_strict_valid_completion_inverse_maps_to_exact_assets(self):
        a1 = build_alias_assignment(self.asset_ids, permutation_seed=3101)
        selected_aliases = list(a1.aliases_by_position[:10])
        result = decode_strict_completion(json.dumps(selected_aliases), a1)
        self.assertEqual(result, self.asset_ids[:10])
        self.assertEqual(len(set(result)), 10)

    def test_invalid_completion_is_rejected_not_repaired(self):
        a0 = build_alias_assignment(self.asset_ids)
        cases = [
            json.dumps(["C99"] + list(a0.aliases_by_position[1:10])),  # out of pool
            json.dumps(["C01", "C01"] + list(a0.aliases_by_position[2:10])), # duplicate
            json.dumps(list(a0.aliases_by_position[:9])),            # too short
            '["C01", "C02"',                                         # malformed
            json.dumps(list(self.asset_ids[:10])),                  # original asset IDs
            json.dumps({"ranked_ids": list(a0.aliases_by_position[:10])}),
        ]
        for case in cases:
            with self.subTest(case=case), self.assertRaises(ValueError):
                decode_strict_completion(case, a0)

    def test_asset_ids_must_be_unique_and_exactly_fifty(self):
        for ids in (
            self.asset_ids[:49],
            self.asset_ids[:49] + [self.asset_ids[0]],
            self.asset_ids[:49] + [" "],
        ):
            with self.subTest(ids=ids[-1]), self.assertRaises(ValueError):
                build_alias_assignment(ids)
        with self.assertRaises(ValueError):
            build_alias_assignment(self.asset_ids, permutation_seed=True)
        with self.assertRaises(ValueError):
            build_alias_assignment(self.asset_ids, permutation_seed=-1)

    def test_relabel_refuses_mismatched_feature_rows(self):
        a0 = build_alias_assignment(self.asset_ids)
        rows = [dict(row) for row in self.rows]
        rows[0]["candidate_id"] = rows[1]["candidate_id"]
        with self.assertRaises(ValueError):
            alias_feature_rows(a0, rows)
        with self.assertRaises(ValueError):
            alias_feature_rows(a0, self.rows[:-1])

    def test_hash_reproducible_for_same_assignment(self):
        a1 = build_alias_assignment(self.asset_ids, permutation_seed=3101)
        again = build_alias_assignment(list(self.asset_ids), permutation_seed=3101)
        self.assertEqual(mapping_sha256(a1), mapping_sha256(again))


if __name__ == "__main__":
    unittest.main()
