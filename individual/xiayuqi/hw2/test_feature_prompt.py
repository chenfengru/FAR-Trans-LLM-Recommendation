"""Synthetic contract tests and integration with the unchanged pinned parser."""
import copy
import json
import unittest

from feature_prompt import (FEATURE_FIELDS, PROMPT_INSTRUCTIONS, build_feature_prompt,
                            validate_candidate_ids, validate_feature_rows, wrap_ranker_response)
from synthetic_feature_demo import demonstrate, load_pinned_parser, synthetic_rows


class FeatureContractTests(unittest.TestCase):
    def setUp(self):
        self.ids, self.rows = synthetic_rows()

    def test_exact_schema_values_order_and_nonmutation(self):
        before = copy.deepcopy((self.ids, self.rows))
        actual = validate_feature_rows(self.ids, self.rows)
        self.assertEqual(actual, self.rows)
        self.assertEqual((self.ids, self.rows), before)
        actual[0]["prior_asset_buys"] = 999
        self.assertEqual(self.rows[0]["prior_asset_buys"], 0)

    def test_missing_and_extra_fields_rejected(self):
        for field in FEATURE_FIELDS:
            rows = copy.deepcopy(self.rows)
            del rows[0][field]
            with self.subTest(missing=field), self.assertRaises(ValueError):
                validate_feature_rows(self.ids, rows)
        for field in ("profile", "assetName", "raw_transactions", "timestamp", "truth", "user_id"):
            rows = copy.deepcopy(self.rows)
            rows[0][field] = "SHOULD_NEVER_ENTER_PROMPT"
            with self.subTest(extra=field), self.assertRaises(ValueError):
                build_feature_prompt(self.ids, rows)

    def test_changed_order_unknown_or_duplicate_row_id_rejected(self):
        for replacement in (list(reversed(self.rows)),
                            [self.rows[1]] + self.rows[1:],
                            [{**self.rows[0], "candidate_id": "UNKNOWN"}] + self.rows[1:]):
            with self.subTest(first=replacement[0]), self.assertRaises(ValueError):
                validate_feature_rows(self.ids, replacement)

    def test_list_lengths_and_container_types_rejected(self):
        for ids in (self.ids[:-1], self.ids + ["EXTRA"], tuple(self.ids), "bad", None):
            with self.subTest(ids=type(ids)), self.assertRaises(ValueError):
                validate_candidate_ids(ids)
        for rows in (self.rows[:-1], self.rows + [self.rows[0]], tuple(self.rows), None):
            with self.subTest(rows=type(rows)), self.assertRaises(ValueError):
                validate_feature_rows(self.ids, rows)

    def test_duplicate_empty_nonstring_and_padded_candidate_ids_rejected(self):
        for value in (self.ids[1], "", " SYN001", 1, True, None):
            ids = list(self.ids)
            ids[0] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_candidate_ids(ids)

    def test_boolean_rejected_in_every_numeric_field(self):
        for field in FEATURE_FIELDS[1:]:
            for value in (True, False):
                rows = copy.deepcopy(self.rows)
                rows[0][field] = value
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    validate_feature_rows(self.ids, rows)

    def test_prior_count_requires_nonnegative_integer(self):
        for value in (-1, 1.0, 1.5, "1", None, float("nan"), float("inf"), float("-inf")):
            rows = copy.deepcopy(self.rows)
            rows[0]["prior_asset_buys"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_feature_rows(self.ids, rows)

    def test_affinity_and_popularity_range_finiteness_and_type(self):
        for field in ("category_affinity", "normalized_popularity"):
            for value in (-0.001, 1.001, float("nan"), float("inf"), float("-inf"), "0.5", None, 10**400):
                rows = copy.deepcopy(self.rows)
                rows[0][field] = value
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    validate_feature_rows(self.ids, rows)

    def test_bounds_accepted_no_cap_or_implicit_rounding(self):
        self.rows[0].update(prior_asset_buys=123, category_affinity=0, normalized_popularity=1)
        self.rows[1].update(category_affinity=1, normalized_popularity=0.123456789012345)
        result = validate_feature_rows(self.ids, self.rows)
        self.assertEqual(result, self.rows)
        payload = json.loads(build_feature_prompt(self.ids, self.rows).split("Rows:\n", 1)[1])
        self.assertEqual(payload[0], ["SYN001", 123, 0, 1])
        self.assertEqual(payload[1][-1], self.rows[1]["normalized_popularity"])

    def test_prompt_contains_only_static_definitions_and_exact_four_values(self):
        prompt = build_feature_prompt(self.ids, self.rows)
        self.assertTrue(prompt.startswith(PROMPT_INSTRUCTIONS))
        payload = json.loads(prompt[len(PROMPT_INSTRUCTIONS):])
        self.assertEqual(payload, [[row[field] for field in FEATURE_FIELDS] for row in self.rows])
        self.assertEqual(build_feature_prompt(self.ids, self.rows), prompt)
        for forbidden in ("profile", "assetName", "timestamp", "2021-06-01", "truth", "SYNTHETIC_USER_ONLY"):
            self.assertNotIn(forbidden, prompt)

    def test_valid_wrapper_and_metadata_not_in_prompt(self):
        envelope = wrap_ranker_response("SYNTHETIC_USER_ONLY", "a" * 64, self.ids[:10], self.ids)
        self.assertEqual(set(envelope), {"user_id", "stage", "protocol_hash", "ranked_ids"})
        self.assertEqual(envelope["stage"], "ranker")
        self.assertNotIn("a" * 64, build_feature_prompt(self.ids, self.rows))
        self.assertNotIn("SYNTHETIC_USER_ONLY", build_feature_prompt(self.ids, self.rows))

    def test_wrapper_rejects_invalid_ranking_and_metadata(self):
        for ranking in (self.ids[:9], self.ids[:11], [self.ids[0]] * 10,
                        self.ids[:9] + ["UNKNOWN"], self.ids[:9] + [True], tuple(self.ids[:10])):
            with self.subTest(ranking=ranking), self.assertRaises(ValueError):
                wrap_ranker_response("SYNTHETIC_USER_ONLY", "a" * 64, ranking, self.ids)
        for digest in ("a" * 12, "g" * 64, True, None):
            with self.subTest(digest=digest), self.assertRaises(ValueError):
                wrap_ranker_response("SYNTHETIC_USER_ONLY", digest, self.ids[:10], self.ids)
        with self.assertRaises(ValueError):
            wrap_ranker_response(True, "a" * 64, self.ids[:10], self.ids)


class PinnedParserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parse_ranking = staticmethod(load_pinned_parser())

    def test_fake_native_array_parses_and_wraps_without_repair(self):
        _, result = demonstrate()
        self.assertFalse(result["parse_repaired"])
        self.assertEqual(result["model_calls"], 0)
        self.assertEqual(result["starter_response"]["ranked_ids"], synthetic_rows()[0][:10])

    def test_pinned_parser_repair_flag_stays_outside_envelope(self):
        ids, _ = synthetic_rows()
        parsed, repaired = self.parse_ranking("```json\n" + json.dumps(ids[:10]) + "\n```", set(ids))
        self.assertTrue(repaired)
        self.assertNotIn("parse_repaired", wrap_ranker_response("SYNTHETIC_USER_ONLY", "a" * 64, parsed, ids))

    def test_pinned_parser_rejects_fake_duplicate_or_outside_ids(self):
        ids, _ = synthetic_rows()
        for ranking in ([ids[0]] * 10, ids[:9] + ["OUTSIDE"]):
            with self.subTest(ranking=ranking), self.assertRaises(ValueError):
                self.parse_ranking(json.dumps(ranking), set(ids))


if __name__ == "__main__":
    unittest.main()
