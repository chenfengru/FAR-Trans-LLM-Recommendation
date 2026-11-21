"""Produce only evaluator-ready *historical input* records for HW3 A0/A1.

This does NOT read labels, model responses, HW2 predictions, or inference journals.
It does NOT build attempt/truth envelopes or attest to actual model execution.
Generated identifiers, aliases and feature rows are private; never commit outputs.
"""
from __future__ import annotations

import argparse
from datetime import date
import hashlib
import json
import os
from pathlib import Path
import re

from hw2.ranking.scoring import rank_top10, score_candidate_rows
from hw3.id_swap.aliases import mapping_sha256
from hw3.id_swap.prompt_adapter import build_prompt_pair

ROOT = Path(__file__).resolve().parents[2]
INPUT_SCHEMA = "hw3-independent-inputs-v1"
SETTINGS_SCHEMA = "hw3-inference-settings-preimage-v1"


def canonical(value: object) -> bytes:
    return (json.dumps(value, sort_keys=True, ensure_ascii=False,
                       allow_nan=False, separators=(",", ":")) + "\n").encode("utf-8")


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha(value: object) -> bool:
    return type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def validate_settings(settings: dict) -> None:
    required = ("schema", "model_repo", "model_revision", "model_inventory_sha256",
                "tokenizer_sha256", "chat_template_sha256", "runner_source_sha256",
                "python_version", "generation")
    if type(settings) is not dict or set(settings) != set(required):
        raise ValueError("Incomplete inference settings preimage")
    if settings["schema"] != SETTINGS_SCHEMA:
        raise ValueError("Unexpected settings schema")
    if any(type(settings[key]) is not str or not settings[key] for key in
           ("model_repo", "model_revision", "python_version")):
        raise ValueError("Missing model/runtime pin")
    if any(not _sha(settings[key]) for key in
           ("model_inventory_sha256", "tokenizer_sha256", "chat_template_sha256",
            "runner_source_sha256")):
        raise ValueError("Invalid model/tokenizer/runner SHA-256")
    generation = settings["generation"]
    if type(generation) is not dict or not generation:
        raise ValueError("Generation settings must be an explicit nonempty object")
    # Prevent a user from silently supplying a non-serializable/non-finite pin.
    canonical(settings)


def assemble_inputs(
    protocol: dict, manifest: dict, contexts: list[dict], *,
    settings: dict, permutation_seed: int
) -> dict:
    """Pure, deterministic assembly; both arms consume one validated row sequence.

    The source-backed entrypoint calls the *unchanged confirmed-policy* validator
    before this function. This function also checks all core row/order bindings.
    """
    validate_settings(settings)
    if type(permutation_seed) is not int or permutation_seed < 0:
        raise ValueError("Require explicitly declared A1 seed")
    if type(protocol) is not dict or not _sha(protocol.get("protocol_hash")):
        raise ValueError("Invalid frozen protocol")
    body = {key: value for key, value in protocol.items() if key != "protocol_hash"}
    if digest(json.dumps(body, sort_keys=True).encode("utf-8")) != protocol["protocol_hash"]:
        raise ValueError("Protocol content hash differs")
    required = ("users", "eligible_assets", "candidate_count", "k", "exclude_seen",
                "cutoff", "end_exclusive")
    if any(key not in protocol for key in required):
        raise ValueError("Incomplete historical protocol")
    try:
        cutoff = date.fromisoformat(protocol["cutoff"])
        end = date.fromisoformat(protocol["end_exclusive"])
    except (TypeError, ValueError) as exc:
        raise ValueError("Require exact ISO historical window dates") from exc
    if (str(cutoff) != protocol["cutoff"] or str(end) != protocol["end_exclusive"]
            or end <= cutoff):
        raise ValueError("Require exact ISO dates with end_exclusive after cutoff")
    users, eligible = protocol["users"], protocol["eligible_assets"]
    if (type(users) is not list or not users or len(set(users)) != len(users)
            or type(eligible) is not list or eligible != sorted(set(eligible))
            or protocol["candidate_count"] != 50 or protocol["k"] != 10
            or protocol["exclude_seen"] is not False):
        raise ValueError("Invalid cohort/universe/reranker protocol")
    if (type(manifest) is not dict or manifest.get("protocol_hash") != protocol["protocol_hash"]
            or manifest.get("cutoff_exclusive") != protocol["cutoff"]):
        raise ValueError("Manifest does not bind to historical protocol")
    entries = manifest.get("users")
    if (type(entries) is not list or type(contexts) is not list
            or len(entries) != len(users) or len(contexts) != len(users)
            or [entry.get("user_id") for entry in entries] != users
            or [context.get("user_id") for context in contexts] != users):
        raise ValueError("Manifest/context user ordering differs")
    settings_hash = digest(canonical(settings))
    normalized = {
        "schema": INPUT_SCHEMA,
        "protocol": {
            "protocol_hash": protocol["protocol_hash"],
            "cutoff": protocol["cutoff"], "end_exclusive": protocol["end_exclusive"],
            "users": list(users), "eligible_assets": list(eligible),
            "candidate_count": 50, "k": 10, "exclude_seen": False,
        },
        "users": [],
    }
    for entry, context in zip(entries, contexts):
        if set(entry) != {"user_id", "candidate_ids", "feature_rows"}:
            raise ValueError("Unexpected historical manifest user fields")
        candidate_ids, rows = entry["candidate_ids"], entry["feature_rows"]
        if (type(candidate_ids) is not list or len(candidate_ids) != 50
                or len(set(candidate_ids)) != 50
                or not set(candidate_ids) <= set(eligible)):
            raise ValueError("Incorrect ordered candidate pool")
        if candidate_ids != [asset["id"] for asset in context["candidate_assets"]]:
            raise ValueError("Context/prompt candidate ordering differs")
        score_candidate_rows(candidate_ids, rows)
        a0, a1 = build_prompt_pair(candidate_ids, rows, permutation_seed=permutation_seed)
        arms = {}
        for arm in (a0, a1):
            arms[arm.arm] = {
                "candidate_ids": list(candidate_ids),
                "aliases_by_position": list(arm.assignment.aliases_by_position),
                "mapping_sha256": mapping_sha256(arm.assignment),
                "settings_sha256": settings_hash,
                "feature_payload": arm.feature_payload,
                "prompt": arm.prompt,
            }
        normalized["users"].append({
            "user_id": entry["user_id"],
            "candidate_ids": list(candidate_ids),
            "feature_rows": [dict(row) for row in rows],
            "control_asset_ids": rank_top10(candidate_ids, rows),
            "arms": arms,
        })
    return normalized


def load_verified_manifest(directory: Path) -> tuple[dict, dict, list[dict], dict]:
    """Consume a PR #16 private build, not source CSVs or future labels."""
    from hw2.ranking.features import validate_document

    directory = Path(directory)
    content = {name: (directory / name).read_bytes() for name in
               ("protocol.json", "manifest.json", "contexts.jsonl", "provenance.json")}
    provenance = json.loads(content["provenance.json"])
    hashes = provenance.get("file_sha256", {})
    for name in ("protocol.json", "manifest.json", "contexts.jsonl"):
        if digest(content[name]) != hashes.get(name):
            raise ValueError("Historical input byte checksum mismatch")
    protocol = json.loads(content["protocol.json"])
    manifest = json.loads(content["manifest.json"])
    contexts = [json.loads(line) for line in content["contexts.jsonl"].splitlines() if line]
    # Validation is from the confirmed HW2 policy; no HW2 rules are bypassed/edited.
    validate_document(manifest, protocol, contexts)
    return protocol, manifest, contexts, {name: digest(raw) for name, raw in content.items()}


def private_output(directory: Path) -> Path:
    """Require new Git-ignored output under repo's outputs root."""
    from hw2.ranking.features import preflight_private_paths

    dest = Path(directory).resolve()
    root = (ROOT / "outputs").resolve()
    if not dest.is_relative_to(root) or dest == root or dest.exists():
        raise ValueError("Output must be a new private directory under outputs/")
    names = ("inputs.json", "settings-preimage.json", "provenance.json")
    preflight_private_paths([dest / n for n in names], repository_root=ROOT)
    return dest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest-dir", type=Path, required=True)
    parser.add_argument("--settings-json", type=Path, required=True)
    parser.add_argument("--settings-sha256", required=True)
    parser.add_argument("--permutation-seed", type=int, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args()
    if os.environ.get("PYTHONHASHSEED") != "0":
        parser.error("Launch a fresh PYTHONHASHSEED=0 interpreter")
    dest = private_output(args.output_dir)
    raw_settings = args.settings_json.read_bytes()
    if not _sha(args.settings_sha256) or digest(raw_settings) != args.settings_sha256:
        parser.error("Explicit settings file hash mismatch")
    settings = json.loads(raw_settings)
    protocol, manifest, contexts, source_hashes = load_verified_manifest(args.manifest_dir)
    inputs = assemble_inputs(protocol, manifest, contexts,
                             settings=settings, permutation_seed=args.permutation_seed)
    result = {"schema": "hw3-independent-inputs-provenance-v1",
              "inputs_sha256": digest(canonical(inputs)),
              "settings_preimage_sha256": digest(canonical(settings)),
              "settings_file_sha256": digest(raw_settings),
              "source_files_sha256": source_hashes,
              "protocol_hash": protocol["protocol_hash"],
              "permutation_seed": args.permutation_seed,
              "users": len(inputs["users"]), "candidate_rows": len(inputs["users"]) * 50,
              "contains_labels": False, "contains_model_attempts": False,
              "warning": "Historical-input assembly only; not a model or evaluation run"}
    if not args.check_only:
        dest.mkdir(parents=True, exist_ok=False)
        for name, obj in (("inputs.json", inputs), ("settings-preimage.json", settings),
                          ("provenance.json", result)):
            with (dest / name).open("xb") as stream:
                stream.write(canonical(obj))
    # This printed summary must not contain user IDs, prompt text or feature rows.
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
