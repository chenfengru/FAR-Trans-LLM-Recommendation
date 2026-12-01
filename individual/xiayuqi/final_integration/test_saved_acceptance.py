"""Invented 500-user saved-output acceptance checks; no files, models or scores."""
import copy
import csv
import io
import json
from unittest import TestCase, main
from unittest.mock import patch

from individual.xiayuqi.final_integration import saved_acceptance as a
from individual.xiayuqi.final_integration.test_official_inputs import context


def reseal(case):
    document, mappings, policy, config, attempts = case
    mappings["ordered_mappings_sha256"] = a.fingerprint([
        {"user_id": u["user_id"], "mapping_sha256": u["mapping_sha256"]} for u in mappings["users"]])
    config.update(mappings_sha256=a.fingerprint(mappings), policy_sha256=a.fingerprint(policy))
    attempts.update(input_inventory_sha256=document["input_inventory_sha256"],
                    input_manifest_sha256=document["input_manifest_sha256"],
                    mappings_sha256=a.fingerprint(mappings), policy_sha256=a.fingerprint(policy),
                    run_config_sha256=a.fingerprint(config))


def csv_for(case):
    _, _, policy, _, attempts = case
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(["method", "user_id", "rank", "ISIN"])
    for r in attempts["records"]:
        if r["final_asset_ids"] is not None:
            writer.writerows((policy["method_label"], r["user_id"], i, asset)
                             for i, asset in enumerate(r["final_asset_ids"], 1))
    return stream.getvalue()


def invented_case():
    users = [f"SYN_USER_{i:03d}" for i in range(500)]
    universe = [f"SYN_ASSET_{i:03d}" for i in range(735)] + [f"C{i:02d}" for i in range(1, 51)]
    contexts, entries = [], []
    for i, uid in enumerate(users):
        c = context(uid)
        c["eligible_asset_ids"] = universe
        # Namespace-collision route is invented: original assets look like aliases.
        ids = list(reversed(universe[-50:])) if i == 0 else universe[:50]
        template = dict(c["candidate_assets"][0])
        c["candidate_assets"] = [dict(template, id=asset) for asset in ids]
        c["history"] = [dict(template, id=ids[0], buy_count=1)]
        contexts.append(c)
        entries.append({"user_id": uid, "candidate_ids": ids,
                        "feature_rows": [{"candidate_id": asset, "prior_asset_buys": j % 4,
                                          "category_affinity": 0.5, "normalized_popularity": 0.25}
                                         for j, asset in enumerate(ids)]})
    protocol = a.inputs.input_protocol({"users_sha256": a.fingerprint(users), "source_sha256": {}}, users,
                                        {"eligible_assets": universe}, a.fingerprint("invented contexts"),
                                        a.fingerprint("invented baseline"))
    manifest = {"schema": "fkn-final-original-asset-features-v1", "cutoff_exclusive": a.inputs.CUTOFF,
                "input_protocol_sha256": a.fingerprint(protocol), "users": entries}
    control = a.inputs.controls_for(entries)
    document = a.pack_inputs(protocol, contexts, manifest, control, a.fingerprint("invented inventory"), synthetic_only=True)
    mapping_users = []
    for entry in entries:
        forward = [{"asset_id": asset, "alias": f"C{j:02d}"} for j, asset in enumerate(entry["candidate_ids"], 1)]
        mapping_users.append({"user_id": entry["user_id"], "forward": forward,
                              "inverse": {p["alias"]: p["asset_id"] for p in forward},
                              "mapping_sha256": a.fingerprint(forward)})
    mappings = {"schema": "fkn-final-model-mappings-v1", "input_inventory_sha256": document["input_inventory_sha256"],
                "input_manifest_sha256": document["input_manifest_sha256"], "policy": a.MAPPING_POLICY,
                "users": mapping_users, "ordered_mappings_sha256": ""}
    policy = {"schema": "fkn-final-acceptance-policy-v1", "status": "synthetic_test_only",
              "confirmation_reference": "invented-test-policy-not-Final-agreement", "method_label": "synthetic_acceptance_only",
              "require_eos": True, "invalid_returned": "control_top10", "incomplete_returned": "control_top10",
              "operational_failure": "unserved", "recovery": "single_attempt_no_retry"}
    config = {"schema": "fkn-final-saved-run-config-v1", "input_inventory_sha256": document["input_inventory_sha256"],
              "input_manifest_sha256": document["input_manifest_sha256"], "mappings_sha256": "", "policy_sha256": "",
              "model_runtime": {"backend": "fabricated-no-model", "model": "invented-only"},
              "source_sha256": {"invented-source": a.fingerprint("invented bytes")}}
    records = []
    for entry, mapping in zip(entries, mapping_users):
        records.append({"user_id": entry["user_id"], "attempt_id": "invented-attempt-" + entry["user_id"],
                        "mapping_sha256": mapping["mapping_sha256"], "status": "returned",
                        "raw_text": json.dumps([p["alias"] for p in mapping["forward"][:10]]),
                        "finish_reason": "stop", "eos_observed": True, "native_complete": True,
                        "strict_raw_valid": True, "method_accepted": True, "operational_failure": False,
                        "fallback_used": False, "termination_confirmed": True, "repaired": False,
                        "retry_count": 0, "error": None, "final_asset_ids": entry["candidate_ids"][:10]})
    attempts = {"schema": "fkn-final-saved-attempts-v1", "input_inventory_sha256": "", "input_manifest_sha256": "",
                "mappings_sha256": "", "policy_sha256": "", "run_config_sha256": "", "records": records}
    case = [document, mappings, policy, config, attempts]
    reseal(case)
    return case


class SavedAcceptanceTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case = invented_case()

    def fresh(self):
        return copy.deepcopy(self.case)

    def test_complete_500_user_alias_decode_and_5000_rows(self):
        result = a.validate_saved(*self.case, csv_for(self.case))
        self.assertEqual((result["users_accounted_for"], result["accepted_users"], result["prediction_rows"]), (500, 500, 5000))
        self.assertTrue(result["complete_submission"])
        self.assertFalse(result["recommendation_metrics_computed"])
        self.assertFalse(result["actual_model_execution_attested"])

    def test_partial_operational_failure_remains_counted_unserved(self):
        c = self.fresh()
        r = c[4]["records"][1]
        r.update(status="timeout", operational_failure=True, error="invented timeout", method_accepted=False,
                 termination_confirmed=False, final_asset_ids=None)
        result = a.validate_saved(*c, csv_for(c))
        self.assertEqual((result["unserved_users"], result["operational_failures"], result["prediction_rows"]), (1, 1, 4990))
        self.assertFalse(result["complete_submission"])
        self.assertEqual(result["users_accounted_for"], 500)

    def test_malformed_duplicate_and_out_of_pool_use_exact_control(self):
        for raw in ("[invalid-json", json.dumps(["C01"] * 10), json.dumps([f"C{i:02d}" for i in range(1, 10)] + ["C99"])):
            with self.subTest(raw=raw):
                c = self.fresh()
                r = c[4]["records"][0]
                r.update(raw_text=raw, strict_raw_valid=False, method_accepted=False,
                         fallback_used=True, final_asset_ids=c[0]["controls"][0]["control_top10"])
                result = a.validate_saved(*c, csv_for(c))
                self.assertEqual(result["fallback_users"], 1)
                self.assertTrue(result["complete_submission"])

    def test_control_namespace_collision_never_inverse_maps_fallback(self):
        c = self.fresh()
        u, mapping, control = c[0]["manifest"]["users"][0], c[1]["users"][0], c[0]["controls"][0]
        r = c[4]["records"][0]
        r.update(raw_text="bad", strict_raw_valid=False, method_accepted=False,
                 fallback_used=True, final_asset_ids=list(control["control_top10"]))
        with patch.object(a, "decode_once", side_effect=AssertionError("fallback must not decode")):
            outcome = a.check_record(r, u, mapping, control, c[2])
        self.assertEqual(outcome["expected"], control["control_top10"])
        self.assertNotEqual(outcome["expected"], [mapping["inverse"][x] for x in control["control_top10"]])

    def test_missing_duplicate_extra_user_and_attempt_rejected(self):
        for mutation in ("missing", "duplicate", "extra", "attempt"):
            c = self.fresh()
            records = c[4]["records"]
            if mutation == "missing":
                records.pop()
            elif mutation == "duplicate":
                records[1]["user_id"] = records[0]["user_id"]
            elif mutation == "extra":
                records[1]["user_id"] = "SYN_EXTRA_USER"
            else:
                records[1]["attempt_id"] = records[0]["attempt_id"]
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                a.validate_saved(*c, csv_for(c))

    def test_unknown_schemas_or_missing_mappings_rejected(self):
        for index in (0, 1, 2, 3, 4):
            c = self.fresh()
            c[index]["schema"] = "unknown-native-schema"
            with self.subTest(index=index), self.assertRaises(ValueError):
                a.validate_saved(*c, csv_for(c))
        c = self.fresh()
        c[1]["users"].pop()
        with self.assertRaises(ValueError):
            a.validate_saved(*c, csv_for(c))

    def test_mapping_position_inverse_and_seals_checked(self):
        for mutation in ("position", "inverse", "seal", "ordered_seal"):
            c = self.fresh()
            m = c[1]["users"][0]
            if mutation == "position":
                m["forward"].reverse()
                m["mapping_sha256"] = a.fingerprint(m["forward"])
            elif mutation == "inverse":
                m["inverse"]["C01"] = "SYN_WRONG_ASSET"
            elif mutation == "seal":
                m["mapping_sha256"] = "0" * 64
            else:
                c[1]["ordered_mappings_sha256"] = "0" * 64
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                a.validate_saved(*c, csv_for(c))

    def test_pending_policies_or_test_policy_on_real_inputs_rejected(self):
        for key in ("require_eos", "invalid_returned", "incomplete_returned", "operational_failure", "recovery"):
            c = self.fresh()
            c[2][key] = None
            reseal(c)
            with self.subTest(key=key), self.assertRaises(ValueError):
                a.validate_saved(*c, csv_for(c))
        c = self.fresh()
        c[0]["synthetic_only"] = False
        with self.assertRaisesRegex(ValueError, "Policy pending"):
            a.validate_saved(*c, csv_for(c))

    def test_syntax_eos_acceptance_kept_separate(self):
        c = self.fresh()
        r = c[4]["records"][0]
        r.update(finish_reason="length", eos_observed=False, native_complete=False, method_accepted=False,
                 fallback_used=True, final_asset_ids=c[0]["controls"][0]["control_top10"])
        result = a.validate_saved(*c, csv_for(c))
        self.assertEqual((result["independent_strict_valid_texts"], result["accepted_users"], result["fallback_users"]), (500, 499, 1))

    def test_status_contradictions_repair_retry_and_binding_rejected(self):
        for key, value in (("strict_raw_valid", False), ("method_accepted", False), ("fallback_used", True),
                           ("native_complete", False), ("operational_failure", True), ("termination_confirmed", False),
                           ("repaired", True), ("retry_count", 1), ("status", "native_unknown")):
            c = self.fresh()
            c[4]["records"][0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                a.validate_saved(*c, csv_for(c))
        c = self.fresh()
        c[4]["run_config_sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            a.validate_saved(*c, csv_for(c))

    def test_prediction_rank_asset_method_and_unserved_consistency(self):
        good = csv_for(self.case)
        rows = list(csv.reader(io.StringIO(good)))
        for mutation in ("rank", "asset", "method", "missing"):
            changed = copy.deepcopy(rows)
            if mutation == "rank":
                changed[2][2] = changed[1][2]
            elif mutation == "asset":
                changed[1][3] = "SYN_NOT_IN_POOL"
            elif mutation == "method":
                changed[1][0] = "another_method"
            else:
                changed.pop()
            output = io.StringIO(newline="")
            csv.writer(output).writerows(changed)
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                a.validate_saved(*self.case, output.getvalue())
        c = self.fresh()
        c[4]["records"][0].update(status="error", operational_failure=True, error="invented error",
                                    method_accepted=False, final_asset_ids=None)
        with self.assertRaisesRegex(ValueError, "Unserved user"):
            a.validate_saved(*c, good)


if __name__ == "__main__":
    main()
