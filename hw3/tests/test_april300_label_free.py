"""Synthetic tests for paired label-free analysis of saved attempts."""

import copy
from pathlib import Path
import tempfile
import unittest

from hw3.analysis.april300_integrity import read_pinned
from hw3.analysis.april300_label_free import chinese_report
from hw3.analysis.label_free_metrics import analyze
from hw3.evaluation import checks as c
from hw3.tests.synthetic_evaluator_fixture import arm_input, raw_for_assets


# Deliberate namespace collision: Control asset IDs look like model aliases.
ASSETS = tuple(c.ALIASES)
CONTROL = ASSETS[20:30]


def set_attempt(inputs, normalized, native, user_index, arm, assets=ASSETS[:10], *,
                malformed=False, parent_error=None, worker_error=None, finish="stop", eos=True):
    frozen = inputs["users"][user_index]
    binding = frozen["arms"][arm]
    identity = c.sha(c.canonical([frozen["user_id"], arm]))
    error = parent_error or worker_error
    if error:
        status = "error"
    elif finish == "stop" and eos is True:
        status = "returned"
    elif finish == "length" or (finish == "stop" and eos is False):
        status = "truncated"
    else:
        status = "error"
        error = "unknown_native_completion"
    raw_text = "not JSON" if malformed else raw_for_assets(frozen, arm, assets)
    validity = status != "error" and not malformed
    shared = dict(user_id=frozen["user_id"], arm=arm, mapping_sha256=binding["mapping_sha256"],
                  settings_sha256=binding["settings_sha256"], status=status)
    index = user_index * 2 + c.ARMS.index(arm)
    normalized["records"][index] = dict(shared, raw_text=raw_text)
    native["records"][index] = dict(
        shared, identity=identity, attempt_number=1, raw_valid=validity,
        native_complete=status == "returned", repaired=False,
        final_asset_ids=list(assets if validity else CONTROL),
        fallback=None if validity else "deterministic_control", parent_error=parent_error,
        failure_reason=error or ("SYN invalid JSON" if malformed else None),
        validation_error="SYN invalid JSON" if malformed and not error else None,
        result=dict(identity=identity, raw_text=raw_text, error=worker_error,
                    finish_reason=finish, terminal_token_is_eos=eos),
    )


def fixture(count=1):
    users = [f"SYN-LABEL-FREE-{i:03d}" for i in range(count)]
    rows = [dict(candidate_id=asset, prior_asset_buys=i % 5, category_affinity=0.25,
                 normalized_popularity=0.5) for i, asset in enumerate(ASSETS)]
    inputs = {
        "schema": c.INPUT_SCHEMA,
        "protocol": {
            "protocol_hash": "f" * 64, "cutoff": "2021-04-01", "end_exclusive": "2021-05-01",
            "users": users, "eligible_assets": sorted(ASSETS), "candidate_count": 50,
            "k": 10, "exclude_seen": False,
        },
        "users": [
            dict(user_id=user, candidate_ids=list(ASSETS), feature_rows=copy.deepcopy(rows),
                 control_asset_ids=list(CONTROL), arms={
                     "A0": arm_input(ASSETS, rows, ASSETS),
                     "A1": arm_input(ASSETS, rows, ASSETS[1:] + ASSETS[:1]),
                 })
            for user in users
        ],
    }
    normalized = dict(schema=c.ATTEMPT_SCHEMA, protocol_hash=inputs["protocol"]["protocol_hash"],
                      inputs_sha256=c.sha(c.canonical(inputs)), records=[None] * (2 * count))
    native = dict(schema="hw3-native-attempts-v1", contract_sha256="a" * 64,
                  records=[None] * (2 * count))
    for index in range(count):
        for arm in c.ARMS:
            set_attempt(inputs, normalized, native, index, arm)
    return inputs, normalized, native


class April300LabelFreeTests(unittest.TestCase):
    def ranking(self, a1_assets):
        documents = fixture()
        set_attempt(*documents, 0, "A1", a1_assets)
        summary, private = analyze(*documents)
        return summary["both_raw_valid_ranking"], private["users"][0]["ranking"]

    @staticmethod
    def synthetic_summary(*documents):
        summary, _ = analyze(*documents)
        return {
            **summary,
            "sealed_evidence": {"manifest_entries": 0, "journal_events": 0, "raw_spools": 0},
            "analysis_source_revision": "SYNTHETIC-ONLY",
            "synthetic_test_results": [],
        }

    def test_report_handles_zero_both_raw_valid_users(self):
        documents = fixture()
        set_attempt(*documents, 0, "A1", malformed=True)
        summary = self.synthetic_summary(*documents)
        self.assertEqual(summary["validity"]["users"], 1)
        self.assertEqual(summary["both_raw_valid_ranking"]["users"], 0)
        report = chinese_report(summary).decode("utf-8")
        self.assertIn("样本为 0/1（0.00%）", report)
        self.assertIn("平均 Asset Overlap@10 | 未定义（无对应样本）", report)
        self.assertIn("Top10 完全同序 | 0/0（未定义（无对应样本））", report)
        self.assertIn("没有可比较的共同资产；位次变化相关均值和中位数未定义", report)
        self.assertIn("全体 1 个用户包含一次 Control 回退", report)

    def test_report_handles_valid_but_disjoint_top_tens(self):
        documents = fixture()
        set_attempt(*documents, 0, "A1", ASSETS[10:20])
        summary = self.synthetic_summary(*documents)
        self.assertEqual(summary["both_raw_valid_ranking"]["users"], 1)
        self.assertEqual(summary["both_raw_valid_ranking"]["rank_movement"]["shared_assets"], 0)
        report = chinese_report(summary).decode("utf-8")
        self.assertIn("平均 Asset Overlap@10 | 0.000000", report)
        self.assertIn("Top10 完全同序 | 0/1（0.00%）", report)
        self.assertIn("没有可比较的共同资产；位次变化相关均值和中位数未定义", report)
        self.assertNotIn("平均绝对位移为 0.000", report)

    def test_report_preserves_defined_metric_precision(self):
        summary = self.synthetic_summary(*fixture())
        report = chinese_report(summary).decode("utf-8")
        self.assertIn("平均 Asset Overlap@10 | 1.000000", report)
        self.assertIn("这些资产的平均绝对位移为 0.000 位", report)
        self.assertIn("Top10 完全同序 | 1/1（100.00%）", report)

    def test_identical_asset_order_under_different_alias_bindings(self):
        inputs, normalized, native = fixture()
        self.assertNotEqual(normalized["records"][0]["raw_text"], normalized["records"][1]["raw_text"])
        summary, private = analyze(inputs, normalized, native)
        ranking = summary["both_raw_valid_ranking"]
        self.assertEqual(ranking["exact_order_count"], 1)
        self.assertEqual(ranking["mean_asset_overlap_at_10"], 1)
        self.assertEqual(ranking["median_asset_overlap_at_10"], 1)
        self.assertEqual(ranking["same_position_count_distribution"]["10"], 1)
        self.assertEqual(ranking["rank_movement"]["absolute_position_delta_distribution"]["0"], 10)
        self.assertEqual(private["users"][0]["arms"]["A1"]["top10_asset_ids"], list(ASSETS[:10]))

    def test_disjoint_top_tens_have_no_shared_asset_rank_movement(self):
        result, user = self.ranking(ASSETS[10:20])
        self.assertEqual(result["overlap_count_distribution"]["0"], 1)
        self.assertEqual(result["entering_count_distribution"]["10"], 1)
        self.assertEqual(result["leaving_count_distribution"]["10"], 1)
        self.assertEqual(result["symmetric_difference_count_distribution"]["20"], 1)
        self.assertEqual(result["rank_movement"]["shared_assets"], 0)
        self.assertIsNone(result["rank_movement"]["mean_absolute_positions"])
        self.assertEqual(user["shared_asset_rank_movement"], [])

    def test_reversed_order_preserves_membership_but_changes_rank(self):
        result, _ = self.ranking(ASSETS[:10][::-1])
        self.assertEqual(result["mean_asset_overlap_at_10"], 1)
        self.assertEqual(result["exact_order_count"], 0)
        self.assertEqual(result["same_position_count_distribution"]["0"], 1)
        self.assertEqual(result["entering_count_distribution"]["0"], 1)
        self.assertEqual(result["leaving_count_distribution"]["0"], 1)
        movement = result["rank_movement"]
        self.assertEqual(movement["shared_assets"], 10)
        self.assertEqual(movement["mean_absolute_positions"], 5)
        self.assertEqual(movement["median_absolute_positions"], 5)
        self.assertEqual(movement["signed_position_delta_distribution"]["9"], 1)
        self.assertEqual(movement["signed_position_delta_distribution"]["-9"], 1)

    def test_partial_overlap_keeps_rank_movement_separate(self):
        result, user = self.ranking(ASSETS[5:15])
        self.assertEqual(result["mean_asset_overlap_at_10"], 0.5)
        self.assertEqual(result["overlap_count_distribution"]["5"], 1)
        self.assertEqual(result["entering_count_distribution"]["5"], 1)
        self.assertEqual(result["leaving_count_distribution"]["5"], 1)
        self.assertEqual(result["symmetric_difference_count_distribution"]["10"], 1)
        self.assertEqual(result["rank_movement"]["signed_position_delta_distribution"]["-5"], 5)
        self.assertEqual(user["entered_asset_ids"], list(ASSETS[10:15]))
        self.assertEqual(user["left_asset_ids"], list(ASSETS[:5]))
        self.assertEqual(len(user["shared_asset_rank_movement"]), 5)

    def test_same_first_asset_does_not_imply_same_order(self):
        result, _ = self.ranking(ASSETS[:1] + ASSETS[11:20])
        self.assertEqual(result["top1_agreement_count"], 1)
        self.assertEqual(result["exact_order_count"], 0)
        self.assertEqual(result["overlap_count_distribution"]["1"], 1)
        self.assertEqual(result["same_position_count_distribution"]["1"], 1)
        self.assertAlmostEqual(result["mean_same_position_rate"], 0.1)

    def test_native_complete_can_have_malformed_output_and_asset_id_fallback(self):
        documents = fixture()
        set_attempt(*documents, 0, "A1", malformed=True)
        summary, private = analyze(*documents)
        observed = summary["validity"]["by_arm"]["A1"]
        self.assertEqual(observed["native_complete_count"], 1)
        self.assertEqual(observed["native_status_counts"]["returned"], 1)
        self.assertEqual(observed["raw_invalid_count"], 1)
        self.assertEqual(observed["strict_json_invalid_categories"], {"invalid_json": 1})
        self.assertEqual(observed["control_fallback_count"], 1)
        row = private["users"][0]
        self.assertEqual(row["arms"]["A1"]["top10_asset_ids"], list(CONTROL))
        self.assertFalse(row["both_raw_valid"])
        self.assertIsNone(row["ranking"])
        self.assertEqual(summary["both_raw_valid_ranking"]["users"], 0)
        self.assertEqual(summary["fallback_inclusive_ranking_descriptive"]["users"], 1)

    def test_operational_error_remains_invalid_with_parseable_output(self):
        documents = fixture()
        set_attempt(*documents, 0, "A1", parent_error="interrupted_completion_unknown_no_retry")
        normalized = documents[1]
        self.assertEqual(c.classify_raw(dict(normalized["records"][1], status="returned"), c.ALIASES)[0], True)
        summary, private = analyze(*documents)
        observed = summary["validity"]["by_arm"]["A1"]
        self.assertEqual(observed["native_complete_count"], 0)
        self.assertEqual(observed["native_status_counts"]["error"], 1)
        self.assertEqual(observed["native_error_reason_counts"], {"interrupted_completion_unknown_no_retry": 1})
        self.assertEqual(observed["raw_invalid_categories"], {"error": 1})
        self.assertEqual(observed["strict_json_invalid_categories"], {})
        self.assertEqual(private["users"][0]["arms"]["A1"]["top10_asset_ids"], list(CONTROL))

    def test_all_native_truncations_are_counted_separately(self):
        documents = fixture(2)
        set_attempt(*documents, 0, "A1", finish="length", eos=False)
        set_attempt(*documents, 1, "A1", malformed=True, finish="length", eos=False)
        summary, _ = analyze(*documents)
        observed = summary["validity"]["by_arm"]["A1"]
        self.assertEqual(observed["native_status_counts"]["truncated"], 2)
        self.assertEqual(observed["raw_valid_count"], 1)
        self.assertEqual(observed["raw_invalid_categories"], {"truncated": 1})
        self.assertEqual(observed["native_complete_count"], 0)

    def test_timeout_and_unknown_finish_have_separate_operational_counts(self):
        documents = fixture(2)
        set_attempt(*documents, 0, "A1", parent_error="generation_hard_timeout")
        set_attempt(*documents, 1, "A1", finish="SYN unexpected finish", eos=False)
        summary, _ = analyze(*documents)
        observed = summary["validity"]["by_arm"]["A1"]
        self.assertEqual(observed["timeout_count"], 1)
        self.assertEqual(observed["unknown_completion_count"], 1)
        self.assertEqual(observed["native_status_counts"]["error"], 2)
        self.assertEqual(observed["strict_json_invalid_categories"], {})

    def test_duplicate_normalized_attempt_is_rejected(self):
        inputs, normalized, native = fixture()
        normalized["records"].append(copy.deepcopy(normalized["records"][0]))
        with self.assertRaisesRegex(c.InputError, "[Dd]uplicate"):
            analyze(inputs, normalized, native)

    def test_missing_normalized_attempt_is_rejected(self):
        inputs, normalized, native = fixture()
        normalized["records"].pop()
        with self.assertRaisesRegex(c.InputError, "Missing user-arm"):
            analyze(inputs, normalized, native)

    def test_wrong_mapping_binding_is_rejected(self):
        inputs, normalized, native = fixture()
        normalized["records"][1]["mapping_sha256"] = "1" * 64
        native["records"][1]["mapping_sha256"] = "1" * 64
        with self.assertRaisesRegex(c.InputError, "mapping/settings binding"):
            analyze(inputs, normalized, native)

    def test_changed_frozen_alias_map_is_rejected(self):
        inputs, normalized, native = fixture()
        aliases = inputs["users"][0]["arms"]["A1"]["aliases_by_position"]
        aliases[0], aliases[1] = aliases[1], aliases[0]
        normalized["inputs_sha256"] = c.sha(c.canonical(inputs))
        with self.assertRaisesRegex(c.InputError, "Mapping hash mismatch"):
            analyze(inputs, normalized, native)

    def test_wrong_inputs_digest_is_rejected(self):
        inputs, normalized, native = fixture()
        normalized["inputs_sha256"] = "0" * 64
        with self.assertRaisesRegex(c.InputError, "input binding"):
            analyze(inputs, normalized, native)

    def test_checksum_pinned_reader_rejects_changed_synthetic_input_file(self):
        original = c.canonical({"synthetic": "original"})
        changed = c.canonical({"synthetic": "changed"})
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder).resolve() / "synthetic-inputs.json"
            path.write_bytes(original)
            self.assertEqual(read_pinned(path, c.sha(original)), original)
            path.write_bytes(changed)
            with self.assertRaises(c.InputError):
                read_pinned(path, c.sha(original))
            self.assertEqual(path.read_bytes(), changed)

    def test_wrong_native_frozen_order_is_rejected(self):
        inputs, normalized, native = fixture(2)
        native["records"][:2] = native["records"][:2][::-1]
        with self.assertRaises(c.InputError):
            analyze(inputs, normalized, native)

    def test_native_fallback_tampering_is_rejected(self):
        documents = fixture()
        set_attempt(*documents, 0, "A1", worker_error="SYN transport failure")
        documents[2]["records"][1]["final_asset_ids"] = list(ASSETS[:10])
        with self.assertRaises(c.InputError):
            analyze(*documents)

    def test_preserves_full_validity_denominator_and_filters_only_ranking(self):
        documents = fixture(300)
        set_attempt(*documents, 123, "A1", parent_error="interrupted_completion_unknown_no_retry")
        before = [c.sha(c.canonical(document)) for document in documents]
        summary, private = analyze(*documents)
        self.assertEqual([c.sha(c.canonical(document)) for document in documents], before)
        validity = summary["validity"]
        self.assertEqual(validity["users"], 300)
        self.assertEqual(validity["transitions_a0_to_a1"],
                         dict(valid_valid=299, valid_invalid=1, invalid_valid=0, invalid_invalid=0))
        self.assertEqual(validity["by_arm"]["A0"]["raw_valid_count"], 300)
        self.assertEqual(validity["by_arm"]["A1"]["raw_valid_count"], 299)
        self.assertAlmostEqual(validity["a1_minus_a0_raw_invalidity_rate"], 1 / 300)
        self.assertEqual(validity["exact_mcnemar"]["two_sided_p_value"], 1)
        self.assertEqual(summary["both_raw_valid_ranking"]["users"], 299)
        self.assertEqual(summary["fallback_inclusive_ranking_descriptive"]["users"], 300)
        self.assertEqual([row["user_id"] for row in private["users"]],
                         documents[0]["protocol"]["users"])
        self.assertIsNone(private["users"][123]["ranking"])
        self.assertEqual(private["users"][123]["arms"]["A1"]["top10_asset_ids"], list(CONTROL))


if __name__ == "__main__":
    unittest.main()
