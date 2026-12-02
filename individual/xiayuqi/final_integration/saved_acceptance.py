"""Independent saved-output acceptance proposal. No models, labels or metrics.

Consumes explicit pinned normalized schemas, never guesses native-field aliases.
Serving/EOS/recovery require an explicit confirmed policy (synthetic tests exempt
only for explicitly invented inputs). Missing/unknown policies fail closed.
"""
import argparse
import csv
import io
import json
from pathlib import Path
import sys

from hw2.inference.output_validation import parse_ranking
from individual.xiayuqi.final_integration import official_inputs as inputs
from individual.xiayuqi.final_integration.fixture import canonical, strict_load, require

MAPPING_POLICY = "candidate_position_C01_C50-v1"


def fields(value, expected):
    require(type(value) is dict and set(value) == set(expected), "Unknown schema or missing/extra fields")


def pin(value):
    require(type(value) is str and len(value) == 64 and all(c in "0123456789abcdef" for c in value),
            "Require explicit lowercase SHA-256 pin")
    return value


def fingerprint(value):
    return inputs.sha(canonical(value))


def pack_inputs(protocol, contexts, manifest, controls, inventory_pin, synthetic_only=False):
    """Normalize already verified input bytes; caller retains native file seals."""
    return {"schema": "fkn-final-acceptance-inputs-v1", "synthetic_only": synthetic_only,
            "input_inventory_sha256": pin(inventory_pin), "input_manifest_sha256": fingerprint(manifest),
            "protocol": protocol, "contexts": contexts, "manifest": manifest, "controls": controls}


def check_inputs(document):
    fields(document, ("schema", "synthetic_only", "input_inventory_sha256", "input_manifest_sha256",
                      "protocol", "contexts", "manifest", "controls"))
    require(document["schema"] == "fkn-final-acceptance-inputs-v1" and type(document["synthetic_only"]) is bool,
            "Unknown input envelope")
    pin(document["input_inventory_sha256"])
    pin(document["input_manifest_sha256"])
    manifest = document["manifest"]
    fields(manifest, ("schema", "input_protocol_sha256", "cutoff_exclusive", "users"))
    require(manifest["schema"] == "fkn-final-original-asset-features-v1"
            and manifest["cutoff_exclusive"] == inputs.CUTOFF
            and manifest["input_protocol_sha256"] == fingerprint(document["protocol"])
            and fingerprint(manifest) == document["input_manifest_sha256"], "Input feature/protocol binding differs")
    inputs.validate_content(document["protocol"], document["contexts"], manifest["users"],
                            document["controls"], document["protocol"]["users"])
    return {u["user_id"]: u for u in manifest["users"]}


def check_mappings(document, mappings):
    fields(mappings, ("schema", "input_inventory_sha256", "input_manifest_sha256", "policy", "users",
                      "ordered_mappings_sha256"))
    require(mappings["schema"] == "fkn-final-model-mappings-v1" and mappings["policy"] == MAPPING_POLICY,
            "Unknown mapping schema/policy; no implicit assignment")
    for key in ("input_inventory_sha256", "input_manifest_sha256"):
        require(mappings[key] == document[key], "Mapping input binding differs")
    users = document["protocol"]["users"]
    require([u["user_id"] for u in mappings["users"]] == users, "Missing/duplicate/reordered user mapping")
    index = {}
    for frozen, mapping in zip(document["manifest"]["users"], mappings["users"]):
        fields(mapping, ("user_id", "forward", "inverse", "mapping_sha256"))
        expected = [{"asset_id": asset, "alias": f"C{i:02d}"}
                    for i, asset in enumerate(frozen["candidate_ids"], 1)]
        require(mapping["forward"] == expected, "Mapping must preserve candidate positions C01..C50")
        require(mapping["inverse"] == {p["alias"]: p["asset_id"] for p in expected}, "Inverse/bijection differs")
        require(pin(mapping["mapping_sha256"]) == fingerprint(expected), "Per-user ordered mapping seal differs")
        require(all(mapping["inverse"][p["alias"]] == p["asset_id"] for p in expected), "Mapping round trip differs")
        index[mapping["user_id"]] = mapping
    expected_order_pin = fingerprint([{"user_id": u["user_id"], "mapping_sha256": u["mapping_sha256"]}
                                      for u in mappings["users"]])
    require(pin(mappings["ordered_mappings_sha256"]) == expected_order_pin, "Ordered mapping-set seal differs")
    return index


def check_policy(policy, synthetic_only):
    fields(policy, ("schema", "status", "confirmation_reference", "method_label", "require_eos",
                    "invalid_returned", "incomplete_returned", "operational_failure", "recovery"))
    require(policy["schema"] == "fkn-final-acceptance-policy-v1", "Unknown policy schema")
    require(policy["status"] == "jointly_confirmed" or
            (synthetic_only is True and policy["status"] == "synthetic_test_only"),
            "Policy pending: do not infer agreement")
    require(type(policy["confirmation_reference"]) is str and bool(policy["confirmation_reference"].strip()),
            "Explicit confirmation reference required")
    require(type(policy["method_label"]) is str and policy["method_label"] == policy["method_label"].strip()
            and bool(policy["method_label"]), "Method label is unconfirmed/missing")
    require(type(policy["require_eos"]) is bool, "EOS policy pending")
    for key in ("invalid_returned", "incomplete_returned", "operational_failure"):
        require(policy[key] in {"control_top10", "unserved"}, "Serving policy pending/unsupported")
    require(policy["recovery"] == "single_attempt_no_retry", "Recovery policy pending/unsupported")


def check_config(document, mappings, policy, config):
    fields(config, ("schema", "input_inventory_sha256", "input_manifest_sha256", "mappings_sha256",
                    "policy_sha256", "model_runtime", "source_sha256"))
    require(config["schema"] == "fkn-final-saved-run-config-v1", "Unknown run-config schema")
    for key in ("input_inventory_sha256", "input_manifest_sha256"):
        require(config[key] == document[key], "Run-config input binding differs")
    require(config["mappings_sha256"] == fingerprint(mappings) and config["policy_sha256"] == fingerprint(policy),
            "Run-config mapping/policy binding differs")
    require(type(config["model_runtime"]) is dict and bool(config["model_runtime"]), "Actual runtime evidence reference missing")
    require(type(config["source_sha256"]) is dict and bool(config["source_sha256"]), "Source evidence pins missing")
    for value in config["source_sha256"].values():
        pin(value)


def decode_once(aliases, inverse):
    return [inverse[a] for a in aliases]


def check_record(record, frozen, mapping, control, policy):
    fields(record, ("user_id", "attempt_id", "mapping_sha256", "status", "raw_text", "finish_reason",
                    "eos_observed", "native_complete", "strict_raw_valid", "method_accepted", "operational_failure",
                    "fallback_used", "termination_confirmed", "repaired", "retry_count", "error", "final_asset_ids"))
    require(record["user_id"] == frozen["user_id"] and record["mapping_sha256"] == mapping["mapping_sha256"],
            "Saved route/mapping binding differs")
    require(type(record["attempt_id"]) is str and bool(record["attempt_id"].strip()), "Attempt identity missing")
    require(record["status"] in {"returned", "error", "timeout", "interrupted"}, "Unknown native projection status")
    for key in ("method_accepted", "operational_failure", "fallback_used", "termination_confirmed", "repaired"):
        require(type(record[key]) is bool, "Explicit boolean status required")
    require(record["repaired"] is False and type(record["retry_count"]) is int and record["retry_count"] == 0,
            "This contract does not support repairs/retries")
    raw = record["raw_text"]
    require(raw is None or type(raw) is str, "Raw response must be text or explicit absence")
    aliases = None
    raw_valid = None if raw is None else False
    if raw is not None:
        try:
            aliases = parse_ranking(raw, [p["alias"] for p in mapping["forward"]])
            raw_valid = True
        except ValueError:
            pass
    require(record["finish_reason"] in {None, "stop", "length"}
            and (record["eos_observed"] is None or type(record["eos_observed"]) is bool),
            "Unknown/missing native completion projection")
    native = (record["finish_reason"] == "stop" and record["eos_observed"] is True) if (
        record["finish_reason"] is not None and record["eos_observed"] is not None) else None
    require(record["native_complete"] is native, "Native completion disagrees with finish/EOS evidence")
    operational = record["status"] != "returned"
    require(record["operational_failure"] is operational, "Operational status inconsistent")
    if operational:
        require(type(record["error"]) is str and bool(record["error"]), "Operational failure reason missing")
        require(record["strict_raw_valid"] is None or record["strict_raw_valid"] is raw_valid,
                "Operational partial-text validity claim differs")
        accepted = False
        serving = policy["operational_failure"]
    else:
        require(record["error"] is None and raw is not None and native is not None
                and record["termination_confirmed"] is True, "Returned result lacks completion/termination evidence")
        require(type(record["strict_raw_valid"]) is bool and record["strict_raw_valid"] is raw_valid,
                "Strict JSON validity differs from saved raw output")
        accepted = raw_valid is True and (policy["require_eos"] is False or native is True)
        serving = policy["invalid_returned"] if raw_valid is not True else policy["incomplete_returned"]
    require(record["method_accepted"] is accepted, "Claimed method acceptance contradicts explicit policy")
    fallback = not accepted and serving == "control_top10"
    require(not (fallback and record["termination_confirmed"] is False), "Cannot accept serving with unconfirmed termination")
    if accepted:
        expected = decode_once(aliases, mapping["inverse"])
    elif fallback:
        expected = list(control["control_top10"])  # Original-asset space: NEVER inverse-map Control.
    else:
        expected = None
    require(record["fallback_used"] is fallback and record["final_asset_ids"] == expected,
            "Saved final ranking/fallback contradicts raw result, mapping or Control")
    if expected is not None:
        parse_ranking(json.dumps(expected), frozen["candidate_ids"])
    return {"accepted": accepted, "fallback": fallback, "unserved": expected is None,
            "operational": operational, "raw_valid": raw_valid, "expected": expected}


def check_predictions(text, users, frozen_index, outcomes, method):
    reader = csv.DictReader(io.StringIO(text, newline=""))
    require(reader.fieldnames == ["method", "user_id", "rank", "ISIN"], "Prediction CSV header differs")
    by_user = {}
    count = 0
    for row in reader:
        require(None not in row and all(type(v) is str and v for v in row.values()), "Malformed prediction row")
        uid = row["user_id"]
        require(row["method"] == method and uid in frozen_index, "Unexpected method/user in predictions")
        require(row["rank"] in {str(i) for i in range(1, 11)}, "Invalid prediction rank")
        require(row["ISIN"] in frozen_index[uid]["candidate_ids"], "Prediction outside user's frozen pool")
        ranks = by_user.setdefault(uid, {})
        rank = int(row["rank"])
        require(rank not in ranks, "Duplicate prediction rank")
        ranks[rank] = row["ISIN"]
        count += 1
    for uid in users:
        expected = outcomes[uid]["expected"]
        ranks = by_user.get(uid, {})
        if expected is None:
            require(not ranks, "Unserved user has fabricated predictions")
        else:
            require(set(ranks) == set(range(1, 11)) and len(set(ranks.values())) == 10,
                    "Missing ranks or duplicate prediction assets")
            require([ranks[i] for i in range(1, 11)] == expected, "Predictions disagree with decoded output/Control")
    return count


def validate_saved(document, mappings, policy, config, attempts, csv_text):
    frozen_index = check_inputs(document)
    mapping_index = check_mappings(document, mappings)
    check_policy(policy, document["synthetic_only"])
    check_config(document, mappings, policy, config)
    fields(attempts, ("schema", "input_inventory_sha256", "input_manifest_sha256", "mappings_sha256",
                      "policy_sha256", "run_config_sha256", "records"))
    require(attempts["schema"] == "fkn-final-saved-attempts-v1", "Unknown attempts schema; native adapter required")
    expected_pins = {"input_inventory_sha256": document["input_inventory_sha256"],
                     "input_manifest_sha256": document["input_manifest_sha256"],
                     "mappings_sha256": fingerprint(mappings), "policy_sha256": fingerprint(policy),
                     "run_config_sha256": fingerprint(config)}
    require(all(attempts[k] == v for k, v in expected_pins.items()), "Saved run binding differs")
    users = document["protocol"]["users"]
    records = attempts["records"]
    require(type(records) is list and len(records) == 500, "Require terminal coverage of all 500 users")
    require(len({r["user_id"] for r in records}) == 500 and {r["user_id"] for r in records} == set(users),
            "Missing/duplicate/extra terminal route")
    require(len({r["attempt_id"] for r in records}) == 500, "Duplicate attempt identity")
    control_index = {c["user_id"]: c for c in document["controls"]}
    outcomes = {r["user_id"]: check_record(r, frozen_index[r["user_id"]], mapping_index[r["user_id"]],
                                            control_index[r["user_id"]], policy) for r in records}
    prediction_rows = check_predictions(csv_text, users, frozen_index, outcomes, policy["method_label"])
    unserved = sum(o["unserved"] for o in outcomes.values())
    return {"schema": "fkn-final-saved-acceptance-summary-v1", "synthetic_only": document["synthetic_only"],
            "users_accounted_for": 500, "prediction_rows": prediction_rows,
            "accepted_users": sum(o["accepted"] for o in outcomes.values()),
            "fallback_users": sum(o["fallback"] for o in outcomes.values()), "unserved_users": unserved,
            "operational_failures": sum(o["operational"] for o in outcomes.values()),
            "independent_strict_valid_texts": sum(o["raw_valid"] is True for o in outcomes.values()),
            "complete_submission": unserved == 0 and prediction_rows == 5000,
            "acceptance_scope": "saved structure, raw parsing, mappings, Control and declared policy consistency only",
            "policy_status": policy["status"], "method_label": policy["method_label"], **expected_pins,
            "recommendation_metrics_computed": False, "actual_model_execution_attested": False}


def pinned_json(path, expected):
    raw = path.read_bytes()
    require(inputs.sha(raw) == pin(expected), "Saved artifact file-byte pin differs")
    return strict_load(raw)


def guard(event, args):
    if event == "import" and args[0].split(".")[0] in {"mlx", "mlx_lm", "torch", "transformers", "huggingface_hub"}:
        raise PermissionError("Model imports prohibited")
    if event.startswith("socket."):
        raise PermissionError("Network prohibited")
    if event == "open" and isinstance(args[0], (str, bytes)):
        name = Path(args[0].decode() if isinstance(args[0], bytes) else args[0]).name.lower()
        if name in {"truth.json", "labels.json", "metrics.json", "per_user.csv", "per_user.json"}:
            raise PermissionError("Label/evaluation files prohibited")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-bundle", type=Path, required=True)
    parser.add_argument("--input-inventory-sha256", required=True)
    for artifact in ("mappings", "policy", "run-config", "attempts", "predictions"):
        parser.add_argument("--" + artifact, type=Path, required=True)
        parser.add_argument("--" + artifact + "-sha256", required=True)
    args = parser.parse_args()
    sys.addaudithook(guard)
    try:
        inputs.validate_bundle(args.input_bundle, args.input_inventory_sha256)
        p = args.input_bundle
        protocol = strict_load((p / "input-protocol.json").read_bytes())
        contexts = [strict_load(line) for line in (p / "contexts.jsonl").read_bytes().splitlines() if line.strip()]
        manifest = strict_load((p / "manifest.json").read_bytes())
        controls = [strict_load(line) for line in (p / "control.jsonl").read_bytes().splitlines() if line.strip()]
        document = pack_inputs(protocol, contexts, manifest, controls, args.input_inventory_sha256)
        mappings = pinned_json(args.mappings, args.mappings_sha256)
        policy = pinned_json(args.policy, args.policy_sha256)
        config = pinned_json(args.run_config, args.run_config_sha256)
        attempts = pinned_json(args.attempts, args.attempts_sha256)
        raw_csv = args.predictions.read_bytes()
        require(inputs.sha(raw_csv) == pin(args.predictions_sha256), "Prediction file pin differs")
        result = validate_saved(document, mappings, policy, config, attempts, raw_csv.decode("utf-8-sig"))
    except (OSError, ValueError, TypeError, KeyError, IndexError):
        parser.exit(2, "Saved-prediction acceptance refused; inspect pinned schemas/policies privately.\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
