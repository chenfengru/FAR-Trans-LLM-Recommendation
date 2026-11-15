"""Two fresh seed-0 historical freezes, old/new audit, and PR #10 loader-only check."""
from __future__ import annotations

import argparse
import base64
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import feature_manifest as legacy
from audit_coverage import require
from feature_interface_v2 import (_prepare_comparison_export, _write_comparison_export,
                                  build_private_paths, digest_private_paths, payload_hashes,
                                  preflight_private_paths, sha)

HERE = Path(__file__).resolve().parent
PR10_COMMIT = "80f81170376fb7e588baa2cac569b005a465eff7"
REPO = "chenfengru/FAR-Trans-LLM-Recommendation"
MAC_CONTEXTS_SHA = "dec2d41c4ff52072b4f548102c102f0aacc743466204ccdf627f58f90e75427d"
MAC_REFERENCE = "https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/10#issuecomment-6879799100"


def file_sha(path):
    return sha(Path(path).read_bytes())


def write(path, value):
    Path(path).write_bytes(legacy.canonical_bytes(value))


def contract_private_paths(root):
    root = Path(root)
    return [root / "hw2/ranking" / name for name in ("deterministic_plugin.py", "scoring.py")] + [root / "reference.json"]


def freeze_private_paths(root):
    root = Path(root)
    paths = [root / "protected-before.json", root / "per-user-comparison.json",
             root / "pr10-loader.stdout.json", root / "pr10-loader.stderr.log"]
    paths += contract_private_paths(root / "pr10-contract")
    for name in ("run-a", "run-b"):
        paths += [root / f"{name}.{suffix}" for suffix in ("stdout.log", "stderr.log", "execution.json")]
        paths += build_private_paths(root / name)
    return paths


def digest_audit_private_paths(audit):
    audit = Path(audit)
    return [audit / "aggregate-before-shared-digests.json", audit / "per-user-digest-comparison.json",
            *digest_private_paths(audit / "legacy"), *digest_private_paths(audit / "seed0-v2")]


def cache_contract(root, gh):
    """Cache exactly two pinned, unmodified consumer files; never edit/check out teammate branches."""
    require(not os.path.lexists(root), "Contract cache output exists; do not overwrite")
    preflight_private_paths(contract_private_paths(root))
    root.mkdir()
    target = root / "hw2/ranking"
    target.mkdir(parents=True)
    files = {}
    for name in ("deterministic_plugin.py", "scoring.py"):
        remote = f"hw2/ranking/{name}"
        command = [str(gh), "api", f"repos/{REPO}/contents/{remote}?ref={PR10_COMMIT}"]
        record = json.loads(subprocess.check_output(command, text=True, encoding="utf-8"))
        content = base64.b64decode(record["content"])
        blob = hashlib.sha1(b"blob " + str(len(content)).encode() + b"\0" + content).hexdigest()
        require(blob == record["sha"], "PR #10 reference Git blob mismatch")
        (target / name).write_bytes(content)
        files[name] = {"git_blob": blob, "sha256": sha(content)}
    write(root / "reference.json", {"repository": REPO, "commit": PR10_COMMIT, "files": files})
    return files


def check_contract(root, manifest, baseline):
    provenance = json.loads((root / "reference.json").read_text(encoding="utf-8"))
    require(provenance["commit"] == PR10_COMMIT, "Wrong PR #10 source revision")
    for name, expected in provenance["files"].items():
        require(file_sha(root / "hw2/ranking" / name) == expected["sha256"], "Cached PR #10 source changed")
    os.environ.update(FAR_TRANS_FEATURE_MANIFEST=str(manifest),
                      FAR_TRANS_BASELINE_PROTOCOL=str(baseline / "protocol.json"),
                      FAR_TRANS_MANIFEST_SHA256=file_sha(manifest))
    spec = importlib.util.spec_from_file_location("pinned_pr10_plugin", root / "hw2/ranking/deterministic_plugin.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    protocol, by_user = module._load_contract()
    # _load_contract validates features through score units, but never calls rerank/rank_top10 or nDCG.
    return {"pr10_revision": PR10_COMMIT, "loader_accepted": True,
            "users": len(by_user), "feature_rows": sum(len(rows) for ids, rows in by_user.values()),
            "protocol_hash": protocol["protocol_hash"], "manifest_sha256": file_sha(manifest),
            "rerank_called": False, "ndcg_calculated": False, "source_files": provenance["files"]}


def compare_documents(old, new):
    old_ids = [entry["user_id"] for entry in old["users"]]
    new_ids = [entry["user_id"] for entry in new["users"]]
    require(set(old_ids) == set(new_ids), "Cohort membership changed")
    old_by_id = {entry["user_id"]: entry for entry in old["users"]}
    counts = {"users": len(new_ids), "users_with_candidate_order_changes": 0,
              "users_with_candidate_membership_changes": 0, "candidate_positions_changed": 0,
              "old_only_candidate_rows": 0, "new_only_candidate_rows": 0,
              "users_with_ordered_feature_payload_changes": 0, "users_with_common_id_value_changes": 0,
              "common_candidate_rows": 0, "common_candidate_rows_values_changed": 0,
              "common_rows_prior_asset_buys_changed": 0, "common_rows_category_affinity_changed": 0,
              "common_rows_normalized_popularity_changed": 0,
              "users_permutation_only": 0, "users_unchanged_feature_payload": 0}
    details = []
    for entry in new["users"]:
        uid = entry["user_id"]
        previous = old_by_id[uid]
        a, b = previous["candidate_ids"], entry["candidate_ids"]
        a_rows = {row["candidate_id"]: row for row in previous["feature_rows"]}
        b_rows = {row["candidate_id"]: row for row in entry["feature_rows"]}
        common = set(a) & set(b)
        changed_fields = {key: sum(a_rows[isin][key] != b_rows[isin][key] for isin in common)
                          for key in ("prior_asset_buys", "category_affinity", "normalized_popularity")}
        changed_values = sum(a_rows[isin] != b_rows[isin] for isin in common)
        old_hash = sha(legacy.canonical_bytes(previous))
        new_hash = sha(legacy.canonical_bytes(entry))
        counts["users_with_candidate_order_changes"] += a != b
        counts["users_with_candidate_membership_changes"] += set(a) != set(b)
        counts["candidate_positions_changed"] += sum(i != j for i, j in zip(a, b))
        counts["old_only_candidate_rows"] += len(set(a) - set(b))
        counts["new_only_candidate_rows"] += len(set(b) - set(a))
        counts["users_with_ordered_feature_payload_changes"] += old_hash != new_hash
        counts["users_with_common_id_value_changes"] += changed_values > 0
        counts["common_candidate_rows"] += len(common)
        counts["common_candidate_rows_values_changed"] += changed_values
        for key, amount in changed_fields.items():
            counts[f"common_rows_{key}_changed"] += amount
        counts["users_permutation_only"] += a != b and set(a) == set(b) and changed_values == 0
        counts["users_unchanged_feature_payload"] += old_hash == new_hash
        details.append({"user_id": uid, "old_candidate_ids": a, "new_candidate_ids": b,
                        "old_canonical_payload_sha256": old_hash, "new_canonical_payload_sha256": new_hash,
                        "membership_changed": set(a) != set(b), "common_value_changes": changed_fields})
    return {"ordered_users_identical": old_ids == new_ids, "counts": counts,
            "old_canonical_hashes": payload_hashes(old), "new_canonical_hashes": payload_hashes(new)}, details


def digest_existing(args):
    """Extend the new aggregate report only; preserve every original frozen input."""
    require(all((args.baseline_dir, args.old_manifest, args.output_dir, args.digest_audit_dir)),
            "Supply existing baseline/manifest/freeze paths and a fresh private digest-audit directory")
    require(not os.path.lexists(args.digest_audit_dir), "Digest audit exists; do not overwrite")
    preflight_private_paths(digest_audit_private_paths(args.digest_audit_dir),
        [args.summary_path, args.digest_audit_dir / "legacy/comparison-digests.json",
         args.digest_audit_dir / "seed0-v2/comparison-digests.json"])
    root, audit = args.output_dir.resolve(), args.digest_audit_dir.resolve()
    original_summary = args.summary_path.read_bytes()
    summary = json.loads(original_summary)
    require("shared_comparison_v1" not in summary, "Shared digest analysis already recorded; do not duplicate")
    old_manifest = args.old_manifest.resolve()
    new_manifest = root / "run-a/manifest.json"
    protected = {str(p): file_sha(p) for p in (old_manifest, new_manifest,
        args.baseline_dir / "protocol.json", args.baseline_dir / "contexts.jsonl",
        root / "run-a/frozen-baseline/protocol.json", root / "run-a/frozen-baseline/contexts.jsonl")}
    # Validate both exports in memory first. A rejected second input leaves no first private export.
    old, old_private, _ = _prepare_comparison_export(old_manifest, args.baseline_dir, summary["old_manifest_sha256"])
    new, new_private, _ = _prepare_comparison_export(new_manifest, root / "run-a/frozen-baseline", summary["new_manifest_sha256"])
    private_comparison = [{"user_id": a["user_id"], "frozen_index": index,
                           "same_user_at_index": a["user_id"] == b["user_id"],
                           "candidate_digest_equal": a["candidate_sha256"] == b["candidate_sha256"],
                           "feature_digest_equal": a["feature_sha256"] == b["feature_sha256"]}
                          for index, (a, b) in enumerate(zip(old_private, new_private))]
    keys = ("ordered_users_sha256", "ordered_candidates_sha256", "ordered_six_decimal_features_sha256")
    analysis = {"specification": new["specification"], "legacy_windows": old, "seed0_windows_v2": new,
        "local_component_digests_equal": {key: old[key] == new[key] for key in keys},
        "local_user_order_mismatches": sum(not row["same_user_at_index"] for row in private_comparison),
        "local_users_with_candidate_digest_changes": sum(not row["candidate_digest_equal"] for row in private_comparison),
        "local_users_with_feature_digest_changes": sum(not row["feature_digest_equal"] for row in private_comparison),
        "counterparty_matching_spec_digests_available": False,
        "cross_platform_input_identity": "pending_same_spec_counterparty_report",
        "raw_context_hash_difference_does_not_prove_content_difference": True,
        "required_counterparty_report": ["specification", "users=100", "candidates_per_user=50", "feature_rows=5000",
            *keys, "own manifest_raw_sha256", "own genuine local_protocol_hash", "verified seed-0 producer provenance"],
        "no_models_or_freezes_regenerated": True, "ndcg_calculated": False,
        "private_audit_records_published": False}
    require(all(file_sha(Path(p)) == value for p, value in protected.items()), "Frozen artifact changed while digesting")
    summary["shared_comparison_v1"] = analysis
    require({key: summary[key] for key in json.loads(original_summary)} == json.loads(original_summary),
            "Original aggregate fields changed")
    audit.mkdir(parents=True, exist_ok=False)
    (audit / "aggregate-before-shared-digests.json").write_bytes(original_summary)
    _write_comparison_export(audit / "legacy", old, old_private)
    _write_comparison_export(audit / "seed0-v2", new, new_private)
    write(audit / "per-user-digest-comparison.json", private_comparison)
    write(args.summary_path, summary)  # Explicitly publishable aggregate update, not a private target.
    print(json.dumps(analysis, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path)
    parser.add_argument("--baseline-dir", type=Path)
    parser.add_argument("--old-manifest", type=Path)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--summary-path", type=Path, default=HERE / "seed0-interface-summary.json")
    parser.add_argument("--gh", type=Path)
    parser.add_argument("--check-contract", action="store_true")
    parser.add_argument("--contract-root", type=Path)
    parser.add_argument("--digest-existing", action="store_true")
    parser.add_argument("--digest-audit-dir", type=Path)
    args = parser.parse_args()
    if args.digest_existing:
        digest_existing(args)
        return
    if args.check_contract:
        result = check_contract(args.contract_root.resolve(), args.old_manifest.resolve(), args.baseline_dir.resolve())
        print(json.dumps(result, indent=2))
        return
    require(all((args.data_dir, args.baseline_dir, args.old_manifest, args.output_dir, args.gh)), "Supply configurable paths")
    require(not os.path.lexists(args.output_dir) and not os.path.lexists(args.summary_path),
            "Output/summary already exists; never overwrite")
    # Check parent logs/cache/audits AND both subprocesses' exact private children before mkdir/network/workers.
    preflight_private_paths(freeze_private_paths(args.output_dir),
        [args.summary_path, args.output_dir / "run-a/provenance.json", args.output_dir / "run-b/provenance.json"])
    data, baseline, old_manifest, output = (p.resolve() for p in
                                            (args.data_dir, args.baseline_dir, args.old_manifest, args.output_dir))
    protected_paths = [baseline / name for name in ("protocol.json", "contexts.jsonl", "predictions.csv", "per_user.csv", "metrics.json")
                       if (baseline / name).exists()]
    protected_paths += [old_manifest, HERE / "feature_manifest.py", HERE / "feature_prompt.py",
                        HERE / "feature-manifest-summary.json"]
    protected_paths += list((HERE.parents[2] / "third_party/teacher_far_trans").glob("*.py"))
    before = {str(p): file_sha(p) for p in protected_paths}
    output.mkdir(parents=True)
    write(output / "protected-before.json", before)
    contract = output / "pr10-contract"
    contract_sources = cache_contract(contract, args.gh)
    environment = os.environ.copy()
    environment.update(PYTHONHASHSEED="0", PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")
    for secret in ("GH_TOKEN", "GITHUB_TOKEN"):
        environment.pop(secret, None)
    runs = []
    for name in ("run-a", "run-b"):
        destination = output / name
        command = [sys.executable, "-B", str(HERE / "feature_interface_v2.py"), "freeze",
                   "--data-dir", str(data), "--baseline-dir", str(baseline), "--output-dir", str(destination)]
        start = time.perf_counter()
        completed = subprocess.run(command, env=environment, cwd=HERE.parents[2], capture_output=True,
                                   text=True, encoding="utf-8", timeout=180)
        (output / f"{name}.stdout.log").write_text(completed.stdout, encoding="utf-8")
        (output / f"{name}.stderr.log").write_text(completed.stderr, encoding="utf-8")
        write(output / f"{name}.execution.json", {"command": command, "pythonhashseed": "0",
                                                "returncode": completed.returncode, "seconds": time.perf_counter() - start})
        require(completed.returncode == 0, f"Seed-0 worker {name} failed; inspect preserved logs")
        runs.append(json.loads((destination / "provenance.json").read_text(encoding="utf-8")))
    require(runs[0]["pid"] != runs[1]["pid"], "Need independent fresh worker processes")
    require(runs[0]["hash_probe"] == runs[1]["hash_probe"], "Seed-0 hash probes differ")
    for name in ("manifest.json", "frozen-baseline/protocol.json", "frozen-baseline/contexts.jsonl"):
        require((output / "run-a" / name).read_bytes() == (output / "run-b" / name).read_bytes(),
                f"Fresh-process artifact differs: {name}")
    old = json.loads(old_manifest.read_text(encoding="utf-8"))
    new = json.loads((output / "run-a/manifest.json").read_text(encoding="utf-8"))
    comparison, details = compare_documents(old, new)
    write(output / "per-user-comparison.json", details)
    # Verify the same arithmetic reproduces original row payloads on the original pools, without CBF regeneration.
    old_protocol = json.loads((baseline / "protocol.json").read_text(encoding="utf-8"))
    old_pools = {entry["user_id"]: entry["candidate_ids"] for entry in old["users"]}
    reproduced_old, _, old_diagnostics = legacy.build_document(data, old_protocol, old_pools)
    require(reproduced_old["users"] == old["users"], "Original feature payload cannot be reproduced")
    new_diagnostics = json.loads((output / "run-a/per-user-audit.json").read_text(encoding="utf-8"))
    old_max = {row["user_id"]: row["pool_max_distinct_buyers"] for row in old_diagnostics}
    changed_max = sum(row["pool_max_distinct_buyers"] != old_max[row["user_id"]] for row in new_diagnostics)
    command = [sys.executable, "-B", str(Path(__file__).resolve()), "--check-contract", "--contract-root", str(contract),
               "--old-manifest", str(output / "run-a/manifest.json"),
               "--baseline-dir", str(output / "run-a/frozen-baseline")]
    checked = subprocess.run(command, env=environment, capture_output=True, text=True, encoding="utf-8", timeout=60)
    (output / "pr10-loader.stdout.json").write_text(checked.stdout, encoding="utf-8")
    (output / "pr10-loader.stderr.log").write_text(checked.stderr, encoding="utf-8")
    require(checked.returncode == 0, "Pinned PR #10 contract loader rejected artifacts")
    contract_result = json.loads(checked.stdout)
    require(all(file_sha(Path(p)) == value for p, value in before.items()), "Original artifact/source changed")
    contexts_sha = file_sha(output / "run-a/frozen-baseline/contexts.jsonl")
    summary = {"status": "confirmed_policy_seed0_input_freeze_complete", "policy_version": runs[0]["policy_version"],
        "wire_schema_version": 1, "metadata_version": 2, "old_manifest_sha256": before[str(old_manifest)],
        "new_manifest_sha256": runs[0]["manifest_sha256"], "old_protocol_hash": old_protocol["protocol_hash"],
        "new_protocol_hash": runs[0]["protocol_hash"], "protocol_values_identical": old_protocol["protocol_hash"] == runs[0]["protocol_hash"],
        "fresh_processes": [{"pid": run["pid"], "pythonhashseed": run["pythonhashseed"],
                             "manifest_sha256": run["manifest_sha256"]} for run in runs],
        "fresh_process_protocol_context_and_manifest_bytes_identical": True,
        "comparison": comparison, "users_pool_popularity_max_changed": changed_max,
        "original_feature_payload_reproduced": True, "original_artifacts_preserved": True,
        "historical_removal_invariance": all(run["historical_removal_invariance"] for run in runs),
        "contexts_sha256": contexts_sha, "reported_mac_seed0_contexts_sha256": MAC_CONTEXTS_SHA,
        "matches_reported_mac_seed0_contexts_bytes": contexts_sha == MAC_CONTEXTS_SHA,
        "mac_reference": MAC_REFERENCE, "source_lf_normalized_sha256": runs[0]["source_lf_normalized_sha256"],
        "counts": runs[0]["counts"], "pr10_contract": contract_result,
        "pr10_reference_sources": contract_sources,
        "legacy_pr10_preparation_wrapper_needs_reviewed_api_update": True,
        "new_freeze_contains_scored_baseline": False, "models_run": 0, "ndcg_calculated": False,
        "review_boundary": "PR #10 loader validated; teammate source/branches unchanged; Mac hash is published reference evidence"}
    write(args.summary_path, summary)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
