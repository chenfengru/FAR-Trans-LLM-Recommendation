"""Owner-authorized, source-auditable A0 single-user MLX path.

The owner specifically authorized the A0 one-user and 500-user run; Yuqi's
policy approval is separate, not a claim of her live-code sign-off.
No executable CLI here; use official_a0_batch for the explicitly invoked run.
This module never scores or reads future labels. One user, one attempt, no retry.
"""
import hashlib
import json
import math
import os
from pathlib import Path
import time

from final.inference.core import submission_csv
from final.inference.executor import Executor, atomic_json, utc_now
from final.inference.model import SETTINGS
from final.inference.official_input_adapter import (
    INVENTORY_SHA256, METHOD_PROPOSED,
)
from final.inference.official_one_user_runner import (
    PINNED_MAPPING_FILE_SHA256, PRIVATE_ROOT, _private_output_dir,
    read_verified_model_view, require_real_approval,
)
from final.inference.official_saved_projection import (
    check_declared_policy, normalize_attempt,
)
from individual.xiayuqi.final_integration.fixture import canonical, strict_load
from individual.xiayuqi.final_integration import saved_acceptance as independent

# Independently observed local file-byte pins. None of these authorize a run.
PINNED_MODEL_INVENTORY_SHA256 = (
    "2e921b0be46c31ba600a76bab4b2a2a030289019d2a8943de6ce4de0b2dcc678"
)
PINNED_POLICY_FILE_SHA256 = (
    "25636db10df1c872a3e498227615cb1458046837cda00e4eaf959e62459c5d48"
)
PINNED_POLICY_CONFIRMATION = (
    "https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/"
    "pull/37#issuecomment-7316864768"
)
PINNED_SNAPSHOT_REVISION = "1cfa9a7208912126459214e8b04321603b3df60c"


def file_sha256(path):
    sha = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            sha.update(chunk)
    return sha.hexdigest()


def verify_snapshot_bytes(snapshot, inventory_path):
    """Read and verify every pinned model/tokenizer byte before launching."""
    inventory_path = Path(inventory_path).expanduser().resolve(strict=True)
    if file_sha256(inventory_path) != PINNED_MODEL_INVENTORY_SHA256:
        raise ValueError("Local model inventory file-byte seal differs")
    inventory = strict_load(inventory_path.read_bytes())
    snapshot = Path(snapshot).expanduser().resolve(strict=True)
    if (inventory.get("schema") != "final-model-file-inventory-v1"
            or inventory.get("snapshot_revision") != PINNED_SNAPSHOT_REVISION
            or snapshot.name != PINNED_SNAPSHOT_REVISION
            or type(inventory.get("files")) is not list
            or len(inventory["files"]) != 9):
        raise ValueError("Model inventory revision/layout mismatch")
    model_cache = (snapshot.parent.parent / "blobs").resolve(strict=True)
    shared_cache = (Path.home() / ".cache/huggingface/hub/blobs").resolve(strict=True)
    trusted = (snapshot, model_cache, shared_cache)
    names = []
    total = 0
    for row in inventory["files"]:
        if (type(row) is not dict or set(row) != {"path", "size_bytes", "sha256"}
                or type(row["path"]) is not str
                or type(row["size_bytes"]) is not int or row["size_bytes"] < 0
                or type(row["sha256"]) is not str or len(row["sha256"]) != 64):
            raise ValueError("Model inventory entry schema differs")
        relative = Path(row["path"])
        if (relative.is_absolute() or ".." in relative.parts
                or row["path"] != relative.as_posix()
                or not relative.parts):
            raise ValueError("Unsafe model inventory path")
        path = snapshot / relative
        if not path.is_file():
            raise ValueError("Model inventory file missing")
        target = path.resolve(strict=True)
        if not any(target.is_relative_to(root) for root in trusted):
            raise ValueError("Unexpected model symlink target")
        before = target.stat()
        digest = file_sha256(target)
        after = target.stat()
        identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns)
        if (identity(before) != identity(after)
                or path.resolve(strict=True) != target
                or after.st_size != row["size_bytes"]
                or digest != row["sha256"]):
            raise ValueError("Model file-byte inventory mismatch")
        names.append(row["path"])
        total += after.st_size
    if (len(set(names)) != 9 or "tokenizer.json" not in names
            or "config.json" not in names
            or sum(name.endswith(".safetensors") for name in names) != 3
            or total != 8060896617):
        raise ValueError("Model inventory structural/total-byte mismatch")
    return {"file_count": len(names), "total_bytes": total,
            "snapshot_revision": inventory["snapshot_revision"],
            "inventory_file_sha256": PINNED_MODEL_INVENTORY_SHA256}


def save_native_outcome_once(folder, outcome):
    """Persist exact native Executor result before parsing/policy projection.

    Private JSON is canonical, create-only and fsynced. Nothing is uploaded.
    The worker's own partial state sidecar is kept separately.
    """
    path = Path(folder) / "native_outcome.json"
    raw = canonical(outcome)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return hashlib.sha256(raw).hexdigest()


def checked_policy_file(path):
    path = Path(path).expanduser().resolve(strict=True)
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PINNED_POLICY_FILE_SHA256:
        raise ValueError("Official A0 policy bytes changed")
    policy = strict_load(raw)
    check_declared_policy(policy, synthetic_only=False)
    independent.check_policy(policy, synthetic_only=False)
    if (policy["status"] != "jointly_confirmed"
            or policy["confirmation_reference"] != PINNED_POLICY_CONFIRMATION
            or policy["method_label"] != METHOD_PROPOSED
            or policy["require_eos"] is not True
            or policy["invalid_returned"] != "control_top10"
            or policy["incomplete_returned"] != "control_top10"
            or policy["operational_failure"] != "unserved"
            or policy["recovery"] != "single_attempt_no_retry"):
        raise ValueError("A0 serving contract differs from explicit agreement")
    return policy


def source_byte_pins():
    """Record actual execution source bytes; this is not a cleanliness claim."""
    root = Path(__file__).resolve().parents[2]
    paths = (
        "final/inference/official_a0_live.py",
        "final/inference/official_one_user_runner.py",
        "final/inference/official_input_adapter.py",
        "final/inference/official_saved_projection.py",
        "final/inference/executor.py",
        "final/inference/model.py",
        "final/inference/core.py",
        "hw2/inference/output_validation.py",
        "hw2/inference/format_recovery.py",
        "individual/xiayuqi/final_integration/saved_acceptance.py",
    )
    return {path: file_sha256(root / path) for path in paths}


def execute_pinned_one(*, bundle_dir, mappings_path, policy_path, output_dir,
                       snapshot, model_inventory_path, authorization_reference,
                       user_index=0, timeout_seconds=180):
    """One approved real user only; never automatically batch or retry.

    The policy confirmation reference is NOT execution authorization.
    The separate live gate is checked before any official file is opened.
    Native worker snapshots/normalized records contain private raw text and
    original IDs: keep all outputs under owner-only local private storage.
    """
    from final.inference import official_one_user_runner as gate
    gate.require_real_approval(
        authorization_reference=authorization_reference,
        policy_file_sha256=gate.REVIEWED_POLICY_FILE_SHA256,
        snapshot_manifest_sha256=gate.REVIEWED_SNAPSHOT_FILE_MANIFEST_SHA256,
    )
    if type(user_index) is not int or user_index != 0:
        raise PermissionError("Only user-index 0 may be reviewed for a first real A0 run")
    if type(timeout_seconds) not in (int, float) or not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
        raise ValueError("Timeout must be finite and positive")
    if (gate.REVIEWED_POLICY_FILE_SHA256 != PINNED_POLICY_FILE_SHA256
            or gate.REVIEWED_SNAPSHOT_FILE_MANIFEST_SHA256 != PINNED_MODEL_INVENTORY_SHA256):
        raise PermissionError("Execution pins differ from verified A0 files")
    destination = _private_output_dir(output_dir, private_root=PRIVATE_ROOT)
    policy = checked_policy_file(policy_path)
    checked_model = verify_snapshot_bytes(snapshot, model_inventory_path)
    prepared, mapping, validated = read_verified_model_view(
        bundle_dir, mappings_path, user_index
    )
    if (prepared["inventory_sha256"] != INVENTORY_SHA256
            or mapping["mapping_sha256"] != prepared["mapping_sha256"]):
        raise ValueError("Official user model-view binding differs")
    mapping_document = strict_load(Path(mappings_path).resolve(strict=True).read_bytes())
    manifest_sha = mapping_document["input_manifest_sha256"]
    source_pins = source_byte_pins()
    model_runtime = {
        "requested_snapshot_revision": checked_model["snapshot_revision"],
        "verified_file_count": checked_model["file_count"],
        "verified_total_bytes": checked_model["total_bytes"],
        "verified_inventory_file_sha256": checked_model["inventory_file_sha256"],
        "requested_settings": dict(SETTINGS),
        "runtime_worker_report": "pending",
    }
    config = {
        "schema": "fkn-final-saved-run-config-v1",
        "input_inventory_sha256": INVENTORY_SHA256,
        "input_manifest_sha256": manifest_sha,
        "mappings_sha256": independent.fingerprint(mapping_document),
        "policy_sha256": independent.fingerprint(policy),
        "model_runtime": model_runtime,
        "source_sha256": source_pins,
    }
    # Structural binding can be checked without truth, scoring or model.
    independent.check_config(
        {"input_inventory_sha256": INVENTORY_SHA256,
         "input_manifest_sha256": manifest_sha},
        mapping_document, policy, config,
    )
    attempt_id = destination.name + ":A0:user-index-0"
    old_umask = os.umask(0o077)
    beginning = time.monotonic()
    try:
        destination.mkdir(mode=0o700)
        receipt_path = destination / "receipt.json"
        receipt = {
            "schema": "fkn-a0-one-user-native-receipt-v1",
            "stage": "reserved", "user_index": 0, "started_at": utc_now(),
            "authorization_reference": authorization_reference,
            "policy_file_sha256": PINNED_POLICY_FILE_SHA256,
            "model_inventory_file_sha256": PINNED_MODEL_INVENTORY_SHA256,
            "mapping_file_sha256": PINNED_MAPPING_FILE_SHA256,
            "prompt_sha256": prepared["prompt_sha256"],
            "attempt_id": attempt_id,
            "run_config": config,
            "native_status": None,
            "normalized_attempt": None,
            "csv_file_sha256": None,
        }
        atomic_json(receipt_path, receipt)
        executor = Executor()
        try:
            outcome = executor.run(
                destination / "worker_state.json", attempt_id, str(snapshot),
                prepared["prompt"], timeout_seconds
            )
        except BaseException as error:
            # No invented completion or rerun. Preserve a failed terminal record.
            outcome = {
                "status": "error", "termination_confirmed": False,
                "failure_reason": "parent_supervision_exception_" + type(error).__name__,
                "exitcode": None,
                "state": {"raw": None, "finish_reason": None,
                          "eos_observed": None, "complete": None},
            }
        # Preserve native termination, errors, timings, model provenance and
        # raw/partial worker output *before* any parsing/independent check.
        # Never turn a projection rejection into a second inference attempt.
        native_hash = save_native_outcome_once(destination, outcome)
        worker_state_path = destination / "worker_state.json"
        receipt.update(
            stage="native_sealed",
            native_outcome_file_sha256=native_hash,
            worker_state_file_sha256=(
                file_sha256(worker_state_path)
                if worker_state_path.is_file() else None
            ),
            native_status=outcome.get("status"),
            native_failure_reason=outcome.get("failure_reason"),
            termination_confirmed=outcome.get("termination_confirmed"),
            worker_exitcode=outcome.get("exitcode"),
            worker_termination_actions=outcome.get("termination_actions", []),
        )
        atomic_json(receipt_path, receipt)
        try:
            record = normalize_attempt(
                prepared, outcome, policy, attempt_id, synthetic_only=False
            )
            frozen = {"user_id": prepared["user_id"],
                      "candidate_ids": list(prepared["candidate_ids"])}
            control = {"user_id": prepared["user_id"],
                       "control_top10": list(prepared["control_top10"])}
            independent.check_record(record, frozen, mapping, control, policy)
            # A frozen run-config must not silently change after a model response.
            # Observed child metadata and rendered-token bindings are attempt evidence.
            receipt.update(
                child_model_provenance=outcome["state"].get("model"),
                child_rendered_token_ids_sha256=outcome["state"].get(
                    "rendered_token_ids_sha256"),
                stage="normalized", finished_at=utc_now(),
                elapsed_wall_seconds=time.monotonic()-beginning,
                native_status=outcome["status"],
                termination_confirmed=outcome["termination_confirmed"],
                normalized_attempt=record,
                worker_exitcode=outcome.get("exitcode"),
                worker_termination_actions=outcome.get("termination_actions", []),
            )
            atomic_json(receipt_path, receipt)
            if record["final_asset_ids"] is not None:
                csv_bytes = submission_csv(
                    prepared["user_id"], record["final_asset_ids"],
                    prepared["candidate_ids"], policy["method_label"]
                ).encode("utf-8")
                csv_path = destination / "a0_one_user_predictions.csv"
                with csv_path.open("xb") as stream:
                    stream.write(csv_bytes)
                    stream.flush()
                    os.fsync(stream.fileno())
                receipt["csv_file_sha256"] = hashlib.sha256(csv_bytes).hexdigest()
                receipt["stage"] = "one_user_served"
            else:
                receipt["stage"] = "one_user_unserved_stop_dispatch"
            atomic_json(receipt_path, receipt)
            # No raw output, original user/asset IDs or private paths printed.
            return {"stage": receipt["stage"], "user_index": 0,
                    "worker_attempts": 1,
                    "native_status": outcome["status"],
                    "method_accepted": record["method_accepted"],
                    "fallback_used": record["fallback_used"],
                    "operational_failure": record["operational_failure"],
                    "prediction_rows": 10 if record["final_asset_ids"] is not None else 0,
                    "receipt_present": True, "scoring_performed": False,
                    "full_500_submission": False,
                    "policy_file_sha256": PINNED_POLICY_FILE_SHA256,
                    "model_inventory_file_sha256": PINNED_MODEL_INVENTORY_SHA256}
        except BaseException as exc:
            receipt.update(
                stage="failed_closed_after_native",
                failure_type=type(exc).__name__,
                finished_at=utc_now(),
                elapsed_wall_seconds=time.monotonic()-beginning,
                complete_submission=False,
            )
            try:
                atomic_json(receipt_path, receipt)
            except BaseException:
                # Preserve the original projection/publication exception.
                pass
            raise
    finally:
        os.umask(old_umask)
