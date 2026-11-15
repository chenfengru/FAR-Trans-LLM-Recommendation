"""Configurable/cross-platform input freezes; synthetic data only, no models/metrics."""
import contextlib
import argparse
import copy
import csv
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import feature_manifest as legacy
import feature_interface_v2 as api
import freeze_seed0_features as freeze
from freeze_seed0_features import compare_documents


class ConfigurableInterfaceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.data = self.root / "custom-data"
        self.data.mkdir()
        self.baseline = self.root / "custom-baseline"
        self.baseline.mkdir()
        ids = [f"A{i:03}" for i in range(60)]
        self.assets = [{"ISIN": isin, "assetName": isin, "assetCategory": "Stock",
                        "timestamp": "2021-05-30"} for isin in ids]
        self.profiles = [{"customerID": f"U{i:03}", "timestamp": "2021-05-30"} for i in range(100)]
        self.trades = [{"customerID": p["customerID"], "ISIN": "A000", "transactionID": str(i + 1),
                        "transactionType": "Buy", "timestamp": "2021-05-31"} for i, p in enumerate(self.profiles)]
        self.prices = [{"ISIN": isin, "timestamp": "2021-05-30", "closePrice": "1"} for isin in ids]
        self.write_data()
        self.write_baseline(self.data, self.baseline)

    def write_data(self):
        for name, rows in (("transactions.csv", self.trades), ("asset_information.csv", self.assets),
                           ("customer_information.csv", self.profiles), ("close_prices.csv", self.prices)):
            with (self.data / name).open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
                writer.writeheader()
                writer.writerows(rows)

    def write_baseline(self, data, destination):
        users, contexts, _, assets, _ = api.generate(data, "2021-06-01")
        protocol = api.historical_protocol(data, users, assets)
        (destination / "protocol.json").write_bytes(legacy.canonical_bytes(protocol))
        (destination / "contexts.jsonl").write_bytes("".join(json.dumps(c) + "\n" for c in contexts.values()).encode())

    def build(self, output, data=None, baseline=None, freeze=False):
        with patch.dict(os.environ, {"PYTHONHASHSEED": "0"}), contextlib.redirect_stdout(io.StringIO()):
            return api.build_artifacts(data or self.data, baseline or self.baseline, output,
                                       regenerate_freeze=freeze)

    def test_custom_paths_confirmed_metadata_and_legacy_policy_unchanged(self):
        old_rules = copy.deepcopy(legacy.RULES)
        result = self.build(self.root / "custom-output", freeze=True)
        document = api.load_manifest(self.root / "custom-output/manifest.json", result["manifest_sha256"],
                                     self.root / "custom-output/frozen-baseline")
        self.assertEqual(document["schema_version"], 1)
        self.assertEqual(document["metadata_version"], 2)
        self.assertEqual(document["feature_policy"]["ranking_tie_break"], api.TIE_BREAK)
        self.assertEqual(document["status"], api.CONFIRMED_STATUS)
        self.assertEqual(legacy.RULES, old_rules)
        self.assertEqual(legacy.STATUS, "proposed_pending_team_agreement")
        self.assertFalse(result["ndcg_calculated"])
        self.assertEqual(result["model_calls"], 0)

    def test_build_from_fresh_baseline_uses_same_feature_payload(self):
        result = self.build(self.root / "freeze", freeze=True)
        built = self.build(self.root / "consume", baseline=self.root / "freeze/frozen-baseline")
        self.assertEqual(result["manifest_sha256"], built["manifest_sha256"])
        self.assertEqual(result["protocol_hash"], built["protocol_hash"])

    def test_digest_existing_validates_second_input_before_any_writes_and_preserves_sources(self):
        output = self.root / "existing-freeze"
        result = self.build(output / "run-a", freeze=True)
        manifest = output / "run-a/manifest.json"
        summary_path = self.root / "aggregate.json"
        summary = {"old_manifest_sha256": result["manifest_sha256"], "new_manifest_sha256": "0" * 64,
                   "historical_result": {"preserve": True}}
        summary_path.write_bytes(legacy.canonical_bytes(summary))
        original_summary = summary_path.read_bytes()
        args = argparse.Namespace(baseline_dir=output / "run-a/frozen-baseline", old_manifest=manifest,
            output_dir=output, digest_audit_dir=self.root / "new-audit", summary_path=summary_path)
        protected = {path: path.read_bytes() for path in (manifest, args.baseline_dir / "protocol.json",
                                                         args.baseline_dir / "contexts.jsonl")}
        with self.assertRaisesRegex(ValueError, "byte hash"):
            freeze.digest_existing(args)
        self.assertFalse(args.digest_audit_dir.exists())
        self.assertEqual(summary_path.read_bytes(), original_summary)
        summary["new_manifest_sha256"] = result["manifest_sha256"]
        summary_path.write_bytes(legacy.canonical_bytes(summary))
        with contextlib.redirect_stdout(io.StringIO()):
            freeze.digest_existing(args)
        updated = json.loads(summary_path.read_bytes())
        self.assertEqual({key: updated[key] for key in summary}, summary)
        self.assertEqual(updated["shared_comparison_v1"]["seed0_windows_v2"]["feature_rows"], 5000)
        self.assertTrue((args.digest_audit_dir / "seed0-v2/per-user-digest-audit.json").is_file())
        self.assertEqual({path: path.read_bytes() for path in protected}, protected)
        saved_summary = summary_path.read_bytes()
        with self.assertRaisesRegex(ValueError, "exists"):
            freeze.digest_existing(args)
        self.assertEqual(summary_path.read_bytes(), saved_summary)

    def test_build_rejects_old_drift_and_never_overwrites(self):
        path = self.baseline / "contexts.jsonl"
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        rows[0]["candidate_assets"][0], rows[0]["candidate_assets"][1] = rows[0]["candidate_assets"][1], rows[0]["candidate_assets"][0]
        path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "contexts differ"):
            self.build(self.root / "rejected")
        self.assertFalse((self.root / "rejected").exists())
        self.build(self.root / "freeze", freeze=True)
        with self.assertRaisesRegex(ValueError, "Output exists"):
            self.build(self.root / "freeze", freeze=True)

    def test_source_bytes_must_match_own_protocol(self):
        with (self.data / "transactions.csv").open("a") as stream:
            stream.write("U000,A001,999,Buy,2021-06-01\n")
        with self.assertRaisesRegex(ValueError, "Data bytes differ"):
            self.build(self.root / "bad", freeze=True)

    def test_lf_crlf_have_genuine_different_protocols_but_same_canonical_payload(self):
        other_data = self.root / "crlf-data"
        other_data.mkdir()
        for name in api.SOURCE_FILES:
            (other_data / name).write_bytes((self.data / name).read_bytes().replace(b"\n", b"\r\n"))
        other_baseline = self.root / "crlf-baseline"
        other_baseline.mkdir()
        self.write_baseline(other_data, other_baseline)
        a = self.build(self.root / "lf-freeze", freeze=True)
        b = self.build(self.root / "crlf-freeze", data=other_data, baseline=other_baseline, freeze=True)
        self.assertNotEqual(a["protocol_hash"], b["protocol_hash"])
        self.assertNotEqual(a["manifest_sha256"], b["manifest_sha256"])
        self.assertEqual(a["canonical_features_sha256"], b["canonical_features_sha256"])
        self.assertEqual(a["source_lf_normalized_sha256"], b["source_lf_normalized_sha256"])

    def test_no_truth_loader_or_ndcg_called_even_with_future_rows_present(self):
        self.trades.append({"customerID": "U000", "ISIN": "A059", "transactionID": "1000",
                            "transactionType": "Buy", "timestamp": "2021-06-01"})
        self.write_data()
        self.write_baseline(self.data, self.baseline)
        with patch.object(legacy.teacher, "load_data", side_effect=AssertionError("truth forbidden")), \
             patch.object(legacy.teacher, "ndcg10", side_effect=AssertionError("metric forbidden")):
            self.build(self.root / "historical-freeze", freeze=True)

    def test_seed_guard_rejects_wrong_environment_before_outputs(self):
        with patch.dict(os.environ, {"PYTHONHASHSEED": "1"}), self.assertRaisesRegex(ValueError, "fresh subprocess"):
            api.build_artifacts(self.data, self.baseline, self.root / "bad")
        self.assertFalse((self.root / "bad").exists())

    def test_reader_rejects_hash_order_policy_and_precision_mismatch(self):
        result = self.build(self.root / "freeze", freeze=True)
        path = self.root / "freeze/manifest.json"
        baseline = self.root / "freeze/frozen-baseline"
        with self.assertRaisesRegex(ValueError, "byte hash"):
            api.load_manifest(path, "0" * 64, baseline)
        original = json.loads(path.read_text())
        protocol, contexts = api.load_baseline(baseline)
        for mutation, error in (("order", "pool/order"), ("policy", "Policy metadata"), ("precision", "six decimals")):
            document = copy.deepcopy(original)
            if mutation == "order":
                document["users"][0]["candidate_ids"].reverse()
            elif mutation == "policy":
                document["feature_policy"]["ranking_tie_break"] = "asset_id"
            else:
                document["users"][0]["feature_rows"][0]["category_affinity"] = 1 / 3
            with self.subTest(mutation=mutation), self.assertRaisesRegex(ValueError, error):
                api.validate_document(document, protocol, contexts)

    def test_two_real_fresh_seed0_processes_produce_identical_artifacts(self):
        records = []
        environment = dict(os.environ, PYTHONHASHSEED="0", PYTHONDONTWRITEBYTECODE="1")
        for directory in ("a", "b"):
            command = [sys.executable, "-B", api.__file__, "freeze", "--data-dir", str(self.data),
                       "--baseline-dir", str(self.baseline), "--output-dir", str(self.root / directory)]
            result = subprocess.run(command, env=environment, capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
            records.append(json.loads((self.root / directory / "provenance.json").read_text()))
        self.assertNotEqual(records[0]["pid"], records[1]["pid"])
        self.assertEqual(records[0]["manifest_sha256"], records[1]["manifest_sha256"])
        self.assertEqual(records[0]["hash_probe"], records[1]["hash_probe"])

    def test_shared_consumer_rows_and_prompt_match_without_raw_data(self):
        result = self.build(self.root / "freeze", freeze=True)
        document = api.load_manifest(self.root / "freeze/manifest.json", result["manifest_sha256"],
                                     self.root / "freeze/frozen-baseline")
        uid = document["users"][0]["user_id"]
        rows = api.rows_for_user(document, uid)
        payload = json.loads(api.prompt_for_user(document, uid).split("Rows:\n")[1])
        self.assertEqual(payload, [[r["candidate_id"], r["prior_asset_buys"], r["category_affinity"], r["normalized_popularity"]]
                                   for r in rows])

    def test_comparison_separates_order_from_values_and_metadata(self):
        protocol, contexts = api.load_baseline(self.baseline)
        pools = api.pools_from_contexts(contexts)
        old, _, _ = legacy.build_document(self.data, protocol, pools)
        new, _, _ = api.confirmed_document(self.data, protocol, contexts)
        compared, _ = compare_documents(old, new)
        self.assertEqual(compared["counts"]["users_unchanged_feature_payload"], 100)
        entry = new["users"][0]
        entry["candidate_ids"][0], entry["candidate_ids"][1] = entry["candidate_ids"][1], entry["candidate_ids"][0]
        entry["feature_rows"][0], entry["feature_rows"][1] = entry["feature_rows"][1], entry["feature_rows"][0]
        compared, _ = compare_documents(old, new)
        self.assertEqual(compared["counts"]["users_permutation_only"], 1)
        self.assertEqual(compared["counts"]["common_candidate_rows_values_changed"], 0)

    def test_shared_digests_ignore_metadata_and_equivalent_number_spelling(self):
        protocol, contexts = api.load_baseline(self.baseline)
        document, _, _ = api.confirmed_document(self.data, protocol, contexts)
        original, private = api.comparison_digests(document)
        modified = copy.deepcopy(document)
        modified["protocol_hash"] = "b" * 64
        modified["status"] = "different_artifact_metadata"
        for entry in modified["users"]:
            for row in entry["feature_rows"]:
                if row["normalized_popularity"] == 0.0:
                    row["normalized_popularity"] = 0
        changed, _ = api.comparison_digests(modified)
        self.assertEqual(original, changed)
        self.assertNotEqual(api.sha(legacy.canonical_bytes(document)), api.sha(legacy.canonical_bytes(modified)))
        self.assertEqual(len(private), 100)
        self.assertNotIn('"U000"', json.dumps(original))

    def test_shared_digests_capture_user_order_candidate_order_and_values(self):
        protocol, contexts = api.load_baseline(self.baseline)
        document, _, _ = api.confirmed_document(self.data, protocol, contexts)
        original, _ = api.comparison_digests(document)
        reversed_users = copy.deepcopy(document)
        reversed_users["users"].reverse()
        changed, _ = api.comparison_digests(reversed_users)
        self.assertNotEqual(original["ordered_users_sha256"], changed["ordered_users_sha256"])
        swapped = copy.deepcopy(document)
        entry = swapped["users"][0]
        entry["candidate_ids"][0], entry["candidate_ids"][1] = entry["candidate_ids"][1], entry["candidate_ids"][0]
        entry["feature_rows"][0], entry["feature_rows"][1] = entry["feature_rows"][1], entry["feature_rows"][0]
        changed, _ = api.comparison_digests(swapped)
        self.assertEqual(original["ordered_users_sha256"], changed["ordered_users_sha256"])
        self.assertNotEqual(original["ordered_candidates_sha256"], changed["ordered_candidates_sha256"])
        numeric = copy.deepcopy(document)
        numeric["users"][0]["feature_rows"][0]["category_affinity"] = 0.999999
        changed, _ = api.comparison_digests(numeric)
        self.assertEqual(original["ordered_candidates_sha256"], changed["ordered_candidates_sha256"])
        self.assertNotEqual(original["ordered_six_decimal_features_sha256"], changed["ordered_six_decimal_features_sha256"])

    def test_shared_six_decimal_encoding_rejects_rounding_and_invalid_numbers(self):
        self.assertEqual(api.six_decimal_string(0), "0.000000")
        self.assertEqual(api.six_decimal_string(1.0), "1.000000")
        self.assertEqual(api.six_decimal_string(1e-6), "0.000001")
        for value in (0.1234567, float("nan"), float("inf"), True, -0.01, 1.01):
            with self.subTest(value=value), self.assertRaises(ValueError):
                api.six_decimal_string(value)

    def test_digest_export_reuses_existing_artifacts_without_raw_data(self):
        built = self.build(self.root / "freeze", freeze=True)
        path = self.root / "freeze/manifest.json"
        before = path.read_bytes()
        # Raw data is unavailable: exporting digests must only read saved manifest/baseline.
        self.data.rename(self.root / "data-not-at-original-path")
        report = api.export_comparison_digests(path, self.root / "freeze/frozen-baseline",
                                              self.root / "private-digests", built["manifest_sha256"])
        self.assertEqual(report["feature_rows"], 5000)
        self.assertTrue(report["source_provenance"]["own_baseline_order_validated"])
        private = json.loads((self.root / "private-digests/per-user-digest-audit.json").read_text())
        self.assertEqual(len(private), 100)
        self.assertIn("user_id", private[0])
        self.assertNotIn('"U000"', json.dumps(report))
        self.assertEqual(before, path.read_bytes())
        with self.assertRaisesRegex(ValueError, "output exists"):
            api.export_comparison_digests(path, self.root / "freeze/frozen-baseline", self.root / "private-digests")

    def test_digest_export_refuses_order_mismatch_against_own_baseline(self):
        built = self.build(self.root / "freeze", freeze=True)
        baseline = self.root / "freeze/frozen-baseline"
        path = baseline / "contexts.jsonl"
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        rows[0]["candidate_assets"].reverse()
        path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "candidate order differs"):
            api.export_comparison_digests(self.root / "freeze/manifest.json", baseline,
                                          self.root / "rejected-digests", built["manifest_sha256"])
        self.assertFalse((self.root / "rejected-digests").exists())

    def test_shared_serialization_is_domain_separated_utf8_with_one_lf(self):
        content = api.shared_payload_bytes("users", ["U001", "用户"])
        self.assertTrue(content.endswith(b"\n"))
        self.assertFalse(content.endswith(b"\n\n"))
        self.assertNotIn(b"\r", content)
        self.assertFalse(content.startswith(b"\xef\xbb\xbf"))
        self.assertIn("用户".encode(), content)
        self.assertEqual(json.loads(content), [api.SHARED_DIGEST_SPEC, "users", ["U001", "用户"]])
        self.assertNotEqual(api.sha(content), api.sha(api.shared_payload_bytes("candidates", ["U001", "用户"])))


if __name__ == "__main__":
    unittest.main()
