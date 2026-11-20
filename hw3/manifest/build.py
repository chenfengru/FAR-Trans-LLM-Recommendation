"""Historical-only HW3 window manifest builder; never reads evaluation labels.

Reuses the *confirmed* HW2 historical feature arithmetic and unchanged instructor
CBF ranking. New configurable windows do not bypass or modify HW2's 100-user
June validation gates. Keep all generated documents in Git-ignored outputs.
"""
from __future__ import annotations

import argparse
from datetime import date
import hashlib
import json
import os
from pathlib import Path
import platform

ROOT = Path(__file__).resolve().parents[2]
OUTPUT_NAMES = ("protocol.json", "manifest.json", "contexts.jsonl", "provenance.json")


def canonical(value: object) -> bytes:
    return (json.dumps(value, sort_keys=True, ensure_ascii=False,
                       allow_nan=False, separators=(",", ":")) + "\n").encode("utf-8")


def sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def select_users(eligible: set[str], size: int, *, seed: int = 42,
                 excluded: set[str] | None = None) -> list[str]:
    """Only pre-cutoff warm eligibility may determine membership."""
    if type(size) is not int or size <= 0 or type(seed) is not int or seed < 0:
        raise ValueError("Require positive size and nonnegative integer selection seed")
    if type(eligible) is not set or any(type(u) is not str or not u for u in eligible):
        raise ValueError("Require a set of nonempty exact historical user IDs")
    excluded = set() if excluded is None else excluded
    if type(excluded) is not set or any(type(u) is not str for u in excluded):
        raise ValueError("Excluded IDs must be a set of exact strings")
    pool = eligible - excluded
    users = sorted(pool, key=lambda u: (hashlib.sha256(f"{seed}:{u}".encode("utf-8")).hexdigest(), u))
    if len(users) < size:
        raise ValueError("Insufficient historical warm users; do not shrink or substitute")
    return users[:size]


def build_protocol(cutoff: str, end_exclusive: str, users: list[str], assets: set[str],
                   source_sha256: dict[str, str], *, seed: int, excluded: set[str]) -> dict:
    """Versioned development protocol; distinct from immutable HW2 protocol."""
    try:
        start, end = date.fromisoformat(cutoff), date.fromisoformat(end_exclusive)
    except (TypeError, ValueError) as exc:
        raise ValueError("Require ISO calendar dates") from exc
    if str(start) != cutoff or str(end) != end_exclusive or end <= start:
        raise ValueError("Require exact ISO dates with end_exclusive after cutoff")
    if type(users) is not list or not users or len(users) != len(set(users)):
        raise ValueError("Require unique ordered selected users")
    if type(assets) is not set or len(assets) < 50:
        raise ValueError("Require at least 50 eligible assets")
    if not all(type(u) is str and u for u in users):
        raise ValueError("Require exact nonempty user strings")
    if not all(type(a) is str and a for a in assets):
        raise ValueError("Require exact nonempty asset strings")
    if type(seed) is not int or seed < 0 or type(excluded) is not set:
        raise ValueError("Invalid sampling contract")
    contract = {
        "schema": "fkn-hw3-development-window-v1",
        "teaching_defaults_not_official_grading_protocol": True,
        "cutoff": cutoff, "end_exclusive": end_exclusive,
        "users": users, "cohort_selection": "warm",
        "user_selection": "SHA256(seed:user_id) ascending, then literal user_id; selected from pre-cutoff warm users",
        "selection_seed": seed, "excluded_user_count": len(excluded),
        "excluded_ids_sha256": sha256(canonical(sorted(excluded))),
        "eligible_assets": sorted(assets), "exclude_seen": False,
        "candidate_count": 50, "k": 10,
        "empty_truth_policy": "zero in primary mean; nonempty mean also reported",
        "initial_positions": "excluded", "duplicate_policy": "exact full rows only",
        "profile_use": "display only in classical baselines",
        "asset_feature_fields": ["assetCategory", "assetSubCategory", "sector", "industry", "marketID"],
        "source_sha256": source_sha256,
    }
    # This mirrors the existing HW2 protocol hash rule (JSON sort_keys, no other change).
    contract["protocol_hash"] = sha256(json.dumps(contract, sort_keys=True).encode("utf-8"))
    return contract


def build_window(data_dir: Path, cutoff: str, end_exclusive: str, size: int, *,
                 seed: int = 42, excluded: set[str] | None = None) -> dict:
    """Build one private sealed input set in memory, without future truth."""
    if os.environ.get("PYTHONHASHSEED") != "0":
        raise ValueError("Require fresh PYTHONHASHSEED=0 process")
    # Intentional reuse; no independent feature arithmetic, scoring or labels.
    from hw2._yuqi_interfaces import load_implementation
    f = load_implementation("feature_interface_v2")
    f.require_seed0()
    data_dir = Path(data_dir)
    assets, profiles, history = f.legacy.historical_inputs(data_dir, cutoff)
    eligible_users = set(profiles) & set(history)
    selected = select_users(eligible_users, size, seed=seed, excluded=excluded)
    source_hashes = f.source_hashes(data_dir)  # full file hashes = provenance, not features
    excluded_set = set() if excluded is None else set(excluded)
    protocol = build_protocol(cutoff, end_exclusive, selected, set(assets), source_hashes,
                              seed=seed, excluded=excluded_set)
    teacher = f.legacy.teacher
    features = {asset: teacher.tokens(row) for asset, row in assets.items()}
    popularity = teacher.popularity_scores(history, assets)
    contexts, _ = teacher.contexts_for(selected, assets, profiles, history, features,
                                       popularity, cutoff, 50, False)
    if list(contexts) != selected:
        raise ValueError("Context user order differs from hashed selection")
    for uid in selected:
        context = contexts[uid]
        ids = [entry["id"] for entry in context["candidate_assets"]]
        if (len(ids) != len(set(ids)) or len(ids) != 50
                or any(asset not in assets for asset in ids)):
            raise ValueError("Invalid ordered top-50 candidate list")
    document, diagnostics, private_diagnostics = f.confirmed_document(
        data_dir, protocol, list(contexts.values()))
    f.validate_document(document, protocol, list(contexts.values()))
    if document["protocol_hash"] != protocol["protocol_hash"]:
        raise ValueError("Manifest protocol hash mismatch")
    return {"protocol": protocol, "manifest": document,
            "contexts": list(contexts.values()),
            "aggregate_counts": dict(diagnostics), "private_diagnostics": private_diagnostics,
            "payload_digests": f.payload_hashes(document)}


def save_window(bundle: dict, output_dir: Path) -> dict:
    """Refuse existing/unignored destinations; write only a new private directory."""
    from hw2._yuqi_interfaces import load_implementation
    f = load_implementation("feature_interface_v2")
    output_dir = Path(output_dir)
    paths = [output_dir / name for name in OUTPUT_NAMES]
    f.preflight_private_paths(paths, repository_root=ROOT)
    if output_dir.exists():
        raise FileExistsError("Refuse to reuse or overwrite an existing run directory")
    payloads = {
        "protocol.json": canonical(bundle["protocol"]),
        "manifest.json": f.legacy.canonical_bytes(bundle["manifest"]),
        "contexts.jsonl": b"".join(canonical(ctx) for ctx in bundle["contexts"]),
    }
    provenance = {
        "schema": "fkn-hw3-private-manifest-provenance-v1",
        "python": platform.python_version(),
        "pythonhashseed": os.environ.get("PYTHONHASHSEED"),
        "protocol_hash": bundle["protocol"]["protocol_hash"],
        "file_sha256": {name: sha256(content) for name, content in payloads.items()},
        "payload_digests": bundle["payload_digests"],
        "selected_users": len(bundle["protocol"]["users"]),
        "candidate_rows": 50 * len(bundle["protocol"]["users"]),
        "future_label_data_read": False,
        "model_calls": 0,
        "warning": "Private output; not a course official benchmark or Mac cross-runtime parity proof",
    }
    payloads["provenance.json"] = canonical(provenance)
    output_dir.mkdir(parents=True, exist_ok=False)
    for name, content in payloads.items():
        (output_dir / name).write_bytes(content)
    return provenance


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--cutoff", required=True)
    parser.add_argument("--end-exclusive", required=True)
    parser.add_argument("--size", type=int, required=True)
    parser.add_argument("--selection-seed", type=int, default=42)
    parser.add_argument("--exclude-manifest", type=Path)
    parser.add_argument("--exclude-manifest-sha256")
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    exclusions: set[str] = set()
    if args.exclude_manifest is not None:
        if not args.exclude_manifest_sha256:
            parser.error("Require pinned sha256 of the previous private manifest")
        content = args.exclude_manifest.read_bytes()
        if sha256(content) != args.exclude_manifest_sha256:
            parser.error("Excluded-user manifest checksum mismatch")
        prior = json.loads(content)
        prior_cutoff = prior.get("cutoff_exclusive")
        if type(prior_cutoff) is not str or prior_cutoff >= args.cutoff:
            parser.error("Prior exclusion manifest must have an earlier cutoff")
        exclusions = {row["user_id"] for row in prior["users"]}
        if len(exclusions) != len(prior["users"]):
            parser.error("Excluded manifest contains duplicated user IDs")
    elif args.exclude_manifest_sha256:
        parser.error("--exclude-manifest-sha256 requires --exclude-manifest")
    bundle = build_window(args.data_dir, args.cutoff, args.end_exclusive, args.size,
                          seed=args.selection_seed, excluded=exclusions)
    result = save_window(bundle, args.output_dir)
    # stdout aggregate-only; no private IDs, mapping or per-user diagnostics.
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
