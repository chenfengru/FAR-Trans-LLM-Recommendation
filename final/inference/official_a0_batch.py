"""One-pass official Final A0 500-user executor, with first user as the gate.

Invocation is explicit and local only. The owner's dated instruction authorizes
A0 one-user and 500-user runs, but does not imply Yuqi source review or model
quality. No labels or scoring; original IDs/raw responses never leave private
storage. No retry/resume, no filling missing users, stop on operational failure.
One new process loads the model for each user; capture wall time accurately.
"""
import argparse
import csv
import hashlib
import io
import json
import math
import os
from pathlib import Path
import time

from final.inference.core import submission_csv
from final.inference.executor import Executor, atomic_json, utc_now
from final.inference.model import SETTINGS
from final.inference.official_a0_live import (
    PINNED_MODEL_INVENTORY_SHA256, PINNED_POLICY_FILE_SHA256,
    checked_policy_file, verify_snapshot_bytes, source_byte_pins,
)
from final.inference.official_input_adapter import (
    INVENTORY_SHA256, METHOD_PROPOSED, load_verified_bundle, prepare_user,
)
from final.inference.official_one_user_runner import (
    PINNED_MAPPING_FILE_SHA256, PRIVATE_ROOT, require_real_approval,
)
from final.inference.official_saved_projection import normalize_attempt
from individual.xiayuqi.final_integration import saved_acceptance as independent
from individual.xiayuqi.final_integration.fixture import canonical, strict_load

# This is explicit owner approval, not a Yuqi review/approval claim.
OWNER_APPROVAL_REFERENCE = "owner-chat-explicit-a0-one-and-500-2026-12-01"
MODEL_REVISION = "1cfa9a7208912126459214e8b04321603b3df60c"


def sha_file(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(4 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def load_a0_inputs(bundle_dir, mappings_path):
    """Validate official input bundle, independent PR37 document and mappings."""
    bundle = load_verified_bundle(bundle_dir, INVENTORY_SHA256)
    folder = Path(bundle_dir).expanduser().resolve(strict=True)
    mapping_path = Path(mappings_path).expanduser().resolve(strict=True)
    raw = mapping_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PINNED_MAPPING_FILE_SHA256:
        raise ValueError("Private A0 mapping file-byte pin differs")
    protocol = strict_load((folder / "input-protocol.json").read_bytes())
    manifest = strict_load((folder / "manifest.json").read_bytes())
    contexts = [strict_load(line) for line in
                (folder / "contexts.jsonl").read_bytes().splitlines() if line.strip()]
    controls = [strict_load(line) for line in
                (folder / "control.jsonl").read_bytes().splitlines() if line.strip()]
    inputs = independent.pack_inputs(protocol, contexts, manifest, controls,
                                    INVENTORY_SHA256, synthetic_only=False)
    frozen = independent.check_inputs(inputs)
    mappings = strict_load(raw)
    mapping_index = independent.check_mappings(inputs, mappings)
    if len(frozen) != 500 or len(mapping_index) != 500:
        raise ValueError("Official A0 set is not 500 users")
    return bundle, inputs, mappings, frozen, mapping_index, {
        row["user_id"]: row for row in controls
    }


def prepared_matches(prepared, mapping):
    if (prepared["mapping_sha256"] != mapping["mapping_sha256"]
            or prepared["inverse"] != mapping["inverse"]
            or prepared["method_proposed"] != METHOD_PROPOSED):
        raise ValueError("A0 prepared model prompt/mapping differs")


def private_new_run_root(target):
    """No repository writes, no symlink-to-outside, no overwrites/restarts."""
    root = PRIVATE_ROOT.expanduser().resolve(strict=True)
    target = Path(target).expanduser()
    if (not target.is_absolute() or not target.name.startswith("a0-official-")
            or target.parent.resolve(strict=True).is_relative_to(root) is False
            or target.exists() or target.is_symlink()):
        raise ValueError("Require fresh owner-private a0-official-* run folder")
    return target


def save_canonical_new(path, value):
    raw = canonical(value)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    return hashlib.sha256(raw).hexdigest()


def safe_summary(index, record, elapsed):
    return {
        "user_index": index,
        "status": record["status"],
        "method_accepted": record["method_accepted"],
        "fallback_used": record["fallback_used"],
        "operational_failure": record["operational_failure"],
        "served": record["final_asset_ids"] is not None,
        "seconds": round(elapsed, 3),
    }


def run_frozen_a0(*, bundle_dir, mappings_path, policy_path,
                  snapshot, model_inventory_path, output_dir,
                  authorization_reference=OWNER_APPROVAL_REFERENCE,
                  timeout_seconds=180, max_users=500):
    """Run exactly one attempt per planned user and halt at any operational failure.

    A max_users=1 invocation is intentionally a distinct diagnostic run and
    cannot later be resumed/filled as though it were the 500-user final.
    The full 500-user mode performs user-index 0 first and continues only on
    a verified served outcome with no operational failure.
    """
    require_real_approval(
        authorization_reference=authorization_reference,
        policy_file_sha256=PINNED_POLICY_FILE_SHA256,
        snapshot_manifest_sha256=PINNED_MODEL_INVENTORY_SHA256,
    )
    if type(max_users) is not int or max_users not in (1, 500):
        raise ValueError("Only 1-user diagnostic or full 500-user run supported")
    if type(timeout_seconds) not in (int, float) or not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
        raise ValueError("Timeout must be finite positive seconds")
    dest = private_new_run_root(output_dir)
    # Check once, before dispatch, without opening truth/evaluation data.
    policy = checked_policy_file(policy_path)
    inventory_summary = verify_snapshot_bytes(snapshot, model_inventory_path)
    if Path(snapshot).expanduser().resolve(strict=True).name != MODEL_REVISION:
        raise ValueError("Model revision mismatch")
    bundle, input_document, mappings, frozen, mapping_index, controls = load_a0_inputs(
        bundle_dir, mappings_path)
    sources = source_byte_pins()
    sources["final/inference/official_a0_batch.py"] = sha_file(__file__)
    config = {
        "schema": "fkn-final-saved-run-config-v1",
        "input_inventory_sha256": INVENTORY_SHA256,
        "input_manifest_sha256": input_document["input_manifest_sha256"],
        "mappings_sha256": independent.fingerprint(mappings),
        "policy_sha256": independent.fingerprint(policy),
        "model_runtime": {
            "requested_revision": inventory_summary["snapshot_revision"],
            "pinned_inventory_file_sha256": inventory_summary["inventory_file_sha256"],
            "verified_file_count": inventory_summary["file_count"],
            "verified_total_bytes": inventory_summary["total_bytes"],
            "requested_settings": dict(SETTINGS),
            "execution": "new_supervised_spawn_per_user_no_retry",
            "runtime_worker_reports": "private per-user native outcome",
        },
        "source_sha256": sources,
    }
    independent.check_policy(policy, synthetic_only=False)
    independent.check_config(input_document, mappings, policy, config)
    previews = [prepare_user(bundle, i) for i in range(max_users)]
    for prep in previews:
        prepared_matches(prep, mapping_index[prep["user_id"]])

    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    old_umask = os.umask(0o077)
    began = time.monotonic()
    try:
        dest.mkdir(mode=0o700)
        config_sha = save_canonical_new(dest / "run-config.json", config)
        ledger_path = dest / "ledger.json"
        ledger = {
            "schema": "fkn-final-a0-private-ledger-v1",
            "phase": "preflight_complete",
            "target_users": max_users,
            "terminal_records": 0,
            "last_user_index": None,
            "config_file_sha256": config_sha,
            "started_at": utc_now(),
            "finished_at": None,
            "total_elapsed_seconds": None,
            "no_auto_retry": True,
        }
        atomic_json(ledger_path, ledger)
        records = []
        csv_buffer = io.StringIO(newline="")
        writer = csv.writer(csv_buffer)
        writer.writerow(["method", "user_id", "rank", "ISIN"])
        executor = Executor()
        for i, prepared in enumerate(previews):
            user_dir = dest / f"user-{i:03d}"
            user_dir.mkdir(mode=0o700)
            identity = f"{dest.name}:A0:index-{i:03d}"
            ledger.update(phase="attempt_in_progress", last_user_index=i)
            atomic_json(ledger_path, ledger)
            attempt_receipt_path = user_dir / "receipt.json"
            receipt = {
                "schema": "fkn-a0-one-user-native-receipt-v1",
                "status": "reserved", "index": i,
                "attempt_id": identity, "began_at": utc_now(),
                "mapping_sha256": prepared["mapping_sha256"],
                "prompt_sha256": prepared["prompt_sha256"],
                "run_config_sha256": independent.fingerprint(config),
                "native_outcome_file_sha256": None,
                "record": None,
            }
            atomic_json(attempt_receipt_path, receipt)
            user_began = time.monotonic()
            try:
                outcome = executor.run(
                    user_dir / "worker_state.json", identity,
                    str(Path(snapshot).expanduser().resolve(strict=True)),
                    prepared["prompt"], timeout_seconds
                )
                native_path = user_dir / "native_outcome.json"
                native_hash = save_canonical_new(native_path, outcome)
                receipt["native_outcome_file_sha256"] = native_hash
                receipt["native_status"] = outcome["status"]
                receipt["termination_confirmed"] = outcome["termination_confirmed"]
                record = normalize_attempt(
                    prepared, outcome, policy, identity, synthetic_only=False,
                )
                independent.check_record(record, frozen[prepared["user_id"]],
                                         mapping_index[prepared["user_id"]],
                                         controls[prepared["user_id"]], policy)
                receipt["record"] = record
                receipt["finished_at"] = utc_now()
                receipt["elapsed_seconds"] = time.monotonic() - user_began
                receipt["status"] = (
                    "served" if record["final_asset_ids"] is not None else "unserved"
                )
                atomic_json(attempt_receipt_path, receipt)
                records.append(record)
                ledger.update(
                    terminal_records=len(records),
                    phase="attempt_terminal",
                )
                atomic_json(ledger_path, ledger)
                if record["operational_failure"] or record["final_asset_ids"] is None:
                    ledger["phase"] = "stopped_unserved"
                    atomic_json(ledger_path, ledger)
                    print(json.dumps({
                        **safe_summary(i, record, time.monotonic()-user_began),
                        "stop_dispatch": True,
                        "complete_submission": False,
                    }), flush=True)
                    break
                # No CSV persisted until the full-run independent audit.
                for rank, asset in enumerate(record["final_asset_ids"], 1):
                    writer.writerow([policy["method_label"], prepared["user_id"], rank, asset])
                print(json.dumps(safe_summary(i, record, time.monotonic()-user_began)),
                      flush=True)
            except BaseException as exc:
                # Never silently regenerate or retry an ambiguous user outcome.
                receipt["status"] = "failed_closed"
                receipt["failure_type"] = type(exc).__name__
                receipt["finished_at"] = utc_now()
                atomic_json(attempt_receipt_path, receipt)
                ledger.update(phase="stopped_exception", last_user_index=i,
                              last_exception_type=type(exc).__name__)
                atomic_json(ledger_path, ledger)
                raise
        finished_all = len(records) == max_users and all(
            r["final_asset_ids"] is not None and not r["operational_failure"]
            for r in records)
        ledger["finished_at"] = utc_now()
        ledger["total_elapsed_seconds"] = time.monotonic() - began
        if finished_all and max_users == 500:
            # Distinguish completion of model attempts from final independent
            # acceptance and publication. Never redraw users after a failure.
            ledger.update(phase="final_acceptance_in_progress",
                          terminal_records=len(records), independent_complete=False)
            atomic_json(ledger_path, ledger)
            final_stage = "independent_acceptance"
            try:
                attempts = {
                    "schema": "fkn-final-saved-attempts-v1",
                    "input_inventory_sha256": INVENTORY_SHA256,
                    "input_manifest_sha256": input_document["input_manifest_sha256"],
                    "mappings_sha256": independent.fingerprint(mappings),
                    "policy_sha256": independent.fingerprint(policy),
                    "run_config_sha256": independent.fingerprint(config),
                    "records": records,
                }
                csv_text = csv_buffer.getvalue()
                result = independent.validate_saved(input_document, mappings, policy,
                                                    config, attempts, csv_text)
                if (not result["complete_submission"]
                        or result["users_accounted_for"] != 500
                        or result["prediction_rows"] != 5000):
                    raise ValueError("Independent 500-user acceptance refused")
                final_stage = "attempts_publication"
                attempts_sha = save_canonical_new(dest / "attempts.json", attempts)
                csv_bytes = csv_text.encode("utf-8")
                final_stage = "predictions_publication"
                fd = os.open(dest / "predictions.csv",
                             os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                with os.fdopen(fd, "wb") as f:
                    f.write(csv_bytes)
                    f.flush()
                    os.fsync(f.fileno())
                final_stage = "ledger_finalization"
                ledger.update(phase="full_submission_ready",
                              attempts_sha256=attempts_sha,
                              predictions_sha256=hashlib.sha256(csv_bytes).hexdigest(),
                              independent_complete=True)
                atomic_json(ledger_path, ledger)
                return {
                    "phase": ledger["phase"], "users_served": 500,
                    "prediction_rows": 5000, "complete_submission": True,
                    "accepted_users": result["accepted_users"],
                    "fallback_users": result["fallback_users"],
                    "unserved_users": 0,
                    "model_worker_attempts": 500,
                    "source_and_policy_pinned": True,
                    "attempts_file_sha256": attempts_sha,
                    "predictions_file_sha256": ledger["predictions_sha256"],
                    "recommendation_metrics_computed": False,
                }
            except BaseException as exc:
                # 500 native receipts are immutable evidence. A postrun
                # rejection must never look like unfinished generation.
                # Any partial publication stays quarantined in the private
                # directory, not a valid complete submission.
                ledger.update(
                    phase="final_audit_or_publication_failed",
                    final_failure_stage=final_stage,
                    last_exception_type=type(exc).__name__,
                    independent_complete=False,
                    finished_at=utc_now(),
                    total_elapsed_seconds=time.monotonic()-began,
                    attempts_file_present=(dest / "attempts.json").exists(),
                    predictions_file_present=(dest / "predictions.csv").exists(),
                )
                try:
                    atomic_json(ledger_path, ledger)
                except BaseException:
                    # The original validation/I-O error must not be masked
                    # if the filesystem also refuses to write the ledger.
                    pass
                raise
        ledger["phase"] = (
            "one_user_diagnostic_complete" if finished_all else "stopped_incomplete"
        )
        atomic_json(ledger_path, ledger)
        return {
            "phase": ledger["phase"],
            "users_accounted_for": len(records),
            "complete_submission": False,
            "prediction_rows_written": 0,
            "unserved_users": sum(r["final_asset_ids"] is None for r in records),
            "model_worker_attempts": len(records),
            "recommendation_metrics_computed": False,
        }
    finally:
        os.umask(old_umask)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle-dir", required=True)
    parser.add_argument("--mappings", required=True)
    parser.add_argument("--policy", required=True)
    parser.add_argument("--snapshot", required=True)
    parser.add_argument("--model-inventory", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--max-users", type=int, choices=(1, 500), default=500)
    parser.add_argument("--timeout-seconds", type=int, default=180)
    parser.add_argument("--approval-reference", default=OWNER_APPROVAL_REFERENCE)
    args = parser.parse_args()
    try:
        result = run_frozen_a0(
            bundle_dir=args.bundle_dir,
            mappings_path=args.mappings,
            policy_path=args.policy,
            snapshot=args.snapshot,
            model_inventory_path=args.model_inventory,
            output_dir=args.output_dir,
            authorization_reference=args.approval_reference,
            timeout_seconds=args.timeout_seconds,
            max_users=args.max_users,
        )
    except (OSError, ValueError, RuntimeError, PermissionError, TypeError, KeyError, IndexError) as error:
        parser.exit(2, "A0 run refused or stopped (" + type(error).__name__ +
                    "); private details withheld. Inspect private ledger/receipt.\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
