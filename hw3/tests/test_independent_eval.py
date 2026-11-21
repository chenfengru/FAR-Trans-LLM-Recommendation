"""Synthetic-only checks; no real future labels, saved model runs or datasets."""
import copy
import contextlib
import io
import json
import math
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from hw3.evaluation import checks as c
from hw3.evaluation import independent_eval as e
from hw3.tests.synthetic_evaluator_fixture import arm_input, bind_synthetic, make_example, raw_for_assets


class MetricsTests(unittest.TestCase):
    def test_nonzero_invalidity_difference_is_a1_minus_a0(self):
        inputs, attempts, truth = make_example()
        # User 3's formerly valid A1 now fails: A0 invalid=2, A1 invalid=3.
        attempts["records"][5]["raw_text"] = "malformed"
        summary, _ = e.evaluate(inputs, attempts, truth)
        self.assertEqual(summary["arms"]["A0"]["raw_invalid_rate"], 0.5)
        self.assertEqual(summary["arms"]["A1"]["raw_invalid_rate"], 0.75)
        self.assertEqual(summary["paired_descriptive"]["invalidity"],
                         {"n": 4, "mean_difference": 0.25, "positive": 1, "negative": 0, "zero": 3})

    def test_hand_worked_four_user_metrics_and_paired_signs(self):
        inputs, attempts, truth = make_example()
        before = copy.deepcopy((inputs, attempts, truth))
        s, rows = e.evaluate(inputs, attempts, truth)
        d = 1 / math.log2(3)  # only A1's first user hits at rank two
        self.assertEqual(s["arms"]["A0"]["ndcg_at_10_all_users"], 0.5)
        self.assertAlmostEqual(s["arms"]["A1"]["ndcg_at_10_all_users"], (1 + d) / 4)
        self.assertAlmostEqual(s["arms"]["A0"]["ndcg_at_10_nonempty"], 2 / 3)
        self.assertAlmostEqual(s["arms"]["A1"]["ndcg_at_10_nonempty"], (1 + d) / 3)
        for arm in c.ARMS:
            self.assertEqual(s["arms"][arm]["raw_invalid_rate"], 0.5)
            self.assertEqual(s["arms"][arm]["control_fallback_count"], 2)
            self.assertEqual(s["arms"][arm]["nonempty_truth_users"], 3)
        self.assertEqual(s["validity_transitions_a0_to_a1"],
                         {"valid_valid": 1, "valid_invalid": 1, "invalid_valid": 1, "invalid_invalid": 1})
        self.assertEqual(s["both_raw_valid"], {"users": 1, "fraction_of_all_users": 0.25,
                                              "mean_overlap_at_10": 0.5, "exact_order_agreement_rate": 0.0})
        paired = s["paired_descriptive"]
        self.assertAlmostEqual(paired["ndcg_all_users"]["mean_difference"], (d - 1) / 4)
        self.assertEqual({k: paired["ndcg_all_users"][k] for k in ("n", "positive", "negative", "zero")},
                         {"n": 4, "positive": 1, "negative": 2, "zero": 1})
        self.assertEqual(paired["invalidity"], {"n": 4, "mean_difference": 0.0, "positive": 1, "negative": 1, "zero": 2})
        self.assertEqual(s["difference_direction"], "A1-A0")
        self.assertEqual(s["statistical_unit"], "user")
        self.assertEqual(s["inferential_statistics"]["status"], "implemented_proposal_not_frozen")
        self.assertEqual(s["inferential_statistics"]["methods"],
                         ["two_sided_exact_mcnemar", "paired_user_percentile_bootstrap"])
        self.assertEqual(rows[3]["arms"]["A0"]["ndcg_at_10"], 0.0)
        self.assertEqual((inputs, attempts, truth), before)

    def test_multi_relevant_ideal_keeps_eligible_out_of_pool_truth(self):
        inputs, attempts, truth = make_example()
        truth["users"][0]["relevant_asset_ids"].append("SYN-OUTSIDE-POOL")
        _, rows = e.evaluate(inputs, attempts, truth)
        self.assertAlmostEqual(rows[0]["arms"]["A0"]["ndcg_at_10"], 1 / (1 + 1 / math.log2(3)))
        self.assertEqual(e.ndcg10([f"SYN-X{i}" for i in range(10)], set()), 0.0)
        with self.assertRaises(c.InputError):
            e.ndcg10(["SYN-X"] * 10, {"SYN-X"})

    def test_empty_conditional_subsets_are_null_not_zero(self):
        inputs, attempts, truth = make_example()
        for attempt in attempts["records"]:
            attempt.update(status="error", raw_text=None)
        for row in truth["users"]:
            row["relevant_asset_ids"] = []
        s, rows = e.evaluate(inputs, attempts, truth)
        self.assertEqual(s["both_raw_valid"]["users"], 0)
        self.assertIsNone(s["both_raw_valid"]["mean_overlap_at_10"])
        self.assertIsNone(s["both_raw_valid"]["exact_order_agreement_rate"])
        self.assertEqual(s["paired_descriptive"]["ndcg_nonempty"]["n"], 0)
        self.assertIsNone(s["paired_descriptive"]["ndcg_nonempty"]["mean_difference"])
        for arm in c.ARMS:
            self.assertEqual(s["arms"][arm]["ndcg_at_10_all_users"], 0.0)
            self.assertIsNone(s["arms"][arm]["ndcg_at_10_nonempty"])
            self.assertEqual(s["arms"][arm]["nonempty_truth_users"], 0)
        self.assertTrue(all(r["overlap_at_10"] is None for r in rows))
        self.assertIn(b"null", c.canonical(s))

    def test_exact_agreement_and_overlap_are_asset_not_alias_based(self):
        inputs, attempts, truth = make_example()
        frozen = inputs["users"][0]
        attempts["records"][1]["raw_text"] = raw_for_assets(frozen, "A1", frozen["candidate_ids"][:10])
        self.assertNotEqual(attempts["records"][0]["raw_text"], attempts["records"][1]["raw_text"])
        s, _ = e.evaluate(inputs, attempts, truth)
        self.assertEqual(s["both_raw_valid"]["mean_overlap_at_10"], 1.0)
        self.assertEqual(s["both_raw_valid"]["exact_order_agreement_rate"], 1.0)

    def test_both_valid_and_nonempty_truth_populations_are_independent(self):
        inputs, attempts, truth = make_example()
        for attempt in attempts["records"]:
            attempt.update(status="error", raw_text=None)
        s, _ = e.evaluate(inputs, attempts, truth)
        self.assertIsNone(s["both_raw_valid"]["mean_overlap_at_10"])
        self.assertEqual(s["arms"]["A0"]["nonempty_truth_users"], 3)
        self.assertEqual(s["arms"]["A0"]["ndcg_at_10_nonempty"], 0.0)
        inputs, attempts, truth = make_example()
        for row in truth["users"]:
            row["relevant_asset_ids"] = []
        s, _ = e.evaluate(inputs, attempts, truth)
        self.assertEqual(s["both_raw_valid"]["mean_overlap_at_10"], 0.5)
        self.assertIsNone(s["arms"]["A0"]["ndcg_at_10_nonempty"])

    def test_invalid_fallback_is_never_inverse_mapped_even_with_alias_like_assets(self):
        inputs, attempts, truth = make_example()
        assets = list(c.ALIASES)  # deliberate namespace collision, not real asset IDs
        inputs["protocol"]["eligible_assets"] = sorted(assets)
        for frozen in inputs["users"]:
            frozen["candidate_ids"] = list(assets)
            for asset, row in zip(assets, frozen["feature_rows"]):
                row["candidate_id"] = asset
            frozen["control_asset_ids"] = assets[:10]
            frozen["arms"] = {"A0": arm_input(assets, frozen["feature_rows"], c.ALIASES),
                              "A1": arm_input(assets, frozen["feature_rows"], c.ALIASES[1:] + c.ALIASES[:1])}
        for attempt in attempts["records"]:
            frozen = next(r for r in inputs["users"] if r["user_id"] == attempt["user_id"])
            attempt.update(mapping_sha256=frozen["arms"][attempt["arm"]]["mapping_sha256"], status="error", raw_text=None)
        for row in truth["users"]:
            row["relevant_asset_ids"] = []
        bind_synthetic(inputs, attempts, truth)
        with patch.object(c, "inverse_valid", side_effect=AssertionError("Fallback must not be mapped")):
            _, rows = e.evaluate(inputs, attempts, truth)
        self.assertTrue(all(r["arms"][a]["asset_ids"] == assets[:10] for r in rows for a in c.ARMS))
        self.assertTrue(all(r["arms"][a]["ranking_source"] == "control_fallback_asset_ids" for r in rows for a in c.ARMS))


class RawValidationTests(unittest.TestCase):
    def test_independent_strict_json_cases(self):
        good = c.ALIASES[:10]
        cases = [
            (json.dumps(good), "returned", True, None),
            (" \n" + json.dumps(good) + "\t", "returned", True, None),
            (json.dumps([good[0]] * 10), "returned", False, "duplicate"),
            (json.dumps(good[:9] + ["C99"]), "returned", False, "out_of_pool"),
            (json.dumps(good[:9] + ["C1"]), "returned", False, "out_of_pool"),
            (json.dumps(good[:9] + [" C10"]), "returned", False, "out_of_pool"),
            ("```json\n" + json.dumps(good) + "\n```", "returned", False, "invalid_json"),
            (json.dumps(good) + " explanation", "returned", False, "invalid_json"),
            (json.dumps({"ranked_ids": good}), "returned", False, "not_array"),
            (json.dumps(good[:9]), "returned", False, "wrong_length"),
            (json.dumps(good + ["C11"]), "returned", False, "wrong_length"),
            (json.dumps(good[:9] + [True]), "returned", False, "non_string"),
            ("null", "returned", False, "not_array"),
            ("[NaN]", "returned", False, "invalid_json"),
            ("[Infinity]", "returned", False, "invalid_json"),
            ("{\"x\":1,\"x\":2}", "returned", False, "invalid_json"),
            (json.dumps(good)[:-1], "returned", False, "invalid_json"),
            (json.dumps(good)[:-1], "truncated", False, "truncated"),
            (json.dumps(good), "truncated", True, None),
            (None, "truncated", False, "truncated"),
            (None, "error", False, "error"), (None, "missing", False, "missing")]
        for text, status, valid, reason in cases:
            with self.subTest(status=status, reason=reason, text=text):
                actual = c.classify_raw({"status": status, "raw_text": text}, c.ALIASES)
                self.assertEqual(actual[:2], (valid, reason))
                self.assertEqual(actual[2], good if valid else None)

    def test_each_invalid_category_uses_control_and_preserves_all_users(self):
        for status, text in (("returned", '["C01"]'), ("returned", json.dumps(["C01"] * 10)),
                             ("returned", json.dumps(c.ALIASES[:9] + ["C99"])),
                             ("returned", "malformed"), ("truncated", '["C01"'), ("error", None), ("missing", None)):
            with self.subTest(status=status, text=text):
                inputs, attempts, truth = make_example()
                attempts["records"][0].update(status=status, raw_text=text)
                s, rows = e.evaluate(inputs, attempts, truth)
                self.assertEqual(s["users"], 4)
                self.assertFalse(rows[0]["arms"]["A0"]["raw_valid"])
                self.assertEqual(rows[0]["arms"]["A0"]["asset_ids"], inputs["users"][0]["control_asset_ids"])


class InputIntegrityTests(unittest.TestCase):
    def test_template_change_in_both_arms_of_one_user_is_detected(self):
        inputs, attempts, truth = make_example()
        for arm in inputs["users"][0]["arms"].values():
            arm["feature_payload"] = "changed template " + arm["feature_payload"]
            arm["prompt"] = "changed template " + arm["prompt"]
        bind_synthetic(inputs, attempts, truth)
        with self.assertRaises(c.InputError):
            e.evaluate(inputs, attempts, truth)

    def test_missing_duplicate_extra_routing_and_unknown_native_status_fail(self):
        for kind in ("missing", "duplicate", "extra", "wrong_type", "status", "missing_with_text"):
            with self.subTest(kind=kind):
                inputs, attempts, truth = make_example()
                if kind == "missing":
                    attempts["records"].pop()
                elif kind == "duplicate":
                    attempts["records"].append(copy.deepcopy(attempts["records"][0]))
                elif kind == "extra":
                    attempts["records"][0]["user_id"] = "SYN-UNKNOWN"
                elif kind == "wrong_type":
                    attempts["records"][0]["user_id"] = ["SYN-USER-1"]
                elif kind == "status":
                    attempts["records"][0]["status"] = "native_unknown_finish_reason"
                else:
                    attempts["records"][0]["status"] = "missing"
                with self.assertRaises(c.InputError):
                    e.evaluate(inputs, attempts, truth)

    def test_attempt_record_order_does_not_break_user_pairing(self):
        inputs, attempts, truth = make_example()
        expected = e.evaluate(inputs, attempts, truth)
        attempts["records"].reverse()
        actual = e.evaluate(inputs, attempts, truth)
        # Artifact digest preserves file-record order; metrics/pairing do not depend on it.
        expected[0].pop("input_digests")
        actual[0].pop("input_digests")
        self.assertEqual(expected, actual)

    def test_candidate_order_feature_parity_mapping_and_prompt_checks(self):
        for kind in ("candidate_order", "candidate_membership", "features", "duplicate_alias", "wrong_vocab",
                     "mapping_hash", "mapping_vs_payload", "header", "suffix", "prompt", "settings", "a0", "a1_identity"):
            with self.subTest(kind=kind):
                inputs, attempts, truth = make_example()
                frozen = inputs["users"][0]
                arm = frozen["arms"]["A1"]
                if kind == "candidate_order":
                    arm["candidate_ids"][0], arm["candidate_ids"][1] = arm["candidate_ids"][1], arm["candidate_ids"][0]
                elif kind == "candidate_membership":
                    arm["candidate_ids"][0] = "SYN-OUTSIDE-POOL"
                elif kind == "features":
                    arm["feature_payload"] = arm["feature_payload"].replace("0.25", "0.75", 1)
                elif kind == "duplicate_alias":
                    arm["aliases_by_position"][0] = arm["aliases_by_position"][1]
                elif kind == "wrong_vocab":
                    arm["aliases_by_position"][0] = "C99"
                elif kind == "mapping_hash":
                    arm["mapping_sha256"] = "0" * 64
                elif kind == "mapping_vs_payload":
                    arm["aliases_by_position"].reverse()
                    arm["mapping_sha256"] = c.mapping_hash(arm["candidate_ids"], arm["aliases_by_position"])
                elif kind == "header":
                    arm["feature_payload"] = "changed " + arm["feature_payload"]
                    arm["prompt"] = "changed " + arm["prompt"]
                elif kind == "suffix":
                    arm["prompt"] += "changed"
                elif kind == "prompt":
                    arm["prompt"] = "unrelated"
                elif kind == "settings":
                    arm["settings_sha256"] = "c" * 64
                elif kind == "a0":
                    frozen["arms"]["A0"] = copy.deepcopy(arm)
                else:
                    frozen["arms"]["A1"] = copy.deepcopy(frozen["arms"]["A0"])
                bind_synthetic(inputs, attempts, truth)
                with self.assertRaises(c.InputError):
                    e.evaluate(inputs, attempts, truth)

    def test_wrong_input_protocol_attempt_mapping_and_truth_binding_fail(self):
        for kind in ("attempt_input", "attempt_protocol", "attempt_mapping", "attempt_settings",
                     "truth_input", "truth_protocol", "truth_missing", "truth_order", "truth_duplicate",
                     "truth_outside_universe", "control_aliases", "control_duplicate", "feature_boolean",
                     "feature_precision", "users_order", "interval", "extra_schema"):
            with self.subTest(kind=kind):
                inputs, attempts, truth = make_example()
                if kind.startswith("attempt_"):
                    if kind == "attempt_input":
                        attempts["inputs_sha256"] = "0" * 64
                    elif kind == "attempt_protocol":
                        attempts["protocol_hash"] = "0" * 64
                    else:
                        attempts["records"][0][kind.removeprefix("attempt_") + "_sha256"] = "0" * 64
                elif kind == "truth_input":
                    truth["inputs_sha256"] = "0" * 64
                elif kind == "truth_protocol":
                    truth["protocol_hash"] = "0" * 64
                elif kind == "truth_missing":
                    truth["users"].pop()
                elif kind == "truth_order":
                    truth["users"].reverse()
                elif kind == "truth_duplicate":
                    truth["users"][0]["relevant_asset_ids"] *= 2
                elif kind == "truth_outside_universe":
                    truth["users"][0]["relevant_asset_ids"] = ["SYN-INELIGIBLE"]
                elif kind == "control_aliases":
                    inputs["users"][0]["control_asset_ids"] = c.ALIASES[:10]
                elif kind == "control_duplicate":
                    inputs["users"][0]["control_asset_ids"] *= 2
                elif kind == "feature_boolean":
                    inputs["users"][0]["feature_rows"][0]["prior_asset_buys"] = True
                elif kind == "feature_precision":
                    inputs["users"][0]["feature_rows"][0]["category_affinity"] = 0.1234567
                elif kind == "users_order":
                    inputs["users"].reverse()
                elif kind == "interval":
                    inputs["protocol"]["end_exclusive"] = inputs["protocol"]["cutoff"]
                else:
                    inputs["native_log"] = "not an accepted schema"
                with self.assertRaises(c.InputError):
                    e.evaluate(inputs, attempts, truth)


class PrivateOutputTests(unittest.TestCase):
    def repository(self, path):
        subprocess.run(["git", "init", "--quiet", str(path)], check=True, capture_output=True)
        (path / ".gitignore").write_text("/outputs/\n", encoding="utf-8")

    def test_ignored_output_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.repository(root)
            summary, rows = e.evaluate(*make_example())
            target = root / "outputs/synthetic"
            e.save_result(target, summary, rows, root=root)
            before = (target / "per_user.json").read_bytes()
            self.assertEqual(json.loads((target / "summary.json").read_bytes()), summary)
            with self.assertRaises(c.InputError):
                e.save_result(target, {}, [], root=root)
            self.assertEqual((target / "per_user.json").read_bytes(), before)

    def test_unignored_external_and_git_unavailable_outputs_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.repository(root)
            for target in (root / "public", root.parent / "outside-this-repository"):
                with self.subTest(target=target), self.assertRaises(c.InputError):
                    e.private_destination(target, root=root)
            with patch.object(e.subprocess, "run", side_effect=OSError("synthetic failure")), self.assertRaises(c.InputError):
                e.private_destination(root / "outputs/unavailable", root=root)
            self.assertFalse((root / "public").exists())

    def test_ignored_but_tracked_target_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.repository(root)
            target = root / "outputs/tracked"
            target.mkdir(parents=True)
            file = target / "summary.json"
            file.write_text("synthetic", encoding="utf-8")
            subprocess.run(["git", "-C", str(root), "add", "-f", "--", "outputs/tracked/summary.json"], check=True, capture_output=True)
            file.unlink()
            target.rmdir()
            with self.assertRaises(c.InputError):
                e.private_destination(target, root=root)

    def test_pinned_json_and_strict_envelope_parsing(self):
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "synthetic.json"
            file.write_bytes(b'{"x":1,"x":2}')
            with self.assertRaises(c.InputError):
                e.read_pinned(file, c.sha(file.read_bytes()))
            file.write_bytes(b'{"x":NaN}')
            with self.assertRaises(c.InputError):
                e.read_pinned(file, c.sha(file.read_bytes()))
            file.write_bytes(b'{"x":1}')
            with self.assertRaises(c.InputError):
                e.read_pinned(file, "0" * 64)
            self.assertEqual(e.read_pinned(file, c.sha(file.read_bytes())), {"x": 1})

    def test_cli_checksum_failure_is_redacted_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.repository(root)
            args = ["--output-dir", str(root / "outputs/refused")]
            for name, document in zip(("inputs", "attempts", "truth"), make_example()):
                file = root / (name + ".json")
                file.write_bytes(c.canonical(document))
                args += ["--" + name, str(file), "--" + name + "-sha256", "0" * 64]
            original = e.private_destination
            with patch.object(e, "private_destination", side_effect=lambda path: original(path, root=root)), \
                 contextlib.redirect_stderr(io.StringIO()) as error, self.assertRaises(SystemExit) as exit_status:
                e.main(args)
            self.assertEqual(exit_status.exception.code, 2)
            self.assertNotIn("SYN-USER", error.getvalue())
            self.assertNotIn("SYN-ASSET", error.getvalue())
            self.assertNotIn(str(root), error.getvalue())
            self.assertFalse((root / "outputs").exists())


if __name__ == "__main__":
    unittest.main()
