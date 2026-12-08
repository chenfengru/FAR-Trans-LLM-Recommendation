"""Input bridge tests: CSVs contain invented records only."""
import copy
import csv
import io
import json
from pathlib import Path
import tempfile
import unittest

from . import input_bridge as b

CUTOFF = "2021-05-01"


def source_bytes(extra=None):
    rows = {
        "asset_information.csv": [
            {"ISIN": f"S{i:02}", "timestamp": "2021-01-01"} for i in range(60)],
        "customer_information.csv": [
            {"customerID": u, "timestamp": "2021-01-01"} for u in ("alice", "bob", "cold")],
        "close_prices.csv": [
            {"ISIN": f"S{i:02}", "timestamp": "2021-01-01", "closePrice": "1"}
            for i in range(60)],
        "transactions.csv": [
            {"transactionID": "1", "customerID": "alice", "ISIN": "S02",
             "transactionType": "Buy", "timestamp": "2021-04-30 10:00:00"},
            {"transactionID": "2", "customerID": "alice", "ISIN": "S01",
             "transactionType": "Buy", "timestamp": "2021-04-29"},
            {"transactionID": "3", "customerID": "bob", "ISIN": "S01",
             "transactionType": "Buy", "timestamp": "2021-03-01"},
            {"transactionID": "4", "customerID": "unprofiled", "ISIN": "S03",
             "transactionType": "Buy", "timestamp": "2021-02-01"},
        ],
    }
    for name, additions in (extra or {}).items():
        rows[name].extend(additions)
    result = {}
    for name, records in rows.items():
        out = io.StringIO(newline="")
        writer = csv.DictWriter(out, fieldnames=b.FIELDS[name], lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)
        result[name] = out.getvalue().encode()
    return result


def read(raw):
    with tempfile.TemporaryDirectory() as tmp:
        paths = {name: Path(tmp) / name for name in raw}
        for name, path in paths.items():
            path.write_bytes(raw[name])
        return b.read_sources(paths, cutoff=CUTOFF,
                              expected_sha256={n: b.sha(v) for n, v in raw.items()})


def prepared(raw=None, **kw):
    data, receipts = read(raw or source_bytes())
    return b.build_bundle(data, receipts, cutoff=CUTOFF, **kw), data, receipts


class InputBridgeTests(unittest.TestCase):
    def test_population_and_eligibility_are_historical(self):
        bundle, _, _ = prepared()
        self.assertEqual(bundle["manifest"]["full_warm_users"], ["alice", "bob"])
        self.assertEqual(len(bundle["manifest"]["eligible_assets"]), 60)
        self.assertEqual(len(bundle["records"]), 2)

    def test_recent_pool_feature_arithmetic_and_control(self):
        bundle, _, _ = prepared()
        row = bundle["records"][0]["payload"]
        self.assertEqual(row["ordered_candidates"][:4], ["S02", "S01", "S03", "S00"])
        self.assertEqual(row["features"][0],
                         {"asset_id": "S02", "historical_buy_count": 1,
                          "latest_buy_day": "2021-04-30", "buy_age_days": 1,
                          "distinct_buyers": 1})
        self.assertEqual(row["features"][1]["distinct_buyers"], 2)
        self.assertEqual(bundle["records"][0]["reference_only"]["restricted_latest_buy_top10"],
                         row["ordered_candidates"][:10])
        self.assertIsNone(row["features"][3]["latest_buy_day"])
        self.assertIsNone(row["features"][3]["buy_age_days"])
        self.assertEqual(len(row["ordered_candidates"]), 50)
        self.assertEqual(len(set(bundle["records"][0]["reference_only"]["restricted_latest_buy_top10"])), 10)

    def test_future_poison_never_reaches_numeric_or_id_consumers(self):
        poison = {"transactionID": "NOT-AN-INT", "customerID": "FUTURE",
                  "ISIN": "OUTCOME", "transactionType": "LABEL",
                  "timestamp": "2021-05-01"}
        raw = source_bytes({
            "transactions.csv": [poison],
            "close_prices.csv": [{"ISIN": "FUTURE", "timestamp": "2021-05-02",
                                  "closePrice": "NOT-A-NUMBER"}],
            "customer_information.csv": [{"customerID": "FUTURE", "timestamp": "2021-05-02"}],
            "asset_information.csv": [{"ISIN": "FUTURE", "timestamp": "2021-05-02"}]})
        old, _, _ = prepared()
        new, _, _ = prepared(raw)
        self.assertEqual(old["records"], new["records"])
        self.assertEqual(old["manifest"]["g0_cohort_sha256"],
                         new["manifest"]["g0_cohort_sha256"])
        self.assertNotEqual(old["manifest_sha256"], new["manifest_sha256"])
        self.assertNotIn("OUTCOME", json.dumps(new))
        self.assertNotIn("FUTURE", json.dumps(new))

    def test_exact_dedup_before_negative_exclusion(self):
        neg = {"transactionID": "-1", "customerID": "alice", "ISIN": "S59",
               "transactionType": "Buy", "timestamp": "2021-04-01"}
        _, receipts = read(source_bytes({"transactions.csv": [neg, neg]}))
        r = receipts["transactions.csv"]
        self.assertEqual(r["exact_duplicate_transactions"], 1)
        self.assertEqual(r["negative_id_transactions"], 1)

    def test_distinct_transactions_preserve_repeated_purchase_counts(self):
        raw = source_bytes({"transactions.csv": [
            {"transactionID": "5", "customerID": "alice", "ISIN": "S02",
             "transactionType": "Buy", "timestamp": "2021-04-30 10:00:00"}]})
        bundle, _, _ = prepared(raw)
        payload = bundle["records"][0]["payload"]
        self.assertEqual(payload["features"][0]["historical_buy_count"], 2)
        self.assertEqual(payload["features"][0]["distinct_buyers"], 1)
        self.assertEqual(len(payload["candidate_buy_sequence"]), 3)

    def test_sell_does_not_change_buy_features(self):
        bundle, _, _ = prepared(source_bytes({"transactions.csv": [
            {"transactionID": "5", "customerID": "alice", "ISIN": "S59",
             "transactionType": "Sell", "timestamp": "2021-04-30"}]}))
        base, _, _ = prepared()
        self.assertEqual(bundle["records"], base["records"])

    def test_future_row_in_direct_snapshot_rejected(self):
        _, data, _ = prepared()
        data["transactions.csv"][0]["timestamp"] = CUTOFF
        with self.assertRaises(ValueError):
            b.snapshot_inputs(data, cutoff=CUTOFF)

    def test_zero_price_and_future_metadata_do_not_establish_eligibility(self):
        raw = source_bytes({
            "asset_information.csv": [{"ISIN": "FUT", "timestamp": CUTOFF},
                                       {"ISIN": "ZERO", "timestamp": "2021-01-01"}],
            "close_prices.csv": [{"ISIN": "FUT", "timestamp": "2021-01-01", "closePrice": "1"},
                                 {"ISIN": "ZERO", "timestamp": "2021-01-01", "closePrice": "0"}]})
        bundle, _, _ = prepared(raw)
        self.assertNotIn("FUT", bundle["manifest"]["eligible_assets"])
        self.assertNotIn("ZERO", bundle["manifest"]["eligible_assets"])

    def test_source_pins_checked_before_csv_decode(self):
        raw = source_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            paths = {n: Path(tmp) / n for n in raw}
            for n, p in paths.items():
                p.write_bytes(raw[n])
            with self.assertRaises(ValueError):
                b.read_sources(paths, cutoff=CUTOFF, expected_sha256={n: "0"*64 for n in raw})

    def test_trusted_cohort_and_universe_mismatch_stop(self):
        for key in ("expected_cohort_sha256", "expected_universe_sha256"):
            with self.assertRaises(ValueError):
                prepared(**{key: "0"*64})

    def test_selected_users_fixed_order_no_label_selection(self):
        bundle, data, receipts = prepared(selected_users=["bob", "alice"])
        self.assertEqual(bundle["manifest"]["selected_users"], ["bob", "alice"])
        self.assertEqual(bundle["records"][0]["payload"]["user_id"], "bob")
        for users in (["alice", "alice"], ["cold"], ["unknown"], []):
            with self.assertRaises(ValueError):
                b.build_bundle(data, receipts, cutoff=CUTOFF, selected_users=users)

    def test_independent_reconstruction_validation_and_external_pin(self):
        bundle, data, receipts = prepared()
        args = dict(cutoff=CUTOFF, expected_manifest_sha256=bundle["manifest_sha256"])
        self.assertTrue(b.validate_bundle(bundle, data, receipts, **args)["valid"])
        with self.assertRaises(ValueError):
            b.validate_bundle(bundle, data, receipts, cutoff=CUTOFF,
                              expected_manifest_sha256="0"*64)

    def test_resealed_candidate_or_feature_tampering_still_fails(self):
        bundle, data, receipts = prepared()
        for change in ("feature", "pool", "extra"):
            bad = copy.deepcopy(bundle)
            p = bad["records"][0]["payload"]
            if change == "feature":
                p["features"][0]["buy_age_days"] = 0
            elif change == "pool":
                p["ordered_candidates"].reverse()
            else:
                p["future_truth"] = []
            bad["records"][0]["sha256"] = b.sha(b.canonical(p))
            bad["manifest"]["records_sha256"] = b.sha(b.canonical(bad["records"]))
            bad["manifest_sha256"] = b.sha(b.canonical(bad["manifest"]))
            with self.assertRaises(ValueError):
                b.validate_bundle(bad, data, receipts, cutoff=CUTOFF,
                                  expected_manifest_sha256=bad["manifest_sha256"])

    def test_unknown_projected_and_receipt_fields_rejected(self):
        _, data, receipts = prepared()
        bad = copy.deepcopy(data)
        bad["transactions.csv"][0]["truth"] = "NO"
        with self.assertRaises(ValueError):
            b.snapshot_inputs(bad, cutoff=CUTOFF)
        receipts["transactions.csv"]["truth"] = "NO"
        with self.assertRaises(ValueError):
            b.build_bundle(data, receipts, cutoff=CUTOFF)

    def test_timestamp_sequence_has_explicit_synthetic_tie_order(self):
        bundle, _, _ = prepared(source_bytes({"transactions.csv": [
            {"transactionID": "6", "customerID": "alice", "ISIN": "S01",
             "transactionType": "Buy", "timestamp": "2021-04-30T10:00:00"}]}))
        seq = bundle["records"][0]["payload"]["candidate_buy_sequence"]
        self.assertEqual([e["asset_id"] for e in seq], ["S01", "S01", "S02"])
        self.assertEqual(seq[-1]["timestamp"], "2021-04-30T10:00:00.000000")

    def test_canonical_serialization_and_no_truth_contract(self):
        bundle, _, _ = prepared()
        self.assertEqual(b.canonical(bundle), b.canonical(copy.deepcopy(bundle)))
        self.assertTrue(b.canonical(bundle).endswith(b"\n"))
        self.assertEqual(bundle["manifest"]["status"], "proposal_not_prompt_ready")
        self.assertEqual(bundle["manifest"]["alias_status"], "not_assigned")
        forbidden = {"truth", "future_truth", "label", "labels", "relevance", "score"}
        def walk(v):
            if isinstance(v, dict):
                self.assertFalse(forbidden & set(v))
                for item in v.values():
                    walk(item)
            elif isinstance(v, list):
                for item in v:
                    walk(item)
        walk(bundle)


if __name__ == "__main__":
    unittest.main()
