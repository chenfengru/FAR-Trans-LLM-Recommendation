"""Outcome-free Final input preparation; never generate candidates or evaluate.

Only sealed baseline protocol/contexts are consumed. Dataset CSV records are
timestamp-gated before any caller sees them. No aliases are assigned here.
"""
import argparse
from contextlib import contextmanager
import csv
from datetime import date, datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
import time
from unittest.mock import patch

from hw2._yuqi_interfaces import load_implementation
from hw2.ranking.scoring import rank_top10, score_candidate_rows
from individual.xiayuqi.final_integration.fixture import canonical, strict_load, require

ROOT = Path(__file__).resolve().parents[3]
CUTOFF = "2021-09-01"
OFFICIAL_PROTOCOL_SHA256 = "350165674ae34fbc8cad25051ee86eeae5930690bd96b4f6c65b6ef0af8e629d"
BASELINE_INVENTORY_SHA256 = "34c2c6ba5593344f93c168630a5c2b0c9b770a93f7b0a5e4251700bd4933adf6"
DATA_NAMES = ("transactions.csv", "asset_information.csv", "customer_information.csv", "close_prices.csv")
PAYLOAD_NAMES = {"input-protocol.json", "users.txt", "contexts.jsonl", "manifest.json", "control.jsonl",
                 "provenance.json", "verification.json"}
SOURCE_NAMES = (
    "individual/xiayuqi/final_integration/official_inputs.py",
    "individual/xiayuqi/final_integration/test_official_inputs.py",
    "individual/xiayuqi/final_integration/fixture.py",
    "hw2/_yuqi_interfaces.py", "hw2/ranking/scoring.py", "hw2/inference/output_validation.py",
    "individual/xiayuqi/hw2/feature_interface_v2.py", "individual/xiayuqi/hw2/feature_manifest.py",
    "individual/xiayuqi/hw2/feature_prompt.py", "individual/xiayuqi/hw2/audit_coverage.py",
    "third_party/teacher_far_trans/starter.py",
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def file_sha(path):
    return sha(Path(path).read_bytes())


def starter_equivalence(local, official):
    require(local.replace(b"\r\n", b"\n") == official.replace(b"\r\n", b"\n"),
            "Historical helper starter content differs from official package beyond line endings")
    return {"helper_raw_sha256": sha(local), "official_raw_sha256": sha(official),
            "raw_equal": local == official, "crlf_to_lf_view_equal": True,
            "source_files_modified": False}


def git(*args):
    return subprocess.check_output(["git", "-c", f"safe.directory={ROOT.as_posix()}", *args], cwd=ROOT)


def exact_day(value):
    require(type(value) is str and str(date.fromisoformat(value)) == value, "Require canonical ISO day")
    return value


def assert_past(timestamp, cutoff=CUTOFF):
    require(type(timestamp) is str and len(timestamp) >= 10, "Historical timestamp missing")
    require(exact_day(timestamp[:10]) < cutoff, "Input timestamp violates exclusive cutoff")


def historical_csv_rows(path, cutoff, evidence):
    """Decode CSV fields, inspect date first, and yield ONLY strict historical rows.

    No retained future event/type/user/asset/amount is examined or exported.
    Future bytes still contribute to raw source SHA-256 provenance, never features.
    """
    path = Path(path)
    require(path.name in DATA_NAMES, "Dataset source is not allowlisted")
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            timestamp = row["timestamp"]
            day = exact_day(timestamp[:10])
            if day >= cutoff:
                continue
            record = evidence.setdefault(path.name, {"max_retained_day": None, "date_gate": "timestamp[:10] < cutoff"})
            record["max_retained_day"] = max(record["max_retained_day"] or day, day)
            yield row


@contextmanager
def historical_gateway(teacher, cutoff):
    evidence = {}
    def rows(path):
        return historical_csv_rows(path, cutoff, evidence)
    with patch.object(teacher, "rows", rows), patch.object(
            teacher, "load_data", side_effect=PermissionError("Outcome-building loader prohibited")):
        yield evidence


def load_official(package):
    raw = (package / "protocol.json").read_bytes()
    require(sha(raw) == OFFICIAL_PROTOCOL_SHA256, "Official protocol file seal differs")
    # Read only fixed input specification, never query/propagate aggregate truth fields.
    protocol = strict_load(raw)
    require((protocol["cutoff"], protocol["end_exclusive"], protocol["horizon_days"], protocol["cohort"],
             protocol["users"], protocol["eligible_assets"], protocol["k"], protocol["repeat_allowed"])
            == (CUTOFF, "2021-10-31", 60, "warm", 500, 785, 10, True), "Fixed official input specification differs")
    user_bytes = (package / "users.txt").read_bytes()
    require(sha(user_bytes) == protocol["users_sha256"], "Official user file seal differs")
    users = [line.strip() for line in user_bytes.decode().splitlines() if line.strip()]
    require(len(users) == len(set(users)) == 500, "Require 500 distinct official users")
    return protocol, user_bytes, users


def inventory_entries(raw, expected_hash, allowed=None):
    require(sha(raw) == expected_hash, "Inventory seal differs")
    entries = {}
    for line in raw.decode("ascii").splitlines():
        pin, name = line.split("  ", 1)
        require(len(pin) == 64 and all(c in "0123456789abcdef" for c in pin), "Invalid SHA-256 entry")
        require(name not in entries and not Path(name).is_absolute()
                and all(p not in ("", ".", "..") for p in name.split("/")), "Unsafe/duplicate inventory name")
        if allowed is not None:
            require(name in allowed, "Unexpected inference payload")
        entries[name] = pin
    if allowed is not None:
        require(set(entries) == allowed, "Inference inventory coverage differs")
    return entries


def validate_baseline_protocol(protocol, users, official):
    body = {k: v for k, v in protocol.items() if k != "protocol_hash"}
    require(sha(json.dumps(body, sort_keys=True).encode()) == protocol["protocol_hash"], "Baseline semantic seal differs")
    require(protocol["users"] == users, "Baseline official user membership/order differs")
    require((protocol["cutoff"], protocol["end_exclusive"], protocol["candidate_count"], protocol["k"],
             protocol["exclude_seen"], protocol["cohort_selection"])
            == (CUTOFF, "2021-10-31", 50, 10, False, "warm"), "Baseline input settings differ")
    require(protocol["source_sha256"] == official["source_sha256"], "Baseline data pins differ")
    ids = protocol["eligible_assets"]
    require(len(ids) == len(set(ids)) == 785 and ids == sorted(ids)
            and all(type(i) is str and i for i in ids), "Baseline eligible universe differs")


def validate_contexts(contexts, users, universe):
    require([c["user_id"] for c in contexts] == users, "Context membership/order differs")
    top_fields = {"user_id", "cutoff", "profile", "history", "candidate_assets", "eligible_asset_ids", "cold_start"}
    asset_fields = {"id", "name", "attributes", "metadata_timestamp"}
    profile_fields = {"timestamp", "timestamp_is_placeholder", "note", "customerType", "riskLevel", "investmentCapacity"}
    for ctx in contexts:
        require(set(ctx) == top_fields, "Unexpected context fields, possible outcome-bearing payload")
        require(ctx["cutoff"] == CUTOFF and ctx["eligible_asset_ids"] == universe, "Context cutoff/universe differs")
        require(type(ctx["cold_start"]) is bool, "Invalid context state")
        profile = ctx["profile"]
        require(set(profile) == profile_fields, "Unexpected profile fields")
        assert_past(profile["timestamp"])
        for key in ("customerType", "riskLevel", "investmentCapacity"):
            require(set(profile[key]) == {"value", "status"}, "Unexpected profile value fields")
        require(ctx["history"], "Warm user has empty historical context")
        for group, expected in ((ctx["candidate_assets"], asset_fields), (ctx["history"], asset_fields | {"buy_count"})):
            for row in group:
                require(set(row) == expected, "Unexpected asset/history fields")
                require(row["id"] in universe, "Context asset outside eligible universe")
                assert_past(row["metadata_timestamp"])
                require(type(row["attributes"]) is list and all(type(v) is str for v in row["attributes"]),
                        "Invalid historical attribute encoding")
                if "buy_count" in row:
                    require(type(row["buy_count"]) is int and row["buy_count"] > 0, "Invalid historical Buy count")
        candidates = [a["id"] for a in ctx["candidate_assets"]]
        require(len(candidates) == len(set(candidates)) == 50, "Require ordered Top50 distinct candidates")


def historical_features(data, baseline_protocol, contexts):
    f = load_implementation("feature_interface_v2")
    teacher = f.legacy.teacher
    with historical_gateway(teacher, CUTOFF) as dates:
        assets, profiles, history = f.legacy.historical_inputs(data, CUTOFF)
        require(sorted(assets) == baseline_protocol["eligible_assets"], "Pre-cutoff metadata/price universe differs")
        for ctx in contexts:
            uid = ctx["user_id"]
            require(uid in profiles and history.get(uid), "Official user lacks pre-cutoff profile/history")
            require(ctx["profile"] == teacher.profile_context(profiles[uid]), "Saved as-of profile differs")
            require(len({a["id"] for a in ctx["history"]}) == len(ctx["history"]), "Duplicate history assets")
            require({a["id"]: a["buy_count"] for a in ctx["history"]} == dict(history[uid]), "Saved historical Buy counts differ")
            for row in ctx["history"] + ctx["candidate_assets"]:
                asset = assets[row["id"]]
                require(row["metadata_timestamp"] == asset["timestamp"] and row["name"] == asset["assetName"]
                        and row["attributes"] == teacher.tokens(asset), "Saved metadata/source lineage differs")
        categories, states = f.legacy.category_lookup(data / "asset_information.csv", CUTOFF)
        pools = {c["user_id"]: [a["id"] for a in c["candidate_assets"]] for c in contexts}
        document, _, _ = f.legacy.construct_document(
            baseline_protocol, pools, set(assets), history, categories, states)
    require(set(dates) == set(DATA_NAMES), "Historical source date checks incomplete")
    require(all(r["max_retained_day"] is None or r["max_retained_day"] < CUTOFF for r in dates.values()),
            "Historical cutoff attestation failed")
    return document["users"], dates


def controls_for(entries):
    controls = []
    for entry in entries:
        scored = score_candidate_rows(entry["candidate_ids"], entry["feature_rows"])
        order = [scored[i][0] for i in sorted(range(50), key=lambda i: (-scored[i][1], i))]
        require(order[:10] == rank_top10(entry["candidate_ids"], entry["feature_rows"]), "Control prefix mismatch")
        controls.append({"user_id": entry["user_id"], "control_order": order, "control_top10": order[:10]})
    return controls


def validate_content(protocol, contexts, entries, controls, users):
    require(set(protocol) == {"schema", "cutoff_exclusive", "users", "eligible_assets", "candidate_count", "k",
                              "repeat_allowed", "candidate_source", "alias_status", "feature_policy",
                              "official_protocol_file_sha256", "users_file_sha256", "source_data_sha256",
                              "source_contexts_sha256", "source_baseline_protocol_sha256"}, "Input protocol schema differs")
    require(protocol["schema"] == "fkn-final-original-asset-inputs-v1" and protocol["alias_status"] == "pending_not_assigned",
            "Do not silently invent aliases/synthetic identity")
    require(protocol["cutoff_exclusive"] == CUTOFF and protocol["users"] == users
            and protocol["candidate_count"] == 50 and protocol["k"] == 10 and protocol["repeat_allowed"] is True,
            "Frozen input parameters differ")
    universe = protocol["eligible_assets"]
    require(len(users) == len(set(users)) == 500 and len(universe) == len(set(universe)) == 785, "Cohort/universe counts differ")
    validate_contexts(contexts, users, universe)
    require([e["user_id"] for e in entries] == users and [c["user_id"] for c in controls] == users,
            "Feature/Control route order differs")
    for ctx, entry in zip(contexts, entries):
        require(set(entry) == {"user_id", "candidate_ids", "feature_rows"}, "Unexpected feature entry fields")
        require(entry["candidate_ids"] == [a["id"] for a in ctx["candidate_assets"]], "Candidate membership/order drift")
        require(set(entry["candidate_ids"]) <= set(universe), "Ineligible feature candidate")
        score_candidate_rows(entry["candidate_ids"], entry["feature_rows"])
    require(canonical(controls) == canonical(controls_for(entries)), "Control order/Top10 differs")
    return {"schema": "fkn-final-input-verification-v1", "users": 500, "eligible_assets": 785,
            "candidate_rows": 25000, "feature_rows": 25000, "control_orders": 500, "control_top10_entries": 5000,
            "source_candidate_order_preserved": True, "aliases_generated": 0, "alias_status": "pending_not_assigned",
            "cutoff_exclusive": CUTOFF, "evaluation_or_model_calls": 0,
            "ordered_users_sha256": sha(canonical(users)),
            "ordered_candidates_sha256": sha(canonical([{"user_id": e["user_id"], "candidate_ids": e["candidate_ids"]} for e in entries])),
            "canonical_features_sha256": sha(canonical(entries)), "canonical_control_sha256": sha(canonical(controls))}


def input_protocol(official, users, baseline, context_pin, baseline_pin):
    return {"schema": "fkn-final-original-asset-inputs-v1", "cutoff_exclusive": CUTOFF,
            "users": users, "eligible_assets": baseline["eligible_assets"], "candidate_count": 50, "k": 10,
            "repeat_allowed": True, "candidate_source": "preserved_verified_official_baseline_ordered_cbf_top50",
            "alias_status": "pending_not_assigned", "feature_policy": load_implementation("feature_interface_v2").policy_metadata(),
            "official_protocol_file_sha256": OFFICIAL_PROTOCOL_SHA256, "users_file_sha256": official["users_sha256"],
            "source_data_sha256": official["source_sha256"], "source_contexts_sha256": context_pin,
            "source_baseline_protocol_sha256": baseline_pin}


def sources():
    return {name: file_sha(ROOT / name) for name in SOURCE_NAMES}


def build(data, package, baseline, output):
    started = time.perf_counter()
    f = load_implementation("feature_interface_v2")
    official, user_bytes, users = load_official(package)
    data_pins = {name: file_sha(data / name) for name in DATA_NAMES}
    require(data_pins == official["source_sha256"], "Verified raw dataset hashes differ")
    source_before = sources()
    package_before = {p.relative_to(package).as_posix(): file_sha(p) for p in package.rglob("*") if p.is_file()}
    seal = inventory_entries((baseline.parent / "SHA256SUMS").read_bytes(), BASELINE_INVENTORY_SHA256)
    # No metrics, per_user, saved prediction or receipt object is opened/parsed.
    raw_protocol = (baseline / "protocol.json").read_bytes()
    raw_contexts = (baseline / "contexts.jsonl").read_bytes()
    require(sha(raw_protocol) == seal["classical/protocol.json"] and sha(raw_contexts) == seal["classical/contexts.jsonl"],
            "Verified baseline historical inputs differ from saved inventory")
    baseline_protocol = strict_load(raw_protocol)
    validate_baseline_protocol(baseline_protocol, users, official)
    contexts = [strict_load(line) for line in raw_contexts.splitlines() if line.strip()]
    validate_contexts(contexts, users, baseline_protocol["eligible_assets"])
    # Shared source arithmetic must match the official starter; no CBF reranking invoked.
    starter_parity = starter_equivalence(Path(f.legacy.teacher.__file__).read_bytes(),
                                         (package / "far_trans_starter/starter.py").read_bytes())
    entries, dates = historical_features(data, baseline_protocol, contexts)
    control = controls_for(entries)
    protocol = input_protocol(official, users, baseline_protocol, sha(raw_contexts), sha(raw_protocol))
    manifest = {"schema": "fkn-final-original-asset-features-v1", "input_protocol_sha256": sha(canonical(protocol)),
                "cutoff_exclusive": CUTOFF, "users": entries}
    summary = validate_content(protocol, contexts, entries, control, users)
    provenance = {"schema": "fkn-final-input-provenance-v1", "prepared_at_utc": datetime.now(timezone.utc).isoformat(),
                  "preparer": "Xia Yuqi", "preparation_only": True, "outcome_free": True,
                  "working_head": git("rev-parse", "HEAD").decode().strip(), "source_sha256": source_before,
                  "source_revision_note": "Adapter is local uncommitted source; actual bytes pinned, no synthetic guard bypass",
                  "argv": sys.argv, "python": sys.version, "platform": platform.platform(),
                  "official_protocol_file_sha256": OFFICIAL_PROTOCOL_SHA256, "users_file_sha256": sha(user_bytes),
                  "source_data_sha256": data_pins, "baseline_inventory_sha256": BASELINE_INVENTORY_SHA256,
                  "source_baseline_protocol_sha256": sha(raw_protocol), "source_contexts_sha256": sha(raw_contexts),
                  "historical_helper_starter_comparison": starter_parity,
                  "historical_source_date_evidence": dates, "cutoff_read_rule": "timestamp inspected first; >= cutoff rows discarded before feature/history consumers",
                  "alias_policy": None, "alias_status": "pending_not_assigned", "delivery_channel": "not_agreed_no_upload",
                  "excluded": ["truth", "future_transactions", "relevance_counts", "per_user_scores", "evaluation_outputs"],
                  "reader_scope": "only baseline protocol/contexts and raw-source byte hashes/historical timestamp-gated rows",
                  "reviewed_inference_head": "065b7eb3d8e5d13480b2db5d7d14588142bfdc38",
                  "latest_reply": "https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/35#issuecomment-7280024176",
                  "elapsed_preparation_seconds": time.perf_counter() - started}
    payloads = {"input-protocol.json": canonical(protocol), "users.txt": user_bytes,
                "contexts.jsonl": raw_contexts, "manifest.json": canonical(manifest),
                "control.jsonl": b"".join(canonical(c) for c in control),
                "verification.json": canonical(summary), "provenance.json": canonical(provenance)}
    output = output.resolve()
    require(output != ROOT / "outputs" and output.is_relative_to(ROOT / "outputs") and not output.exists(),
            "Use fresh private outputs child; refuse overwrite")
    f.preflight_private_paths([output / name for name in PAYLOAD_NAMES | {"SHA256SUMS"}])
    require(source_before == sources(), "Preparation source changed")
    require(data_pins == {name: file_sha(data / name) for name in DATA_NAMES}, "Source data changed")
    require(package_before == {p.relative_to(package).as_posix(): file_sha(p) for p in package.rglob("*") if p.is_file()},
            "Official package changed")
    require(sha(raw_protocol) == file_sha(baseline / "protocol.json") and sha(raw_contexts) == file_sha(baseline / "contexts.jsonl"),
            "Frozen baseline inputs changed")
    output.mkdir(parents=True, exist_ok=False)
    for name, raw in payloads.items():
        with (output / name).open("xb") as stream:
            stream.write(raw)
    inventory = "".join(f"{sha(raw)}  {name}\n" for name, raw in sorted(payloads.items())).encode("ascii")
    with (output / "SHA256SUMS").open("xb") as stream:
        stream.write(inventory)
    return {"bundle_dir": str(output), "inventory_sha256": sha(inventory), **summary}


def validate_bundle(bundle, inventory_pin):
    entries = inventory_entries((bundle / "SHA256SUMS").read_bytes(), inventory_pin, PAYLOAD_NAMES)
    require({p.name for p in bundle.iterdir() if p.is_file()} == PAYLOAD_NAMES | {"SHA256SUMS"}
            and not any(p.is_dir() or p.is_symlink() for p in bundle.iterdir()), "Unexpected bundle content")
    for name, pin in entries.items():
        require(file_sha(bundle / name) == pin, "Inference payload byte hash differs")
    user_bytes = (bundle / "users.txt").read_bytes()
    users = [line.strip() for line in user_bytes.decode().splitlines() if line.strip()]
    protocol = strict_load((bundle / "input-protocol.json").read_bytes())
    require(sha(user_bytes) == protocol["users_file_sha256"], "Copied official user hash differs")
    require(protocol["official_protocol_file_sha256"] == OFFICIAL_PROTOCOL_SHA256, "Official protocol reference differs")
    manifest = strict_load((bundle / "manifest.json").read_bytes())
    require(set(manifest) == {"schema", "input_protocol_sha256", "cutoff_exclusive", "users"}
            and manifest["schema"] == "fkn-final-original-asset-features-v1"
            and manifest["input_protocol_sha256"] == sha(canonical(protocol)) and manifest["cutoff_exclusive"] == CUTOFF,
            "Feature manifest binding differs")
    contexts = [strict_load(line) for line in (bundle / "contexts.jsonl").read_bytes().splitlines() if line.strip()]
    controls = [strict_load(line) for line in (bundle / "control.jsonl").read_bytes().splitlines() if line.strip()]
    result = validate_content(protocol, contexts, manifest["users"], controls, users)
    require(strict_load((bundle / "verification.json").read_bytes()) == result, "Verification record differs")
    provenance = strict_load((bundle / "provenance.json").read_bytes())
    require(provenance["outcome_free"] is True and provenance["alias_policy"] is None
            and provenance["alias_status"] == "pending_not_assigned", "Provenance outcome/alias state differs")
    require(provenance["source_contexts_sha256"] == file_sha(bundle / "contexts.jsonl"), "Saved contexts not byte preserved")
    return {"inventory_sha256": inventory_pin, "payload_files": len(entries), "inventory_complete": True, **result}


def access_guard(event, args):
    if event == "import" and args[0].split(".")[0] in {"torch", "mlx", "mlx_lm", "transformers", "huggingface_hub"}:
        raise PermissionError("Model imports prohibited during input preparation")
    if event.startswith("socket."):
        raise PermissionError("No network during input preparation")
    if event == "open" and isinstance(args[0], (str, bytes)):
        name = Path(args[0].decode() if isinstance(args[0], bytes) else args[0]).name.lower()
        if name in {"metrics.json", "per_user.csv", "per_user.json", "truth.json", "labels.json", "predictions.csv"}:
            raise PermissionError("Outcome/evaluation files prohibited during input preparation")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    commands = p.add_subparsers(dest="command", required=True)
    b = commands.add_parser("build")
    b.add_argument("--data-dir", type=Path, required=True)
    b.add_argument("--package-dir", type=Path, required=True)
    b.add_argument("--baseline-dir", type=Path, required=True)
    b.add_argument("--output-dir", type=Path, required=True)
    v = commands.add_parser("validate")
    v.add_argument("--bundle-dir", type=Path, required=True)
    v.add_argument("--inventory-sha256", required=True)
    a = p.parse_args()
    sys.addaudithook(access_guard)
    try:
        result = build(a.data_dir, a.package_dir, a.baseline_dir, a.output_dir) if a.command == "build" else validate_bundle(a.bundle_dir, a.inventory_sha256)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        p.exit(2, f"Input preparation/validation refused ({type(exc).__name__}); no private records printed.\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
