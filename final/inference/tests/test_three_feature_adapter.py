"""Run after merging origin/main with Yuqi's merged synthetic fixture (#35)."""
import json
import unittest

from final.inference.three_feature_adapter import prepare, project
from individual.xiayuqi.final_integration.fixture import make_fixture


class ThreeFeatureAdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture, _ = make_fixture()

    def test_lossless_top50_three_features(self):
        prepared = prepare(self.fixture, 0)
        rows = prepared["user"]["presented_feature_rows"]
        self.assertEqual(len(prepared["aliases"]), 50)
        self.assertEqual(len(rows), 50)
        self.assertEqual(set(rows[0]), {"candidate_id", "prior_asset_buys",
                                        "category_affinity", "normalized_popularity"})
        self.assertIn("prior_asset_buys", prepared["prompt"])
        self.assertIn("category_affinity", prepared["prompt"])
        self.assertIn("normalized_popularity", prepared["prompt"])
        self.assertNotIn("SYN_ASSET_", prepared["prompt"])
        self.assertNotIn(prepared["user_id"], prepared["prompt"])
        self.assertNotIn("control_top10", prepared["prompt"])

    def test_valid_alias_decodes_once_to_original_ids(self):
        prepared = prepare(self.fixture, 0)
        raw = json.dumps(list(prepared["aliases"][:10]))
        result = project(prepared, raw, True)
        expected = [prepared["inverse"][x] for x in prepared["aliases"][:10]]
        self.assertEqual(result["final_asset_ids"], expected)
        self.assertTrue(result["strict_raw_valid"])
        self.assertTrue(result["method_accepted"])
        self.assertFalse(result["fallback_used"])
        self.assertTrue(all(x.startswith("SYN_ASSET_") for x in result["final_asset_ids"]))

    def test_invalid_fallback_remains_original_asset_space(self):
        prepared = prepare(self.fixture, 1)
        result = project(prepared, "[not-json", True)
        self.assertFalse(result["strict_raw_valid"])
        self.assertFalse(result["method_accepted"])
        self.assertTrue(result["fallback_used"])
        self.assertEqual(result["final_asset_ids"], list(prepared["control_top10"]))
        self.assertNotEqual(result["final_asset_ids"], list(prepared["aliases"][:10]))

    def test_complete_json_without_eos_is_valid_but_not_accepted(self):
        prepared = prepare(self.fixture, 2)
        result = project(prepared, json.dumps(list(prepared["aliases"][:10])), False)
        self.assertTrue(result["strict_raw_valid"])
        self.assertFalse(result["native_complete"])
        self.assertFalse(result["method_accepted"])
        self.assertTrue(result["fallback_used"])
        self.assertEqual(result["final_asset_ids"], list(prepared["control_top10"]))

    def test_operational_failure_unserved_even_if_json_looks_valid(self):
        prepared = prepare(self.fixture, 3)
        result = project(prepared, json.dumps(list(prepared["aliases"][:10])),
                         None, operational_failure="simulated_worker_error")
        self.assertIsNone(result["strict_raw_valid"])
        self.assertFalse(result["method_accepted"])
        self.assertFalse(result["fallback_used"])
        self.assertIsNone(result["final_asset_ids"])

    def test_out_of_pool_rejected(self):
        prepared = prepare(self.fixture, 4)
        raw = json.dumps(list(prepared["aliases"][:9]) + ["C99"])
        result = project(prepared, raw, True)
        self.assertFalse(result["strict_raw_valid"])
        self.assertEqual(result["final_asset_ids"], list(prepared["control_top10"]))


if __name__ == "__main__":
    unittest.main()
