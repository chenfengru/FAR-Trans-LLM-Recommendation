"""Export only verified official C01..C50 mappings into private local storage.

No model calls, label/truth access, response parsing, prediction generation,
network, or policy authorization. Aligns exactly with Yuqi's proposed
fkn-final-model-mappings-v1 saved-acceptance schema.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path

from individual.xiayuqi.final_integration.fixture import canonical, digest, strict_load
from .official_input_adapter import (
    INVENTORY_SHA256, VerifiedOfficialInputs,
    load_verified_bundle, prepare_user,
)

SCHEMA = "fkn-final-model-mappings-v1"
POLICY = "candidate_position_C01_C50-v1"
PRIVATE_ROOT = Path.home() / "Private" / "FAR-Trans-Final"


def build_mapping_document(bundle, manifest):
    """Build an immutable-schema model-ID view without mutating original inputs."""
    if not isinstance(bundle, VerifiedOfficialInputs):
        raise ValueError("Only validated official bundles are accepted")
    if (len(bundle.users) != 500 or len(bundle.entries) != 500
            or len(bundle.controls) != 500
            or manifest.get("schema") != "fkn-final-original-asset-features-v1"
            or manifest.get("users") != list(bundle.entries)):
        raise ValueError("Verified manifest routes differ")
    routes = []
    for i, user_id in enumerate(bundle.users):
        prepared = prepare_user(bundle, i)
        ids = bundle.entries[i]["candidate_ids"]
        forward = [{"asset_id": asset_id, "alias": f"C{j:02d}"}
                   for j, asset_id in enumerate(ids, 1)]
        inverse = {pair["alias"]: pair["asset_id"] for pair in forward}
        if (prepared["user_id"] != user_id
                or prepared["mapping_sha256"] != digest(forward)
                or prepared["inverse"] != inverse
                or tuple(prepared["aliases"]) != tuple(inverse)
                or len(forward) != 50 or len(inverse) != 50):
            raise ValueError("Prepared alias mapping differs from sealed route")
        routes.append({"user_id": user_id, "forward": forward, "inverse": inverse,
                       "mapping_sha256": digest(forward)})
    ordered = [{"user_id": route["user_id"], "mapping_sha256": route["mapping_sha256"]}
               for route in routes]
    return {
        "schema": SCHEMA,
        "input_inventory_sha256": bundle.inventory_sha256,
        "input_manifest_sha256": digest(manifest),
        "policy": POLICY,
        "users": routes,
        "ordered_mappings_sha256": digest(ordered),
    }


def build_from_verified_directory(bundle_dir):
    """Use Yuqi's complete input validator before any mapping construction."""
    bundle = load_verified_bundle(bundle_dir, INVENTORY_SHA256)
    path = Path(bundle_dir).resolve(strict=True) / "manifest.json"
    manifest = strict_load(path.read_bytes())
    return build_mapping_document(bundle, manifest)


def save_private(document, target, private_root=PRIVATE_ROOT):
    """Write once in the user's private directory, outside the Git checkout."""
    private_root = Path(private_root).expanduser().resolve(strict=True)
    target = Path(target).expanduser()
    if (not target.is_absolute() or target.name != "official-model-mappings-v1.json"
            or not target.parent.resolve(strict=True).is_relative_to(private_root)):
        raise ValueError("Mapping output must be a private non-repository location")
    if target.exists() or target.is_symlink():
        raise FileExistsError("Refuse to replace an existing mapping output")
    payload = canonical(document)
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        try:
            target.unlink()
        except OSError:
            pass
        raise
    return {
        "schema": SCHEMA,
        "users": len(document["users"]),
        "input_inventory_sha256": document["input_inventory_sha256"],
        "input_manifest_sha256": document["input_manifest_sha256"],
        "ordered_mappings_sha256": document["ordered_mappings_sha256"],
        "mappings_canonical_sha256": digest(document),
        "mappings_file_sha256": hashlib.sha256(payload).hexdigest(),
        "output_file_created": True,
        "model_calls": 0,
        "prediction_rows_written": 0,
        "policy_status": "mapping_only_no_serving_authorization",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle-dir", required=True)
    parser.add_argument("--output-file", required=True)
    args = parser.parse_args()
    try:
        doc = build_from_verified_directory(args.bundle_dir)
        result = save_private(doc, args.output_file)
    except (OSError, ValueError, TypeError, KeyError, IndexError) as err:
        parser.exit(2, f"Mapping export refused ({type(err).__name__}); no private records printed.\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
