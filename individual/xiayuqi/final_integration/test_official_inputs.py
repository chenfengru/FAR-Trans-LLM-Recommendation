"""Only new adapter boundaries; all fixtures are invented, no real file access."""
import copy
import json
from pathlib import Path
import tempfile
from unittest import TestCase, main
from unittest.mock import Mock

from individual.xiayuqi.final_integration import official_inputs as adapter


def context(uid="SYN_USER_001"):
    assets = [f"SYN_ASSET_{i:03d}" for i in range(785)]
    row = {"id": assets[0], "name": "Invented", "attributes": ["category=x"],
           "metadata_timestamp": "2021-08-01"}
    return {"user_id": uid, "cutoff": adapter.CUTOFF,
            "profile": {"timestamp": "2021-08-01", "timestamp_is_placeholder": False, "note": "invented",
                        **{k: {"value": "invented", "status": "observed"}
                           for k in ("customerType", "riskLevel", "investmentCapacity")}},
            "history": [dict(row, buy_count=1)],
            "candidate_assets": [dict(row, id=a) for a in assets[:50]],
            "eligible_asset_ids": assets, "cold_start": False}


class OutcomeFreeAdapterTests(TestCase):
    def test_only_line_endings_may_differ_in_historical_helper(self):
        result = adapter.starter_equivalence(b"x = 1\r\n", b"x = 1\n")
        self.assertFalse(result["raw_equal"])
        self.assertTrue(result["crlf_to_lf_view_equal"])
        with self.assertRaises(ValueError):
            adapter.starter_equivalence(b"x = 2\r\n", b"x = 1\n")

    def test_date_gate_discards_cutoff_future_before_consumer(self):
        evidence = {}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "transactions.csv"
            path.write_text("timestamp,transactionID,transactionType\n2021-08-31,1,Buy\n"
                            "2021-09-01,NOT_AN_INTEGER,DO_NOT_INSPECT\n"
                            "2022-01-01,ALSO_POISON,DO_NOT_INSPECT\n", encoding="utf-8")
            rows = list(adapter.historical_csv_rows(path, adapter.CUTOFF, evidence))
        self.assertEqual([int(r["transactionID"]) for r in rows], [1])
        self.assertEqual(evidence["transactions.csv"]["max_retained_day"], "2021-08-31")

    def test_historical_gateway_forbids_truth_loader_and_restores(self):
        teacher = Mock()
        original_rows, original_loader = teacher.rows, teacher.load_data
        with adapter.historical_gateway(teacher, adapter.CUTOFF):
            with self.assertRaises(PermissionError):
                teacher.load_data("not-used", adapter.CUTOFF, 60)
        self.assertIs(teacher.rows, original_rows)
        self.assertIs(teacher.load_data, original_loader)

    def test_context_whitelist_rejects_outcomes_and_metadata_at_cutoff(self):
        ctx = context()
        adapter.validate_contexts([ctx], [ctx["user_id"]], ctx["eligible_asset_ids"])
        for mutation in ("relevant_count", "timestamp", "candidate_duplicate"):
            bad = copy.deepcopy(ctx)
            if mutation == "relevant_count":
                bad["relevant_count"] = 3
            elif mutation == "timestamp":
                bad["candidate_assets"][0]["metadata_timestamp"] = adapter.CUTOFF
            else:
                bad["candidate_assets"][1] = bad["candidate_assets"][0]
            with self.assertRaises(ValueError):
                adapter.validate_contexts([bad], [bad["user_id"]], bad["eligible_asset_ids"])

    def test_inventory_whitelist_pins_and_coverage(self):
        names = {"input-protocol.json", "users.txt"}
        raw = ("a" * 64 + "  input-protocol.json\n" + "b" * 64 + "  users.txt\n").encode()
        self.assertEqual(set(adapter.inventory_entries(raw, adapter.sha(raw), names)), names)
        for bad, pin in ((raw, "0" * 64), (raw.replace(b"users.txt", b"truth.json"), None),
                         (raw.splitlines(keepends=True)[0], None)):
            with self.assertRaises(ValueError):
                adapter.inventory_entries(bad, pin or adapter.sha(bad), names)

    def test_baseline_semantic_pin_and_original_user_order(self):
        ctx = context()
        baseline = {"cutoff": adapter.CUTOFF, "end_exclusive": "2021-10-31", "candidate_count": 50,
                    "k": 10, "exclude_seen": False, "cohort_selection": "warm",
                    "users": ["SYN_USER_001", "SYN_USER_002"], "eligible_assets": ctx["eligible_asset_ids"],
                    "source_sha256": {"invented": "f" * 64}}
        baseline["protocol_hash"] = adapter.sha(json.dumps(baseline, sort_keys=True).encode())
        official = {"source_sha256": baseline["source_sha256"]}
        adapter.validate_baseline_protocol(baseline, baseline["users"], official)
        with self.assertRaises(ValueError):
            adapter.validate_baseline_protocol(baseline, list(reversed(baseline["users"])), official)
        baseline["exclude_seen"] = True
        with self.assertRaises(ValueError):
            adapter.validate_baseline_protocol(baseline, baseline["users"], official)

    def test_complete_original_space_schema_control_and_no_alias_assignment(self):
        template = context()
        users = [f"SYN_USER_{i:03d}" for i in range(500)]
        contexts = [dict(template, user_id=uid) for uid in users]
        ids = [a["id"] for a in template["candidate_assets"]]
        features = [{"candidate_id": a, "prior_asset_buys": i % 5,
                     "category_affinity": 0.5, "normalized_popularity": 0.1}
                    for i, a in enumerate(ids)]
        entries = [{"user_id": uid, "candidate_ids": list(ids), "feature_rows": copy.deepcopy(features)} for uid in users]
        controls = adapter.controls_for(entries)
        protocol = adapter.input_protocol({"users_sha256": "a" * 64, "source_sha256": {}}, users,
                                          {"eligible_assets": template["eligible_asset_ids"]}, "b" * 64, "c" * 64)
        result = adapter.validate_content(protocol, contexts, entries, controls, users)
        self.assertEqual((result["users"], result["candidate_rows"], result["aliases_generated"]), (500, 25000, 0))
        controls[0]["control_top10"].reverse()
        with self.assertRaisesRegex(ValueError, "Control order"):
            adapter.validate_content(protocol, contexts, entries, controls, users)

    def test_access_guard_blocks_outcomes_and_models(self):
        for name in ("metrics.json", "per_user.csv", "truth.json", "predictions.csv"):
            with self.assertRaises(PermissionError):
                adapter.access_guard("open", (name, "r", 0))
        with self.assertRaises(PermissionError):
            adapter.access_guard("import", ("mlx.core",))


if __name__ == "__main__":
    main()
