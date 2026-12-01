"""Input-only, model-free bridge for verified official Final original-asset bundles.

Never substitutes synthetic fixtures, reads labels, runs a model, or creates
submissions. Alias policy and method label are proposals pending joint freeze.
"""
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path

from hw2.inference.format_recovery import clarify
from hw2.inference.output_validation import parse_ranking
from individual.xiayuqi.final_integration import official_inputs
from individual.xiayuqi.final_integration.fixture import digest, strict_load

INVENTORY_SHA256 = "d55e7efd0901b93b3853eacbd46dfc8b7e70ebdc54fd02f4fdd131cc094a755d"
METHOD_PROPOSED = "qwen3_4b_mlx_three_feature_top50"
EXPECTED_FIELDS = {"candidate_id", "prior_asset_buys", "category_affinity", "normalized_popularity"}


@dataclass(frozen=True)
class VerifiedOfficialInputs:
    """Created by load_verified_bundle after the full input-only validator."""
    inventory_sha256: str
    users: tuple
    entries: tuple
    controls: tuple
    cutoff_exclusive: str
    validation: dict


def load_verified_bundle(bundle_dir, inventory_sha256=INVENTORY_SHA256):
    """Fail closed on a different inventory; verify all seven files before use."""
    if inventory_sha256 != INVENTORY_SHA256:
        raise ValueError("Unreviewed official input inventory pin")
    folder = Path(bundle_dir).resolve(strict=True)
    report = official_inputs.validate_bundle(folder, inventory_sha256)
    if (report.get("inventory_complete") is not True
            or report.get("users") != 500 or report.get("feature_rows") != 25000
            or report.get("control_orders") != 500
            or report.get("aliases_generated") != 0):
        raise ValueError("Official input validation summary differs")
    protocol = strict_load((folder / "input-protocol.json").read_bytes())
    manifest = strict_load((folder / "manifest.json").read_bytes())
    controls = tuple(strict_load(line) for line in
                     (folder / "control.jsonl").read_bytes().splitlines() if line.strip())
    users = tuple(protocol["users"])
    entries = tuple(manifest["users"])
    if (protocol["schema"] != "fkn-final-original-asset-inputs-v1"
            or protocol["alias_status"] != "pending_not_assigned"
            or protocol["cutoff_exclusive"] != "2021-09-01"
            or len(users) != 500 or len(entries) != 500 or len(controls) != 500
            or [entry["user_id"] for entry in entries] != list(users)
            or [item["user_id"] for item in controls] != list(users)):
        raise ValueError("Official input routes/schema differ")
    return VerifiedOfficialInputs(inventory_sha256, users, entries, controls,
                                  protocol["cutoff_exclusive"], report)


def prepare_user(bundle, user_index):
    """Create a three-feature, alias-only prompt for one verified official user.

    Mapping recipe: SHA256(Yuqi canonical JSON+LF of candidate-order pairs
    [{asset_id,alias}, ...]), where candidate at zero-based i gets C{i+1:02d}.
    Full original IDs and fallback are *never* included in the model prompt.
    """
    if not isinstance(bundle, VerifiedOfficialInputs):
        raise ValueError("Require verified official input bundle")
    if type(user_index) is not int or not 0 <= user_index < len(bundle.users):
        raise ValueError("Official user index outside verified cohort")
    entry, control = bundle.entries[user_index], bundle.controls[user_index]
    user_id = bundle.users[user_index]
    ids = entry["candidate_ids"]
    rows = entry["feature_rows"]
    if (entry["user_id"] != user_id or control["user_id"] != user_id
            or len(ids) != len(set(ids)) or len(ids) != 50 or len(rows) != 50
            or len(control["control_order"]) != 50
            or set(control["control_order"]) != set(ids)
            or control["control_top10"] != control["control_order"][:10]):
        raise ValueError("Official candidate/Control contract differs")
    for cid, row in zip(ids, rows):
        if set(row) != EXPECTED_FIELDS or row["candidate_id"] != cid:
            raise ValueError("Official feature row mismatch")

    aliases = tuple(f"C{i:02d}" for i in range(1, 51))
    pairs = [{"asset_id": cid, "alias": alias} for cid, alias in zip(ids, aliases)]
    inverse = dict(zip(aliases, ids))
    presented = [dict(row, candidate_id=alias) for row, alias in zip(rows, aliases)]
    payload = json.dumps({"rows": presented,
                          "cutoff_exclusive": bundle.cutoff_exclusive},
                         ensure_ascii=False, sort_keys=True,
                         separators=(",", ":"), allow_nan=False)
    prompt = clarify(
        "Rank the provided C01..C50 financial-asset candidate aliases using only "
        "their three historical numerical features. Return exactly ten distinct "
        "aliases as a JSON string array.\n" + payload
    )
    return {"user_id": user_id, "prompt": prompt, "aliases": aliases,
            "inverse": inverse, "candidate_ids": tuple(ids),
            "control_top10": tuple(control["control_top10"]),
            "mapping_sha256": digest(pairs),
            "mapping_recipe": "SHA256(Yuqi-canonical-UTF8-json-sorted-keys-compact-plus-LF)",
            "inventory_sha256": bundle.inventory_sha256,
            "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
            "method_proposed": METHOD_PROPOSED}


def project(prepared, raw, native_complete, operational_failure=None):
    """Strict ten-alias projection. Operational errors are never served.

    Completed-but-invalid and no-EOS responses use *original-space* Control,
    never an alias projection. No repair, retry, scoring or model calls.
    """
    if operational_failure is not None:
        return {"strict_raw_valid": None, "native_complete": native_complete,
                "method_accepted": False, "operational_failure": str(operational_failure),
                "fallback_used": False, "final_asset_ids": None,
                "failure_reason": str(operational_failure)}
    try:
        aliases = parse_ranking(raw, prepared["aliases"])
        strict_valid, parse_error = True, None
    except ValueError as exc:
        aliases, strict_valid, parse_error = None, False, str(exc)
    accepted = strict_valid and native_complete is True
    originals = ([prepared["inverse"][alias] for alias in aliases] if accepted
                 else list(prepared["control_top10"]))
    if (len(originals) != 10 or len(set(originals)) != 10
            or not set(originals).issubset(prepared["candidate_ids"])):
        raise ValueError("Projected output outside official candidate pool")
    return {"strict_raw_valid": strict_valid, "native_complete": native_complete,
            "method_accepted": accepted, "operational_failure": False,
            "fallback_used": not accepted, "final_asset_ids": originals,
            "failure_reason": parse_error if parse_error else
                              (None if accepted else "native_completion_not_accepted")}
