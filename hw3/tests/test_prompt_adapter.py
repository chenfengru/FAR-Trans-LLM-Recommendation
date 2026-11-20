"""Synthetic A0/A1 prompt contract checks; no real users/asset data or model calls."""
import json
import unittest

from hw2.inference.format_recovery import clarify, CLARIFICATION
from hw3.id_swap.aliases import decode_strict_completion, alias_feature_rows
from hw2.ranking.scoring import rank_top10
from hw3.id_swap.prompt_adapter import build_prompt_pair


class PromptAdapterTests(unittest.TestCase):
    def setUp(self):
        self.candidates = [f"SYN-ASSET-{i:02d}" for i in range(50)]
        self.features = [dict(candidate_id=asset, prior_asset_buys=i % 4,
                              category_affinity=round(i / 50, 6),
                              normalized_popularity=round((50 - i) / 50, 6))
                         for i, asset in enumerate(self.candidates)]

    def test_pair_keeps_rows_fixed_with_same_alias_vocabulary(self):
        a0, a1 = build_prompt_pair(self.candidates, self.features, permutation_seed=3101)
        self.assertEqual((a0.arm, a1.arm), ("A0", "A1"))
        self.assertEqual(a0.assignment.candidate_ids, a1.assignment.candidate_ids)
        self.assertEqual(set(a0.assignment.aliases_by_position), set(a1.assignment.aliases_by_position))
        self.assertNotEqual(a0.assignment.aliases_by_position, a1.assignment.aliases_by_position)
        self.assertEqual(a0.assignment.candidate_ids, tuple(self.candidates))
        self.assertEqual(a0.assignment.aliases_by_position[0], "C01")

    def test_prompt_non_id_columns_exactly_equal_and_no_hidden_fields(self):
        a0, a1 = build_prompt_pair(self.candidates, self.features, permutation_seed=3101)
        p0, s0 = a0.feature_payload.split("Rows:\n", 1)
        p1, s1 = a1.feature_payload.split("Rows:\n", 1)
        rows0, rows1 = json.loads(s0), json.loads(s1)
        self.assertEqual(p0, p1)
        self.assertEqual([r[1:] for r in rows0], [r[1:] for r in rows1])
        self.assertEqual([r[1:] for r in rows0], [
            [f["prior_asset_buys"], f["category_affinity"], f["normalized_popularity"]]
            for f in self.features
        ])
        self.assertEqual(len(rows0), len(rows1))
        self.assertTrue(all(len(r) == 4 for r in rows0 + rows1))
        self.assertFalse(any(asset in a0.prompt or asset in a1.prompt for asset in self.candidates))
        self.assertNotIn("user_id", a0.prompt)
        self.assertNotIn("riskLevel", a0.prompt)

    def test_frozen_shared_prompt_and_format_only_clarification(self):
        a0, a1 = build_prompt_pair(self.candidates, self.features, permutation_seed=3101)
        for arm in (a0, a1):
            self.assertEqual(arm.prompt, clarify(arm.feature_payload))
            self.assertTrue(arm.prompt.endswith(CLARIFICATION))
            self.assertEqual(len(arm.prompt_sha256), 64)
            self.assertNotEqual(arm.prompt_sha256, "0" * 64)
        self.assertNotEqual(a0.prompt_sha256, a1.prompt_sha256)

    def test_candidate_ranking_inverse_mapping_is_asset_order_invariant(self):
        a0, a1 = build_prompt_pair(self.candidates, self.features, permutation_seed=3101)
        for arm in (a0, a1):
            aliases = [arm.assignment.asset_to_alias[asset] for asset in self.candidates[:10]]
            actual = decode_strict_completion(json.dumps(aliases), arm.assignment)
            self.assertEqual(actual, self.candidates[:10])

    def test_seed_reproducibility_and_explicit_seed_requirement(self):
        a0, a1 = build_prompt_pair(self.candidates, self.features, permutation_seed=3101)
        b0, b1 = build_prompt_pair(list(self.candidates), self.features, permutation_seed=3101)
        self.assertEqual(a0.prompt, b0.prompt)
        self.assertEqual(a1.prompt, b1.prompt)
        for invalid in (None, True, -1, "3101", 1.5):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                build_prompt_pair(self.candidates, self.features, permutation_seed=invalid)

    def test_rejects_incorrect_feature_alignment(self):
        corrupted = [dict(row) for row in self.features]
        corrupted[5]["candidate_id"] = corrupted[6]["candidate_id"]
        with self.assertRaises(ValueError):
            build_prompt_pair(self.candidates, corrupted, permutation_seed=3101)
        corrupted = [dict(row) for row in self.features]
        corrupted[5]["normalized_popularity"] = float("nan")
        with self.assertRaises(ValueError):
            build_prompt_pair(self.candidates, corrupted, permutation_seed=3101)
        corrupted = [dict(row) for row in self.features]
        corrupted[5]["category_affinity"] = 1.001
        with self.assertRaises(ValueError):
            build_prompt_pair(self.candidates, corrupted, permutation_seed=3101)

    def test_deterministic_control_is_invariant_to_alias_rebinding(self):
        """A correct deterministic scorer must yield identical asset Top-10."""
        a0, a1 = build_prompt_pair(self.candidates, self.features, permutation_seed=3101)
        original = rank_top10(self.candidates, self.features)
        for arm in (a0, a1):
            aliased = alias_feature_rows(arm.assignment, self.features)
            names = list(arm.assignment.aliases_by_position)
            mapped = [arm.assignment.alias_to_asset[x] for x in rank_top10(names, aliased)]
            self.assertEqual(mapped, original)

    def test_neither_input_is_mutated(self):
        before = json.dumps(self.features)
        build_prompt_pair(self.candidates, self.features, permutation_seed=3101)
        self.assertEqual(json.dumps(self.features), before)


if __name__ == "__main__":
    unittest.main()
