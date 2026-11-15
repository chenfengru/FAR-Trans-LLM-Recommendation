"""Configurable confirmed-policy interface. Historical inputs only; no scores/models."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import feature_manifest as legacy
from audit_coverage import ROOT, generate, require
from feature_prompt import build_feature_prompt, validate_feature_rows

POLICY_VERSION = "fkn-hw2-three-features/2"
CONFIRMED_STATUS = "confirmed_in_pr9_discussion_2026-11-14"
CONFIRMATION = "https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/9#issuecomment-6878368693"
SOURCE_FILES = ("transactions.csv", "asset_information.csv", "customer_information.csv", "close_prices.csv")
TIE_BREAK = "original_ordered_cbf_candidate_position"
SHARED_DIGEST_SPEC = "fkn-ordered-feature-digest-v1"


def sha(content):
    return hashlib.sha256(content).hexdigest()


def preflight_private_paths(private_paths, aggregate_paths=(), repository_root=None):
    """Read-only Git preflight of concrete targets; never create a directory/probe file.

    Aggregate paths are intentionally allowed to be publishable/tracked. They
    must not alias a private target. Explicit external selections remain allowed.
    """
    root = Path(ROOT if repository_root is None else repository_root).resolve()
    private = [Path(os.path.abspath(path)) for path in private_paths]
    aggregate = [Path(os.path.abspath(path)).resolve() for path in aggregate_paths]
    require(not any(public == secret or public in secret.parents or secret in public.parents
                    for public in aggregate for secret in (path.resolve() for path in private)),
            "Aggregate output aliases a private target or parent")
    for target in aggregate:
        require(not target.is_dir(), "Aggregate output target is a directory")
        for parent in target.parents:
            require(not os.path.lexists(parent) or parent.is_dir(), "Aggregate output parent is not a directory")
    inside = []
    for selected in private:
        actual = selected.resolve()
        require(not selected.is_relative_to(root) or actual.is_relative_to(root),
                "Private path escapes repository through a link; select an external directory explicitly")
        for parent in selected.parents:
            require(not os.path.lexists(parent) or parent.is_dir(), "Private output parent is not a directory")
        for target in dict.fromkeys((selected, actual)):
            if target.is_relative_to(root):
                inside.append(target.relative_to(root).as_posix())
    if not inside:
        return
    command = ["git", "-c", f"safe.directory={root.as_posix()}", "-C", str(root)]
    tracked_result = subprocess.run(command + ["ls-files", "--cached", "-z"], capture_output=True)
    require(tracked_result.returncode == 0, "Cannot verify Git tracking for private output")
    normalize = str.casefold if os.name == "nt" else (lambda value: value)
    tracked = {normalize(name) for name in tracked_result.stdout.decode("utf-8", "surrogateescape").split("\0") if name}
    for relative in dict.fromkeys(inside):
        parts = relative.split("/")
        require(not any(normalize("/".join(parts[:n])) in tracked for n in range(1, len(parts) + 1)),
                f"Private output target or ancestor is Git-tracked: {relative}")
        ignored = subprocess.run(command + ["check-ignore", "--no-index", "-q", "--", relative], capture_output=True)
        require(ignored.returncode == 0, f"Private output target is not verifiably Git-ignored: {relative}")


def digest_private_paths(output_dir):
    return [Path(output_dir) / "per-user-digest-audit.json"]


def build_private_paths(output_dir):
    output = Path(output_dir)
    return [output / "manifest.json", output / "per-user-audit.json",
            output / "frozen-baseline/protocol.json", output / "frozen-baseline/contexts.jsonl",
            *[output / ".historical-only" / name for name in SOURCE_FILES]]


def policy_metadata():
    return {"version": POLICY_VERSION, "status": CONFIRMED_STATUS, "confirmation": CONFIRMATION,
            "ranking_tie_break": TIE_BREAK, "prior_buy_counts": "exact nonnegative integers, uncapped in feature rows",
            "category_policy": "latest strictly earlier snapshot; normalized conflicts/missing -> zero affinity; no backfill",
            "affinity_denominator": "all retained eligible pre-cutoff Buy rows, repeats and unknown-category buys included",
            "popularity_normalization": "distinct buyers across all historical customers / maximum in user's fixed top-50; zero if max zero",
            "precision": "ratios quantized once to six decimals, half even; no consumer recomputation"}


def require_seed0():
    require(os.environ.get("PYTHONHASHSEED") == "0", "Launch a fresh subprocess with PYTHONHASHSEED=0")


def protocol_digest(protocol):
    return sha(json.dumps({k: v for k, v in protocol.items() if k != "protocol_hash"}, sort_keys=True).encode())


def source_hashes(data_dir, normalize_line_endings=False):
    result = {}
    for name in SOURCE_FILES:
        content = (Path(data_dir) / name).read_bytes()
        if normalize_line_endings:
            content = content.replace(b"\r\n", b"\n")
        result[name] = sha(content)
    return result


def load_baseline(baseline_dir, data_dir=None):
    """Read each collaborator's genuine local protocol and ordered historical contexts."""
    baseline_dir = Path(baseline_dir)
    protocol = json.loads((baseline_dir / "protocol.json").read_text(encoding="utf-8"))
    require(protocol.get("protocol_hash") == protocol_digest(protocol), "Baseline protocol hash invalid")
    require(protocol["cutoff"] == "2021-06-01" and protocol["end_exclusive"] == "2021-07-01"
            and protocol["cohort_selection"] == "warm" and not protocol["exclude_seen"]
            and protocol["candidate_count"] == 50 and protocol["k"] == 10,
            "Require unchanged Homework 2 teaching settings")
    users = protocol["users"]
    require(len(users) == len(set(users)) == 100, "Require 100 unique ordered users")
    if data_dir is not None:
        require(source_hashes(data_dir) == protocol["source_sha256"], "Data bytes differ from this local baseline")
    contexts = [json.loads(line) for line in
                (baseline_dir / "contexts.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    require([row["user_id"] for row in contexts] == users, "Baseline context user order differs")
    for row in contexts:
        ids = [a["id"] for a in row["candidate_assets"]]
        require(len(ids) == len(set(ids)) == 50 and set(ids) <= set(protocol["eligible_assets"]), "Invalid frozen pool")
        require(row["cutoff"] == protocol["cutoff"] and row["eligible_asset_ids"] == protocol["eligible_assets"],
                "Context cutoff/eligibility differs")
    return protocol, contexts


def historical_protocol(data_dir, users, assets):
    """Starter.py lines 327–342 recipe, computed from history/source bytes, never copied/retagged."""
    protocol = {"teaching_defaults_not_official_grading_protocol": True,
                "cutoff": "2021-06-01", "end_exclusive": (date(2021, 6, 1) + timedelta(days=30)).isoformat(),
                "users": users, "cohort_selection": "warm", "eligible_assets": sorted(assets),
                "exclude_seen": False, "candidate_count": 50, "k": 10,
                "empty_truth_policy": "zero in primary mean; nonempty mean also reported",
                "initial_positions": "excluded", "duplicate_policy": "exact full rows only",
                "profile_use": "display only in classical baselines",
                "asset_feature_fields": ["assetCategory", "assetSubCategory", "sector", "industry", "marketID"],
                "source_sha256": source_hashes(data_dir)}
    protocol["protocol_hash"] = protocol_digest(protocol)
    return protocol


def pools_from_contexts(contexts):
    return {row["user_id"]: [a["id"] for a in row["candidate_assets"]] for row in contexts}


def payload_hashes(document):
    """Cross-platform comparison hashes intentionally exclude byte-protocol and policy metadata."""
    entries = document["users"]
    return {"ordered_users_sha256": sha(legacy.canonical_bytes([e["user_id"] for e in entries])),
            "ordered_candidates_sha256": sha(legacy.canonical_bytes(
                [{"user_id": e["user_id"], "candidate_ids": e["candidate_ids"]} for e in entries])),
            "canonical_features_sha256": sha(legacy.canonical_bytes(entries))}


def confirmed_document(data_dir, protocol, contexts):
    """Reuse unchanged historical arithmetic; version new metadata instead of editing old artifacts."""
    document, counts, diagnostics = legacy.build_document(Path(data_dir), protocol, pools_from_contexts(contexts))
    document = copy.deepcopy(document)
    document["metadata_version"] = 2
    document["status"] = CONFIRMED_STATUS
    document["rules"]["status"] = CONFIRMED_STATUS
    document["feature_policy"] = policy_metadata()
    document["freeze"] = {"pythonhashseed": "0", "candidate_source": "unchanged instructor CBF, seed 0",
                          **payload_hashes(document)}
    return document, counts, diagnostics


def validate_document(document, protocol, contexts):
    # Keep schema_version=1: this is the wire schema accepted by PR #10's loader.
    require(type(document.get("schema_version")) is int and document["schema_version"] == 1, "Unsupported wire schema")
    require(type(document.get("metadata_version")) is int and document["metadata_version"] == 2
            and document.get("feature_policy") == policy_metadata(),
            "Policy metadata/version differs")
    require(document.get("status") == CONFIRMED_STATUS, "Confirmed status missing")
    expected_rules = dict(legacy.RULES, status=CONFIRMED_STATUS)
    require(document.get("rules") == expected_rules, "Confirmed feature rules differ")
    require(document["protocol_hash"] == protocol["protocol_hash"] and document["cutoff_exclusive"] == protocol["cutoff"],
            "Manifest/local protocol differ")
    require([entry["user_id"] for entry in document["users"]] == protocol["users"], "Manifest user order differs")
    pools = pools_from_contexts(contexts)
    for entry in document["users"]:
        require(entry["candidate_ids"] == pools[entry["user_id"]], "Manifest frozen pool/order differs")
        rows = validate_feature_rows(entry["candidate_ids"], entry["feature_rows"])
        for row in rows:
            for name in ("category_affinity", "normalized_popularity"):
                scaled = Decimal(str(row[name])) * 1_000_000
                require(scaled == scaled.to_integral_value(), "Feature not quantized to six decimals")
    require(document["freeze"]["pythonhashseed"] == "0", "Missing seed-0 freeze")
    require(all(document["freeze"][key] == value for key, value in payload_hashes(document).items()),
            "Canonical payload hash differs")


def load_manifest(manifest_path, expected_sha256, baseline_dir):
    """Stable consumer API: verify one serialized manifest, never recompute its feature values."""
    content = Path(manifest_path).read_bytes()
    require(sha(content) == expected_sha256, "Manifest byte hash mismatch")
    document = json.loads(content)
    require(content == legacy.canonical_bytes(document), "Noncanonical manifest serialization")
    protocol, contexts = load_baseline(baseline_dir)
    validate_document(document, protocol, contexts)
    return document


def rows_for_user(document, user_id):
    return legacy.shared_rows(document, user_id)


def prompt_for_user(document, user_id):
    rows = rows_for_user(document, user_id)
    return build_feature_prompt([r["candidate_id"] for r in rows], rows)


def six_decimal_string(value):
    """Comparison encoding only: reject, never round, unquantized values."""
    require(type(value) in (int, float), "Ratio must be a JSON number, not bool")
    decimal = Decimal(str(value))
    require(decimal.is_finite() and 0 <= decimal <= 1, "Ratio must be finite and in [0,1]")
    require(decimal * 1_000_000 == (decimal * 1_000_000).to_integral_value(),
            "Comparison requires existing six-decimal quantization")
    return format(decimal, ".6f")


def shared_payload_bytes(component, body):
    """Exact cross-platform bytes: compact UTF-8 JSON arrays, no BOM, one LF."""
    return (json.dumps([SHARED_DIGEST_SPEC, component, body], ensure_ascii=False,
                       allow_nan=False, separators=(",", ":")) + "\n").encode("utf-8")


def comparison_digests(document):
    """Digest existing rows only. Returned per-user records must remain private."""
    require(type(document.get("schema_version")) is int and document["schema_version"] == 1,
            "Require manifest wire schema 1")
    entries = document["users"]
    require(type(entries) is list and len(entries) == 100, "Require exactly 100 frozen users")
    users = [entry["user_id"] for entry in entries]
    require(all(type(uid) is str and uid and uid == uid.strip() for uid in users)
            and len(set(users)) == 100, "Require unique exact user strings")
    candidates, features, private = [], [], []
    for index, entry in enumerate(entries):
        uid, ids = entry["user_id"], entry["candidate_ids"]
        rows = validate_feature_rows(ids, entry["feature_rows"])
        # Counts become exact decimal strings; ratio strings always have six fractional digits.
        encoded_rows = [[row["candidate_id"], str(row["prior_asset_buys"]),
                         six_decimal_string(row["category_affinity"]),
                         six_decimal_string(row["normalized_popularity"])] for row in rows]
        candidates.append([uid, list(ids)])
        features.append([uid, encoded_rows])
        private.append({"user_id": uid, "frozen_index": index,
                        "candidate_sha256": sha(shared_payload_bytes("user_candidates", [uid, ids])),
                        "feature_sha256": sha(shared_payload_bytes("user_features", [uid, encoded_rows]))})
    aggregate = {"specification": SHARED_DIGEST_SPEC, "users": len(users), "candidates_per_user": 50,
                 "feature_rows": sum(len(item[1]) for item in features),
                 "ordered_users_sha256": sha(shared_payload_bytes("users", users)),
                 "ordered_candidates_sha256": sha(shared_payload_bytes("candidates", candidates)),
                 "ordered_six_decimal_features_sha256": sha(shared_payload_bytes("features", features)),
                 "serialization": "UTF-8, no BOM, compact JSON arrays, exactly one final LF; never sort users/candidates",
                 "numeric_encoding": "prior count as exact base-10 integer string; ratios as six-decimal strings, no rounding",
                 "excluded_from_content_digest": ["protocol_hash", "source hashes", "policy/status metadata", "paths", "runtime", "context display fields"]}
    return aggregate, private


def _prepare_comparison_export(manifest_path, baseline_dir, expected_sha256=None):
    """Validate/encode both exports in memory, before any output directories exist."""
    manifest_path = Path(manifest_path)
    content = manifest_path.read_bytes()
    actual_hash = sha(content)
    if expected_sha256 is not None:
        require(actual_hash == expected_sha256, "Frozen manifest byte hash differs from expected provenance")
    document = json.loads(content)
    protocol, contexts = load_baseline(baseline_dir)
    require(document["protocol_hash"] == protocol["protocol_hash"]
            and document["cutoff_exclusive"] == protocol["cutoff"], "Manifest differs from its local protocol")
    require([entry["user_id"] for entry in document["users"]] == protocol["users"], "Frozen user order differs")
    pools = pools_from_contexts(contexts)
    require(all(entry["candidate_ids"] == pools[entry["user_id"]] for entry in document["users"]),
            "Frozen candidate order differs from local baseline")
    if document.get("metadata_version") == 2:
        validate_document(document, protocol, contexts)
    aggregate, private = comparison_digests(document)
    aggregate["source_provenance"] = {"manifest_raw_sha256": actual_hash,
        "expected_raw_hash_checked": expected_sha256 is not None, "local_protocol_hash": protocol["protocol_hash"],
        "manifest_status": document.get("status"), "own_baseline_order_validated": True,
        "protocol_hash_is_not_a_cross_platform_content_digest": True}
    return aggregate, private, content


def _write_comparison_export(output_dir, aggregate, private):
    """Internal writer: caller has preflighted the complete plan and inputs."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=False)
    (output_dir / "comparison-digests.json").write_bytes(legacy.canonical_bytes(aggregate))
    (output_dir / "per-user-digest-audit.json").write_bytes(legacy.canonical_bytes(private))


def export_comparison_digests(manifest_path, baseline_dir, output_dir, expected_sha256=None):
    """Accept original/v2 metadata; reject unsafe private paths before any write."""
    output_dir = Path(output_dir)
    require(not os.path.lexists(output_dir), "Digest output exists; never overwrite private audits")
    preflight_private_paths(digest_private_paths(output_dir), [output_dir / "comparison-digests.json"])
    aggregate, private, content = _prepare_comparison_export(manifest_path, baseline_dir, expected_sha256)
    require(Path(manifest_path).read_bytes() == content, "Frozen manifest changed")
    _write_comparison_export(output_dir, aggregate, private)
    return aggregate


def verify_historical_invariance(data_dir, protocol, contexts, expected, temp_parent):
    import csv
    historical = Path(temp_parent) / ".historical-only"
    require(not os.path.lexists(historical), "Historical temporary output exists; do not overwrite")
    preflight_private_paths([historical / name for name in SOURCE_FILES])
    historical.mkdir()
    try:
        for name in SOURCE_FILES:
            with (Path(data_dir) / name).open(encoding="utf-8-sig", newline="") as source:
                reader = csv.DictReader(source)
                with (historical / name).open("w", encoding="utf-8", newline="") as target:
                    writer = csv.DictWriter(target, fieldnames=reader.fieldnames)
                    writer.writeheader()
                    writer.writerows(row for row in reader if row["timestamp"][:10] < protocol["cutoff"])
        users, rebuilt, _, assets, _ = generate(historical, protocol["cutoff"])
        require(users == protocol["users"] and list(rebuilt.values()) == contexts
                and sorted(assets) == protocol["eligible_assets"], "Historical input freeze changes with future rows absent")
        # Compare feature construction against fixed reference provenance. Do NOT forge a new protocol for truncated files.
        actual, _, _ = confirmed_document(historical, protocol, contexts)
        require(legacy.canonical_bytes(actual) == expected, "Feature values change with future rows absent")
    finally:
        shutil.rmtree(historical)  # Only this newly created temporary directory.


def build_artifacts(data_dir, baseline_dir, output_dir, *, regenerate_freeze=False):
    """Public configurable builder. freeze regenerates inputs; build consumes a genuine seed-0 baseline."""
    require_seed0()
    selected_output = Path(output_dir)
    require(not os.path.lexists(selected_output), "Output exists; preserve it and choose a fresh directory")
    preflight_private_paths(build_private_paths(selected_output), [selected_output / "provenance.json"])
    data_dir, baseline_dir, output_dir = (Path(p).resolve() for p in (data_dir, baseline_dir, output_dir))
    started = time.perf_counter()
    reference, saved_contexts = load_baseline(baseline_dir, data_dir)
    users, generated, _, assets, _ = generate(data_dir, reference["cutoff"])
    contexts = list(generated.values())
    require(users == reference["users"] and sorted(assets) == reference["eligible_assets"], "Cohort/eligibility changed")
    if regenerate_freeze:
        protocol = historical_protocol(data_dir, users, assets)
        # The settings, source bytes and user/item universe are identical; seed is not a Starter protocol field.
        require(protocol == reference, "Independent Starter-compatible protocol reconstruction differs")
    else:
        require(contexts == saved_contexts, "Seed-0 generated contexts differ from supplied baseline; create a separate freeze")
        protocol, contexts = reference, saved_contexts
    document, counts, diagnostics = confirmed_document(data_dir, protocol, contexts)
    validate_document(document, protocol, contexts)
    content = legacy.canonical_bytes(document)
    repeated, _, _ = confirmed_document(data_dir, protocol, contexts)
    require(content == legacy.canonical_bytes(repeated), "Repeated feature construction differs")
    output_dir.mkdir(parents=True, exist_ok=False)
    baseline_output = output_dir / "frozen-baseline"
    baseline_output.mkdir()
    (baseline_output / "protocol.json").write_bytes((json.dumps(protocol, ensure_ascii=False, indent=2) + "\n").encode())
    (baseline_output / "contexts.jsonl").write_bytes("".join(json.dumps(c, ensure_ascii=False) + "\n" for c in contexts).encode())
    verify_historical_invariance(data_dir, protocol, contexts, content, output_dir)
    manifest_path = output_dir / "manifest.json"
    manifest_path.write_bytes(content)
    digest = sha(content)
    load_manifest(manifest_path, digest, baseline_output)
    (output_dir / "per-user-audit.json").write_bytes(legacy.canonical_bytes(diagnostics))
    provenance = {"policy_version": POLICY_VERSION, "status": CONFIRMED_STATUS,
        "wire_schema_version": 1, "metadata_version": 2, "protocol_hash": protocol["protocol_hash"],
        "manifest_sha256": digest, **payload_hashes(document), "pythonhashseed": os.environ["PYTHONHASHSEED"],
        "pid": os.getpid(), "python": sys.version, "platform": platform.platform(),
        "hash_probe": hash("FAR-Trans seed-0 probe"), "source_byte_sha256": source_hashes(data_dir),
        "source_lf_normalized_sha256": source_hashes(data_dir, True),
        "mode": "historical_input_freeze" if regenerate_freeze else "build_from_seed0_baseline",
        "baseline_is_scored_run": False, "no_truth_loaded": True, "ndcg_calculated": False,
        "model_calls": 0, "historical_removal_invariance": True, "repeat_build_identical": True,
        "counts": counts, "elapsed_seconds": time.perf_counter() - started}
    (output_dir / "provenance.json").write_bytes(legacy.canonical_bytes(provenance))
    print(json.dumps({k: v for k, v in provenance.items() if k not in ("counts",)}, indent=2))
    return provenance


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("freeze", "build", "digests"))
    parser.add_argument("--data-dir", type=Path)
    parser.add_argument("--baseline-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--expected-manifest-sha256")
    args = parser.parse_args()
    if args.mode == "digests":
        if args.manifest is None:
            parser.error("digests requires --manifest; no raw data directory is needed")
        print(json.dumps(export_comparison_digests(args.manifest, args.baseline_dir, args.output_dir,
                                                   args.expected_manifest_sha256), indent=2))
        return
    if args.data_dir is None:
        parser.error("freeze/build requires --data-dir")
    build_artifacts(args.data_dir, args.baseline_dir, args.output_dir, regenerate_freeze=args.mode == "freeze")


if __name__ == "__main__":
    main()
