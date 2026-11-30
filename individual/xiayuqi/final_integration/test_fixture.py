"""Necessary synthetic contract checks only; never import Chen's runner or models."""
import copy
import json
from unittest import TestCase, main
from unittest.mock import patch

from hw2._yuqi_interfaces import load_implementation
from hw2.ranking.scoring import rank_top10
from individual.xiayuqi.final_integration import fixture as f


class SyntheticContractTests(TestCase):
    def setUp(self):
        self.inputs, self.attempts = f.make_fixture()

    def test_five_case_integration_and_all_mapping_round_trips(self):
        summary = f.validate(self.inputs, self.attempts)
        self.assertEqual(summary["candidate_rows"], 250)
        self.assertEqual(summary["mapping_round_trips"], 250)
        self.assertFalse(summary["models_or_metrics_executed"])
        self.assertEqual([r["fallback_used"] for r in summary["cases"]], [False, True, True, True, False])
        for user in self.inputs["users"]:
            aliases, _, inverse = f.mapping_for(user)
            self.assertEqual([inverse[x] for x in aliases], user["candidate_ids"])

    def test_duplicate_candidate_and_misaligned_feature_rejected(self):
        for mutation in ("candidate", "feature"):
            with self.subTest(mutation=mutation):
                altered = copy.deepcopy(self.inputs)
                u = altered["users"][0]
                if mutation == "candidate":
                    u["candidate_ids"][1] = u["candidate_ids"][0]
                else:
                    u["feature_rows"][0], u["feature_rows"][1] = u["feature_rows"][1], u["feature_rows"][0]
                with self.assertRaises(ValueError):
                    f.validate_fixture(altered)

    def test_cutoff_equality_and_future_rejected_for_all_sources(self):
        for day in ("2021-09-01", "2021-09-02"):
            for target in ("assets", "retained_buys", "feature_as_of"):
                with self.subTest(day=day, target=target):
                    altered = copy.deepcopy(self.inputs)
                    if target == "feature_as_of":
                        altered["users"][0][target] = day
                    else:
                        altered["history_source"][target][0]["as_of"] = day
                    with self.assertRaisesRegex(ValueError, "pre-cutoff"):
                        f.validate_fixture(altered)

    def test_declared_feature_date_cannot_predate_evidence(self):
        self.inputs["users"][0]["feature_as_of"] = "2021-07-01"
        with self.assertRaisesRegex(ValueError, "predates"):
            f.validate_fixture(self.inputs)

    def test_missing_third_feature_quantization_and_fabricated_value_rejected(self):
        for mutation in ("missing", "precision", "changed"):
            with self.subTest(mutation=mutation):
                altered = copy.deepcopy(self.inputs)
                row = altered["users"][0]["feature_rows"][0]
                if mutation == "missing":
                    del row["prior_asset_buys"]
                elif mutation == "precision":
                    row["category_affinity"] = 0.1234567
                else:
                    row["prior_asset_buys"] += 1
                with self.assertRaises(ValueError):
                    f.validate_fixture(altered)

    def test_mapping_bijection_hash_and_numeric_parity_rejected(self):
        for mutation in ("duplicate_alias", "hash", "numeric", "order"):
            with self.subTest(mutation=mutation):
                altered = copy.deepcopy(self.inputs)
                u = altered["users"][0]
                if mutation == "duplicate_alias":
                    u["id_mapping"][1]["alias"] = u["id_mapping"][0]["alias"]
                    u["mapping_sha256"] = f.digest(u["id_mapping"])
                elif mutation == "hash":
                    u["mapping_sha256"] = "0" * 64
                elif mutation == "numeric":
                    u["presented_feature_rows"][0]["prior_asset_buys"] += 1
                else:
                    u["id_mapping"].reverse()
                    u["mapping_sha256"] = f.digest(u["id_mapping"])
                with self.assertRaises(ValueError):
                    f.validate_fixture(altered)

    def test_strict_parser_rejects_fences_trailing_wrong_length_and_original_ids(self):
        u = self.inputs["users"][0]
        aliases, _, _ = f.mapping_for(u)
        good = json.dumps(aliases[:10])
        for raw in ("```json\n" + good + "\n```", good + " trailing", "[]", "{}", "null",
                    json.dumps(u["candidate_ids"][:10]), json.dumps([aliases[0]] * 10),
                    json.dumps(aliases[:9] + ["C99"]), json.dumps(aliases[:9] + [1])):
            with self.subTest(raw=raw):
                a = dict(self.attempts["records"][0], raw_text=raw)
                outcome = f.validate_attempt(u, a)
                self.assertFalse(outcome["strict_raw_valid"])
                self.assertTrue(outcome["fallback_used"])
                self.assertEqual(outcome["final_asset_ids"], u["control_top10"])

    def test_control_fallback_never_inverse_maps_and_preserves_asset_space(self):
        u = self.inputs["users"][1]
        self.assertNotEqual(u["control_top10"], u["candidate_ids"][:10])
        with patch.object(f, "decode", side_effect=ValueError("synthetic invalid")) as decoder:
            result = f.validate_attempt(u, self.attempts["records"][1])
        decoder.assert_called_once()
        self.assertEqual(result["final_asset_ids"], u["control_top10"])

    def test_operational_failure_not_promoted_from_valid_partial_text(self):
        u = self.inputs["users"][4]
        with patch.object(f, "decode", side_effect=AssertionError("must not decode")):
            result = f.validate_attempt(u, self.attempts["records"][4])
        self.assertIsNone(result["final_asset_ids"])
        self.assertIsNone(result["strict_raw_valid"])
        self.assertFalse(result["fallback_used"])
        self.assertTrue(result["policy_pending"])
        self.assertEqual(result["control_available"], u["control_top10"])

    def test_binding_and_unagreed_native_status_fail_closed(self):
        for field, value in (("input_sha256", "0" * 64), ("mapping_sha256", "0" * 64),
                             ("status", "truncated"), ("user_id", "SYN_USER_999")):
            with self.subTest(field=field):
                altered = copy.deepcopy(self.attempts)
                altered["records"][0][field] = value
                with self.assertRaises(ValueError):
                    f.validate(self.inputs, altered)

    def test_full_control_permutation_and_tie_break(self):
        user = self.inputs["users"][0]
        self.assertEqual(set(user["control_order"]), set(user["candidate_ids"]))
        rows = [dict(candidate_id=a, prior_asset_buys=0, category_affinity=0.0,
                     normalized_popularity=0.0) for a in user["candidate_ids"]]
        self.assertEqual(rank_top10(user["candidate_ids"], rows), user["candidate_ids"][:10])
        altered = copy.deepcopy(self.inputs)
        altered["users"][0]["control_order"].reverse()
        with self.assertRaisesRegex(ValueError, "Control order"):
            f.validate_fixture(altered)

    def test_reviewed_feature_math_hand_calculated_case(self):
        src = load_implementation("feature_interface_v2")
        ids = self.inputs["users"][0]["candidate_ids"]
        history = {"SYN_USER_A": {ids[0]: 4, ids[1]: 1, ids[2]: 1},
                   "SYN_USER_NOT_SELECTED": {ids[1]: 9}}
        categories = {a: None for a in ids}
        categories.update({ids[0]: "x", ids[1]: "y"})
        protocol = {"users": ["SYN_USER_A"], "eligible_assets": sorted(ids),
                    "cutoff": "2021-09-01", "protocol_hash": "f" * 64}
        doc, _, _ = src.legacy.construct_document(protocol, {"SYN_USER_A": ids}, set(ids),
                                                  history, categories, {a: "known" for a in ids})
        rows = doc["users"][0]["feature_rows"]
        self.assertEqual(rows[0], dict(candidate_id=ids[0], prior_asset_buys=4,
                                      category_affinity=0.666667, normalized_popularity=0.5))
        self.assertEqual(rows[1]["category_affinity"], 0.166667)
        self.assertEqual(rows[1]["normalized_popularity"], 1.0)
        self.assertEqual(rows[2]["category_affinity"], 0.0)

    def test_strict_serialization_rejects_duplicate_keys_and_nonfinite(self):
        for raw in ('{"x":1,"x":2}', '{"x":NaN}', '{"x":Infinity}'):
            with self.assertRaises(ValueError):
                f.strict_load(raw)


if __name__ == "__main__":
    main()
