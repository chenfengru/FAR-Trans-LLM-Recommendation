"""Pure budget checks; no tokenizer/model loading, data labels or generation."""
import json
import unittest

from cpu_cohort_preflight import compact_ascii_byte_bound, prompt_from_rows, required_ram_bytes
from synthetic_feature_demo import synthetic_rows


class PreflightBudgetTests(unittest.TestCase):
    def test_ten_twelve_character_ids_fit_256_byte_level_tokens(self):
        ids = [f"ID{i:010}" for i in range(50)]
        self.assertEqual(compact_ascii_byte_bound(ids), 151)
        self.assertLessEqual(compact_ascii_byte_bound(ids) + 1, 256)

    def test_byte_bound_selects_longest_ten_not_first_ten(self):
        ids = ["A"] * 10 + ["B" * 20] * 10
        self.assertEqual(compact_ascii_byte_bound(ids), len(json.dumps(ids[10:], separators=(",", ":"))))

    def test_memory_budget_includes_reserve_and_increases_for_longer_context(self):
        baseline = 5 * 1024**3
        required, extra = required_ram_bytes(baseline, 1000, 1256, 229376)
        self.assertEqual(required, 7 * 1024**3)
        self.assertEqual(extra, 0)
        larger, extra = required_ram_bytes(baseline, 3000, 1256, 229376)
        self.assertGreater(larger, required)
        self.assertEqual(extra, 2000)

    def test_generated_prompt_keeps_exact_serialized_features_and_order(self):
        ids, rows = synthetic_rows()
        prompt = prompt_from_rows(ids, rows)
        transmitted = json.loads(prompt.split("Rows:\n", 1)[1])
        self.assertEqual(transmitted, [[row["candidate_id"], row["prior_asset_buys"], row["category_affinity"],
                                       row["normalized_popularity"]] for row in rows])
        self.assertIn("EXACTLY 10", prompt)

    def test_extra_profile_field_cannot_enter_prompt(self):
        ids, rows = synthetic_rows()
        rows[0]["profile"] = "FORBIDDEN"
        with self.assertRaises(ValueError):
            prompt_from_rows(ids, rows)


if __name__ == "__main__":
    unittest.main()
