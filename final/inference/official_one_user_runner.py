"""Owner-authorized official A0 single-user API; public CLI remains preflight-only.

Explicit owner A0 single/500 authorization is source-pinned separately from
Yuqi's policy confirmation. The live API is available only with the correct
authorization reference and immutable policy/model inventory byte pins.
The public CLI is still preflight-only; batch execution uses
final.inference.official_a0_batch as a separate explicit entrypoint.

The core accepts already-provided Executor results so invented-only regression
tests can verify private journaling, original-ID projection, and Yuqi PR37's
independent per-record check without ever loading MLX or real user records.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import time

from final.inference.core import submission_csv
from final.inference.executor import Executor, atomic_json, utc_now
from final.inference.official_input_adapter import (
    INVENTORY_SHA256, METHOD_PROPOSED, load_verified_bundle, prepare_user,
)
from final.inference.official_saved_projection import (
    check_declared_policy, normalize_attempt,
)
from individual.xiayuqi.final_integration import saved_acceptance as independent
from individual.xiayuqi.final_integration.fixture import strict_load, digest

# The project owner explicitly authorized A0 one-user and 500-user execution
# in their 2026-12-01 chat instruction. This is OWNER authorization only;
# Yuqi independently confirmed POLICY, not this source/launch authorization.
# Never treat a jointly_confirmed policy JSON alone as permission to launch.
REVIEWED_RUN_AUTHORIZATION_REF = "owner-chat-explicit-a0-one-and-500-2026-12-01"
REVIEWED_POLICY_FILE_SHA256 = (
    "25636db10df1c872a3e498227615cb1458046837cda00e4eaf959e62459c5d48"
)
REVIEWED_SNAPSHOT_FILE_MANIFEST_SHA256 = (
    "2e921b0be46c31ba600a76bab4b2a2a030289019d2a8943de6ce4de0b2dcc678"
)

PINNED_MAPPING_FILE_SHA256 = (
    "6f28c1feb3c00df4e8d9a70fdae6aef7350007a3f194d6bfea972e8cfb0499e6"
)
PRIVATE_ROOT = Path.home() / "Private" / "FAR-Trans-Final"


def require_real_approval(*, authorization_reference, policy_file_sha256,
                          snapshot_manifest_sha256):
    """No amount of CLI flags or a forged 'jointly_confirmed' JSON unlocks this."""
    pins = (REVIEWED_RUN_AUTHORIZATION_REF, REVIEWED_POLICY_FILE_SHA256,
            REVIEWED_SNAPSHOT_FILE_MANIFEST_SHA256)
    if any(type(pin) is not str or not pin.strip() for pin in pins):
        raise PermissionError("Official model launch is NOT authorized in this code revision")
    if (authorization_reference != REVIEWED_RUN_AUTHORIZATION_REF
            or policy_file_sha256 != REVIEWED_POLICY_FILE_SHA256
            or snapshot_manifest_sha256 != REVIEWED_SNAPSHOT_FILE_MANIFEST_SHA256):
        raise PermissionError("Official model launch pins do not match reviewed authorization")
    if len(policy_file_sha256) != 64 or len(snapshot_manifest_sha256) != 64:
        raise PermissionError("Reviewed SHA-256 pins malformed")


def read_verified_model_view(bundle_dir, mappings_path, user_index=0):
    """Validate both independently sealed official inputs and mapping document."""
    if type(user_index) is not int or not 0 <= user_index < 500:
        raise ValueError("User index outside frozen Final cohort")
    bundle = load_verified_bundle(bundle_dir, INVENTORY_SHA256)
    folder = Path(bundle_dir).resolve(strict=True)
    raw = Path(mappings_path).resolve(strict=True).read_bytes()
    if hashlib.sha256(raw).hexdigest() != PINNED_MAPPING_FILE_SHA256:
        raise ValueError("Private mapping file-byte seal mismatch")
    protocol = strict_load((folder / "input-protocol.json").read_bytes())
    contexts = [strict_load(line) for line in
                (folder / "contexts.jsonl").read_bytes().splitlines() if line.strip()]
    manifest = strict_load((folder / "manifest.json").read_bytes())
    controls = [strict_load(line) for line in
                (folder / "control.jsonl").read_bytes().splitlines() if line.strip()]
    document = independent.pack_inputs(protocol, contexts, manifest, controls,
                                        INVENTORY_SHA256, synthetic_only=False)
    independent.check_inputs(document)
    mappings = strict_load(raw)
    index = independent.check_mappings(document, mappings)
    prepared = prepare_user(bundle, user_index)
    saved_mapping = index[prepared["user_id"]]
    if (saved_mapping["mapping_sha256"] != prepared["mapping_sha256"]
            or saved_mapping["inverse"] != prepared["inverse"]
            or mappings["input_manifest_sha256"] != digest(manifest)):
        raise ValueError("Read-only Executor route differs from independent mapping")
    return prepared, saved_mapping, bundle.validation


def _private_output_dir(output_dir, *, private_root):
    root = Path(private_root).expanduser().resolve(strict=True)
    destination = Path(output_dir).expanduser()
    if (not destination.is_absolute()
            or not destination.name.startswith("official-one-")
            or destination.parent.resolve(strict=True).is_relative_to(root) is False
            or destination.exists() or destination.is_symlink()):
        raise ValueError("Require fresh private official-one-* output directory")
    return destination


def record_one_native_outcome(prepared, saved_mapping, outcome, policy, output_dir,
                              attempt_id, *, private_root=PRIVATE_ROOT,
                              synthetic_test_only=False):
    """Project and persist one already-finished native result, never generate.

    The normalized receipt contains private raw model text and original user/ISINs.
    It must stay private and must NEVER be pasted to GitHub. This one-user file is
    NOT a valid complete Final submission and is not a PR37 500-user acceptance.
    """
    if synthetic_test_only is not True:
        raise PermissionError("Real saved-output writing awaits reviewed execution approval")
    check_declared_policy(policy, synthetic_only=True)
    if (synthetic_test_only is True
            and (policy["status"] != "synthetic_test_only"
                 or not prepared["user_id"].startswith("SYN_USER_")
                 or any(not asset.startswith("SYN_ASSET_")
                        for asset in prepared["candidate_ids"]))):
        raise ValueError("Mock-only storage requires invented inputs and policy")
    if (policy["method_label"] != "synthetic_acceptance_only"
            or saved_mapping.get("user_id") != prepared["user_id"]
            or saved_mapping.get("mapping_sha256") != prepared["mapping_sha256"]):
        raise ValueError("Saved route mapping/policy mismatch")
    output_dir = _private_output_dir(output_dir, private_root=private_root)
    record = normalize_attempt(prepared, outcome, policy, attempt_id,
                               synthetic_only=True)
    # Independent PR37 verification on a complete normalized one-user record:
    frozen = {"user_id": prepared["user_id"], "candidate_ids": list(prepared["candidate_ids"])}
    control = {"user_id": prepared["user_id"],
               "control_top10": list(prepared["control_top10"])}
    independent.check_record(record, frozen, saved_mapping, control, policy)
    began = time.monotonic()
    old_umask = os.umask(0o077)
    try:
        output_dir.mkdir(mode=0o700)
        receipt = {
            "schema": "fkn-final-one-user-saved-native-receipt-v1",
            "status": "recording", "synthetic_only": True,
            "model_calls": 0, "started_at": utc_now(),
            "inventory_sha256": INVENTORY_SHA256,
            "mapping_sha256": record["mapping_sha256"],
            "prompt_sha256": prepared.get("prompt_sha256"),
            "policy_fingerprint": independent.fingerprint(policy),
            "native_status": outcome["status"],
            "attempt": record,
        }
        atomic_json(output_dir / "receipt.json", receipt)
        csv_hash = None
        if record["final_asset_ids"] is not None:
            csv_bytes = submission_csv(
                prepared["user_id"], record["final_asset_ids"],
                prepared["candidate_ids"], method=policy["method_label"],
            ).encode("utf-8")
            with (output_dir / "mock_only_predictions.csv").open("xb") as stream:
                stream.write(csv_bytes)
                stream.flush()
                os.fsync(stream.fileno())
            csv_hash = hashlib.sha256(csv_bytes).hexdigest()
        receipt.update(status="mock_served" if csv_hash else "mock_unserved",
                       mock_csv_sha256=csv_hash,
                       elapsed_seconds=time.monotonic()-began)
        atomic_json(output_dir / "receipt.json", receipt)
    finally:
        os.umask(old_umask)
    return {
        "status": receipt["status"],
        "mock_only": True,
        "model_calls": 0,
        "method_accepted": record["method_accepted"],
        "fallback_used": record["fallback_used"],
        "operational_failure": record["operational_failure"],
        "prediction_rows": 10 if csv_hash else 0,
        "record_checked_by_independent_pr37": True,
    }


def launch_one_real(*, bundle_dir, mappings_path, policy_path, output_dir,
                    snapshot, snapshot_manifest_sha256, authorization_reference,
                    model_inventory_path=None, user_index=0, timeout_seconds=180):
    """Live native wiring is implemented, but the default approval gate is shut.

    A reviewed source patch must supply a distinct real-execution approval
    reference and exact policy/model inventory file-byte pins. The PR37 *policy*
    confirmation is NOT a live-execution authorization. No --execute CLI exists.
    """
    require_real_approval(
        authorization_reference=authorization_reference,
        policy_file_sha256=REVIEWED_POLICY_FILE_SHA256,
        snapshot_manifest_sha256=snapshot_manifest_sha256,
    )
    from .official_a0_live import execute_pinned_one
    return execute_pinned_one(
        bundle_dir=bundle_dir,
        mappings_path=mappings_path,
        policy_path=policy_path,
        output_dir=output_dir,
        snapshot=snapshot,
        model_inventory_path=model_inventory_path,
        authorization_reference=authorization_reference,
        user_index=user_index, timeout_seconds=timeout_seconds,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle-dir", required=True)
    parser.add_argument("--mappings", required=True)
    parser.add_argument("--user-index", type=int, default=0)
    args = parser.parse_args()
    try:
        prepared, mapping, validation = read_verified_model_view(
            args.bundle_dir, args.mappings, args.user_index,
        )
    except (OSError, ValueError, TypeError, KeyError, IndexError):
        parser.exit(2, "Read-only official one-user preflight refused; private fields withheld.\n")
    print(json.dumps({
        "result": "PASS", "input_only": True, "validated_users": validation["users"],
        "user_index": args.user_index, "mapping_sha256": mapping["mapping_sha256"],
        "prompt_sha256": prepared["prompt_sha256"],
        "method_label_proposed": METHOD_PROPOSED,
        "real_execution_authorized": False, "model_calls": 0,
        "prediction_rows_written": 0,
    }, indent=2))


if __name__ == "__main__":
    main()
