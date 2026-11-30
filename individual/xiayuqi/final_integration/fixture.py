"""Invented Top50 interface fixture. No CSV readers, model calls or metrics.

Reuses reviewed feature arithmetic in memory, never its dataset-loading entrypoints.
Returned malformed outputs exercise an explicit fixture-only Control policy.
Operational failures remain unserved: EOS/recovery/Final policies are unresolved.
"""
import argparse
from collections import Counter, defaultdict
from datetime import date
import hashlib
import json
from pathlib import Path

from hw2._yuqi_interfaces import load_implementation
from hw2.inference.output_validation import parse_ranking
from hw2.ranking.scoring import rank_top10, score_candidate_rows

ROOT = Path(__file__).resolve().parents[3]
SCHEMA = "fkn-final-synthetic-three-feature-v1"
PINS = {
    "pr34_head": "159bffa8304ae572b915ee65bde44ba763a1d155",
    "pr35_head": "6806df6c58ed96130516f63bcc7cf7f5f28d9d37",
    "main_reviewed": "8658e30e887c25e2a33ad3a989cf468988de4f0b",
    "pr35_reply": "https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/35#issuecomment-7255221222",
    "reply_updated_utc": "2026-11-29T11:35:58Z",
}
CASES = ("valid", "malformed_json", "duplicate", "out_of_pool", "operational_failure")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def canonical(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False,
                       allow_nan=False, separators=(",", ":")) + "\n").encode("utf-8")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def strict_load(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, "Duplicate JSON key")
            result[key] = value
        return result
    def nonfinite(value):
        raise ValueError("Nonfinite JSON constant: " + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=nonfinite)


def before(timestamp, cutoff):
    require(type(timestamp) is str and str(date.fromisoformat(timestamp)) == timestamp,
            "Require exact ISO day")
    require(timestamp < cutoff, "Strict pre-cutoff input required")


def build_features(history_source, users, cutoff):
    """Reconstruct reviewed three-feature rows from invented in-memory history."""
    f = load_implementation("feature_interface_v2")
    require(set(history_source) == {"assets", "retained_buys"}, "Unexpected historical source fields")
    assets = history_source["assets"]
    ids = [a["asset_id"] for a in assets]
    require(len(ids) == len(set(ids)) == 50, "Require 50 unique synthetic eligible assets")
    categories = {}
    for asset in assets:
        require(set(asset) == {"asset_id", "as_of", "category"}, "Unexpected asset fields")
        require(type(asset["asset_id"]) is str and asset["asset_id"].startswith("SYN_ASSET_"), "Invented assets only")
        before(asset["as_of"], cutoff)
        category = asset["category"]
        require(category is None or type(category) is str, "Category must be synthetic text or null")
        categories[asset["asset_id"]] = f.legacy.normalize_category(category)
    history = defaultdict(Counter)
    seen_events = set()
    for event in history_source["retained_buys"]:
        require(set(event) == {"event_id", "user_id", "asset_id", "as_of"}, "Unexpected retained Buy fields")
        require(type(event["event_id"]) is str and event["event_id"].startswith("SYN_EVENT_")
                and event["event_id"] not in seen_events, "Distinct invented retained-event identities required")
        seen_events.add(event["event_id"])
        require(type(event["user_id"]) is str and event["user_id"].startswith("SYN_USER_"), "Invented history users only")
        require(event["asset_id"] in categories, "History asset outside synthetic universe")
        before(event["as_of"], cutoff)
        history[event["user_id"]][event["asset_id"]] += 1
    protocol = {"users": [u["user_id"] for u in users], "cutoff": cutoff,
                "eligible_assets": sorted(ids)}
    protocol["protocol_hash"] = digest(protocol)  # fixture semantic pin, never official
    pools = {u["user_id"]: u["candidate_ids"] for u in users}
    document, _, _ = f.legacy.construct_document(
        protocol, pools, set(ids), history, categories,
        {asset: "known" if category else "missing" for asset, category in categories.items()})
    return document["users"]


def control_order(ids, rows):
    scores = score_candidate_rows(ids, rows)
    ordered = [scores[i][0] for i in sorted(range(50), key=lambda i: (-scores[i][1], i))]
    require(ordered[:10] == rank_top10(ids, rows), "Control prefix disagrees with reviewed scorer")
    return ordered


def mapping_for(user):
    pairs = user["id_mapping"]
    require(len(pairs) == 50, "Mapping must have 50 rows")
    require(all(set(p) == {"asset_id", "alias"} for p in pairs), "Mapping fields differ")
    require([p["asset_id"] for p in pairs] == user["candidate_ids"], "Mapping order differs")
    aliases = [p["alias"] for p in pairs]
    require(len(set(aliases)) == 50 and set(aliases) == {f"C{i:02d}" for i in range(1, 51)},
            "Mapping aliases must biject C01..C50")
    require(user["mapping_sha256"] == digest(pairs), "Mapping hash differs")
    forward = dict((p["asset_id"], p["alias"]) for p in pairs)
    inverse = dict((p["alias"], p["asset_id"]) for p in pairs)
    require(all(inverse[forward[a]] == a for a in user["candidate_ids"]), "Mapping round-trip failed")
    return aliases, forward, inverse


def validate_fixture(fixture):
    require(set(fixture) == {"schema", "synthetic_only", "source_review", "protocol", "history_source", "users"},
            "Unexpected fixture fields")
    require(fixture["schema"] == SCHEMA and fixture["synthetic_only"] is True, "Synthetic schema required")
    require(fixture["source_review"] == PINS, "Reviewed source pins differ")
    protocol = fixture["protocol"]
    require(protocol == {"cutoff_exclusive": "2021-09-01", "candidate_count": 50, "k": 10,
                         "candidate_policy": "invented_rotations_only_not_final_retrieval",
                         "alias_policy": "invented_cyclic_bijection_only_not_final_alias_policy",
                         "invalid_returned_policy": "fixture_only_control_top10",
                         "operational_policy": "unserved_pending_joint_decision"}, "Fixture policy differs")
    users = fixture["users"]
    require(len(users) == 5 and len({u["user_id"] for u in users}) == 5, "Require five unique synthetic routes")
    for item in fixture["history_source"]["assets"] + fixture["history_source"]["retained_buys"]:
        before(item["as_of"], protocol["cutoff_exclusive"])
    for user in users:
        require(type(user["user_id"]) is str and user["user_id"].startswith("SYN_USER_"), "Invented users only")
        require(set(user) == {"user_id", "candidate_ids", "feature_rows", "feature_as_of", "id_mapping",
                              "mapping_sha256", "presented_feature_rows", "control_order", "control_top10"},
                "Unexpected user fields")
        before(user["feature_as_of"], protocol["cutoff_exclusive"])
        require(all(item["as_of"] <= user["feature_as_of"] for item in
                    fixture["history_source"]["assets"] + fixture["history_source"]["retained_buys"]),
                "Feature availability predates its historical evidence")
        require(len(user["candidate_ids"]) == len(set(user["candidate_ids"])) == 50,
                "Require 50 unique ordered candidates")
        require(all(a.startswith("SYN_ASSET_") for a in user["candidate_ids"]), "Invented candidates only")
        score_candidate_rows(user["candidate_ids"], user["feature_rows"])
    recomputed = build_features(fixture["history_source"], users, protocol["cutoff_exclusive"])
    for user, expected in zip(users, recomputed):
        require(canonical(user["feature_rows"]) == canonical(expected["feature_rows"]),
                "Features differ from reviewed arithmetic or aligned historical evidence")
        aliases, forward, inverse = mapping_for(user)
        expected_rows = [dict(row, candidate_id=forward[row["candidate_id"]]) for row in user["feature_rows"]]
        require(canonical(user["presented_feature_rows"]) == canonical(expected_rows), "Aliased feature parity differs")
        require(user["control_order"] == control_order(user["candidate_ids"], user["feature_rows"]),
                "Full deterministic Control order differs")
        require(user["control_top10"] == user["control_order"][:10], "Control Top10 differs")
        parse_ranking(json.dumps(user["control_top10"]), user["candidate_ids"])
    return fixture


def decode(user, raw):
    aliases, _, inverse = mapping_for(user)
    return [inverse[a] for a in parse_ranking(raw, aliases)]


def validate_attempt(user, attempt):
    require(set(attempt) == {"case_id", "user_id", "input_sha256", "mapping_sha256", "status", "raw_text", "error"},
            "Attempt fields differ")
    require(attempt["user_id"] == user["user_id"] and attempt["mapping_sha256"] == user["mapping_sha256"],
            "Attempt route/mapping binding differs")
    require(attempt["status"] in {"returned", "operational_failure"}, "Unagreed native status needs an adapter")
    require(attempt["raw_text"] is None or type(attempt["raw_text"]) is str, "Raw text must be text or null")
    if attempt["status"] == "operational_failure":
        require(type(attempt["error"]) is str and bool(attempt["error"]), "Explicit operational error required")
        return {"case_id": attempt["case_id"], "status": "operational_failure", "strict_raw_valid": None,
                "fallback_used": False, "final_asset_ids": None, "policy_pending": True,
                "control_available": user["control_top10"], "reason": attempt["error"]}
    require(attempt["error"] is None, "Returned result cannot conceal operational error")
    try:
        result = decode(user, attempt["raw_text"])
        valid, reason = True, None
    except ValueError as error:
        result, valid, reason = list(user["control_top10"]), False, str(error)
    return {"case_id": attempt["case_id"], "status": "returned", "strict_raw_valid": valid,
            "fallback_used": not valid, "final_asset_ids": result, "policy_pending": False, "reason": reason}


def validate(fixture, attempts):
    validate_fixture(fixture)
    require(set(attempts) == {"schema", "input_sha256", "records"}, "Attempts envelope differs")
    require(attempts["schema"] == "fkn-final-synthetic-attempts-v1", "Attempts schema differs")
    pin = digest(fixture)
    require(attempts["input_sha256"] == pin, "Input seal differs")
    records = attempts["records"]
    require(len(records) == 5 and tuple(a["case_id"] for a in records) == CASES, "Require five fixed test cases")
    results = []
    for user, record in zip(fixture["users"], records):
        require(record["input_sha256"] == pin, "Attempt input binding differs")
        results.append(validate_attempt(user, record))
    return {"schema": "fkn-final-synthetic-validation-v1", "synthetic_only": True,
            "input_sha256": pin, "users": 5, "candidate_rows": 250, "mapping_round_trips": 250,
            "cases": results, "models_or_metrics_executed": False,
            "eos_recovery_final_model_policies": "pending_not_inferred"}


def make_fixture():
    assets = [{"asset_id": f"SYN_ASSET_{i:03d}", "as_of": "2021-08-01",
               "category": None if i % 11 == 0 else f"category-{i % 3}"} for i in range(1, 51)]
    ids = [a["asset_id"] for a in assets]
    events = []
    for n in range(1, 8):  # includes two nonselected buyers, as in reviewed popularity definition
        for position in range(1, 6 + n):
            asset = ids[(position * n + n) % 50]
            for repeat in range(1 + (position % 4)):
                events.append({"event_id": f"SYN_EVENT_{len(events):04d}", "user_id": f"SYN_USER_{n:03d}", "asset_id": asset,
                               "as_of": f"2021-08-{position:02d}"})
    users = []
    for n in range(5):
        rotated = ids[n * 7:] + ids[:n * 7]
        users.append({"user_id": f"SYN_USER_{n+1:03d}", "candidate_ids": rotated})
    source = {"assets": assets, "retained_buys": events}
    features = build_features(source, users, "2021-09-01")
    for n, (user, entry) in enumerate(zip(users, features)):
        user.update(feature_rows=entry["feature_rows"], feature_as_of="2021-08-31")
        user["id_mapping"] = [{"asset_id": a, "alias": f"C{(i+n*3) % 50 + 1:02d}"}
                              for i, a in enumerate(user["candidate_ids"])]
        user["mapping_sha256"] = digest(user["id_mapping"])
        _, forward, _ = mapping_for(user)
        user["presented_feature_rows"] = [dict(row, candidate_id=forward[row["candidate_id"]])
                                           for row in user["feature_rows"]]
        user["control_order"] = control_order(user["candidate_ids"], user["feature_rows"])
        user["control_top10"] = user["control_order"][:10]
    fixture = {"schema": SCHEMA, "synthetic_only": True, "source_review": PINS,
               "protocol": {"cutoff_exclusive": "2021-09-01", "candidate_count": 50, "k": 10,
                            "candidate_policy": "invented_rotations_only_not_final_retrieval",
                            "alias_policy": "invented_cyclic_bijection_only_not_final_alias_policy",
                            "invalid_returned_policy": "fixture_only_control_top10",
                            "operational_policy": "unserved_pending_joint_decision"},
               "history_source": source, "users": users}
    pin = digest(fixture)
    records = []
    for case, user in zip(CASES, users):
        aliases, _, _ = mapping_for(user)
        raw = {"valid": json.dumps(aliases[:10]), "malformed_json": "[not-json",
               "duplicate": json.dumps([aliases[0]] * 10),
               "out_of_pool": json.dumps(aliases[:9] + ["C99"]),
               "operational_failure": json.dumps(aliases[:10])}[case]
        records.append({"case_id": case, "user_id": user["user_id"], "input_sha256": pin,
                        "mapping_sha256": user["mapping_sha256"],
                        "status": "operational_failure" if case == "operational_failure" else "returned",
                        "raw_text": raw, "error": "invented_worker_failure" if case == "operational_failure" else None})
    attempts = {"schema": "fkn-final-synthetic-attempts-v1", "input_sha256": pin, "records": records}
    validate(fixture, attempts)
    return fixture, attempts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    make = commands.add_parser("make")
    make.add_argument("--output-dir", type=Path, required=True)
    check = commands.add_parser("validate")
    check.add_argument("--bundle-dir", type=Path, required=True)
    check.add_argument("--inventory-sha256", required=True)
    args = parser.parse_args()
    if args.command == "make":
        fixture, attempts = make_fixture()
        out = args.output_dir.resolve()
        require(out.is_relative_to(ROOT / "outputs") and out != ROOT / "outputs", "Use fresh ignored outputs child")
        require(not out.exists(), "Refuse overwrite of existing synthetic bundle")
        f = load_implementation("feature_interface_v2")
        paths = [out / n for n in ("fixture.json", "attempts.json", "source-pins.json", "SHA256SUMS")]
        f.preflight_private_paths(paths)
        sources = ("individual/xiayuqi/final_integration/fixture.py", "hw2/ranking/scoring.py",
                   "hw2/inference/output_validation.py", "individual/xiayuqi/hw2/feature_manifest.py",
                   "individual/xiayuqi/hw2/feature_interface_v2.py", "hw2/_yuqi_interfaces.py",
                   "individual/xiayuqi/hw2/feature_prompt.py", "individual/xiayuqi/hw2/audit_coverage.py",
                   "third_party/teacher_far_trans/starter.py", "individual/xiayuqi/final_integration/test_fixture.py")
        payloads = {"fixture.json": canonical(fixture), "attempts.json": canonical(attempts),
                    "source-pins.json": canonical({"reviewed": PINS, "feature_policy": f.policy_metadata(),
                         "source_sha256": {n: hashlib.sha256((ROOT / n).read_bytes()).hexdigest() for n in sources}})}
        out.mkdir(parents=True, exist_ok=False)
        for name, raw in payloads.items():
            with (out / name).open("xb") as stream:
                stream.write(raw)
        inventory = "".join(f"{hashlib.sha256(raw).hexdigest()}  {name}\n" for name, raw in sorted(payloads.items())).encode()
        with (out / "SHA256SUMS").open("xb") as stream:
            stream.write(inventory)
        print(json.dumps({"bundle_dir": str(out), "inventory_sha256": hashlib.sha256(inventory).hexdigest(),
                          "input_sha256": digest(fixture), "synthetic_only": True}, indent=2))
    else:
        out = args.bundle_dir.resolve()
        raw = (out / "SHA256SUMS").read_bytes()
        require(hashlib.sha256(raw).hexdigest() == args.inventory_sha256, "Inventory pin differs")
        expected_names = {"fixture.json", "attempts.json", "source-pins.json"}
        seen = set()
        for line in raw.decode("ascii").splitlines():
            pin, name = line.split("  ")
            require(name in expected_names and name not in seen, "Unexpected/duplicate inventory entry")
            seen.add(name)
            require(hashlib.sha256((out / name).read_bytes()).hexdigest() == pin, "Payload bytes differ")
        require(seen == expected_names, "Inventory coverage differs")
        print(json.dumps(validate(strict_load((out / "fixture.json").read_bytes()),
                                  strict_load((out / "attempts.json").read_bytes())), indent=2))


if __name__ == "__main__":
    main()
