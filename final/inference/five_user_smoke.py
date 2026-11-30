"""Five invented Yuqi Top50 users via the tested one-user MLX pipeline.

No official dataset/label reads, no automatic retry, no hidden scoring.
Writes one immutable per-user receipt and a conservative batch manifest.
"""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import time

from individual.xiayuqi.final_integration.fixture import make_fixture, digest
from .executor import Executor, atomic_json, utc_now
from .smoke import DEFAULT_SNAPSHOT
from .three_feature_smoke import run as run_one


def _validate_csv(raw, expected_user, eligible):
    rows = list(csv.DictReader(io.StringIO(raw)))
    if len(rows) != 10 or not rows:
        raise ValueError("Expected exactly 10 prediction rows per user")
    if set(rows[0]) != {"method", "user_id", "rank", "ISIN"}:
        raise ValueError("Unexpected submission columns")
    if (any(row["user_id"] != expected_user for row in rows)
            or [row["rank"] for row in rows] != [str(i) for i in range(1, 11)]
            or any(row["method"] != "synthetic_qwen3_top50_three_features" for row in rows)):
        raise ValueError("Submission user, rank, or method mismatch")
    ids = [row["ISIN"] for row in rows]
    if len(set(ids)) != 10 or not set(ids).issubset(set(eligible)):
        raise ValueError("Out-of-pool/duplicate original IDs")
    return rows


def run(output, snapshot=DEFAULT_SNAPSHOT, timeout=180, executor=None,
        run_one_user=run_one):
    """Stop dispatching on first operational error; never retry or hide partials.

    A completed invalid model response may be assigned the *fixture-only*
    Control Top10 by run_one. It is counted as fallback, never LLM acceptance.
    """
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    receipt_file = output / "batch_receipt.json"
    began = time.monotonic()
    fixture, _ = make_fixture()  # Yuqi's invented 5 × Top50 fixture only
    users = fixture["users"]
    if len(users) != 5:
        raise ValueError("Expected exactly five invented users")
    batch = {"status": "initializing", "synthetic_only": True, "user_count_expected": 5,
             "started_at": utc_now(), "fixture_input_sha256": digest(fixture),
             "requested_snapshot": snapshot, "timeout_per_user_seconds": timeout,
             "execution_policy": "single_pass_no_retry_stop_on_operational_error",
             "users": [], "completed_users": 0, "accepted_users": 0,
             "fallback_users": 0, "failure": None}
    atomic_json(receipt_file, batch)
    executor = executor if executor is not None else Executor()
    csv_rows = []
    try:
        for i, user in enumerate(users):
            user_dir = output / f"user_{i:02d}"
            entry = {"user_index": i, "user_id": user["user_id"],
                     "directory": user_dir.name, "status": "starting",
                     "method_accepted": None, "fallback_used": None,
                     "termination_confirmed": None, "failure_reason": None}
            batch["users"].append(entry)
            atomic_json(receipt_file, batch)
            try:
                result = run_one_user(user_dir, snapshot=snapshot, timeout=timeout,
                                      executor=executor, user_index=i)
                attempt = result["attempts"][0]
                if result["status"] != "completed" or attempt.get("status") != "completed":
                    raise RuntimeError("single_user_run_not_completed")
                if attempt.get("operational_failure") is not False:
                    raise RuntimeError("single_user_operational_failure")
                prediction_path = user_dir / "synthetic_top50_predictions.csv"
                data = prediction_path.read_text(encoding="utf-8")
                parsed = _validate_csv(data, user["user_id"], user["candidate_ids"])
                entry.update(status="completed", method_accepted=attempt["method_accepted"],
                             fallback_used=attempt["fallback_used"],
                             termination_confirmed=attempt.get("termination_confirmed"),
                             csv_sha256=hashlib.sha256(data.encode("utf-8")).hexdigest(),
                             receipt_sha256=hashlib.sha256(
                                 (user_dir / "receipt.json").read_bytes()).hexdigest(),
                             generated_tokens=attempt.get("generated_tokens"),
                             elapsed_seconds=attempt.get("elapsed_seconds"))
                if entry["termination_confirmed"] is not True:
                    raise RuntimeError("worker_termination_unconfirmed")
                batch["completed_users"] += 1
                batch["accepted_users"] += int(attempt["method_accepted"] is True)
                batch["fallback_users"] += int(attempt["fallback_used"] is True)
                csv_rows.extend(parsed)
                atomic_json(receipt_file, batch)
            except BaseException as exc:
                entry.update(status="error", failure_reason=type(exc).__name__ + ": " + str(exc))
                batch.update(status="partial_failed", failure=entry["failure_reason"])
                atomic_json(receipt_file, batch)
                raise
        if len(csv_rows) != 50 or len({r["user_id"] for r in csv_rows}) != 5:
            raise RuntimeError("Five-user coverage incomplete")
        combined = io.StringIO(newline="")
        writer = csv.DictWriter(combined, fieldnames=["method", "user_id", "rank", "ISIN"])
        writer.writeheader()
        writer.writerows(csv_rows)
        encoded = combined.getvalue().encode("utf-8")
        combined_path = output / "synthetic_five_user_predictions.csv"
        with combined_path.open("xb") as stream:
            stream.write(encoded)
        batch.update(status="completed", combined_csv_sha256=hashlib.sha256(encoded).hexdigest(),
                     prediction_rows=len(csv_rows))
    except BaseException:
        if batch["status"] != "partial_failed":
            batch.update(status="partial_failed", failure="batch_validation_error")
        raise
    finally:
        batch["elapsed_seconds"] = time.monotonic() - began
        atomic_json(receipt_file, batch)
    return batch


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=DEFAULT_SNAPSHOT)
    parser.add_argument("--timeout-seconds", type=float, default=180)
    args = parser.parse_args()
    output = Path(__file__).parent / "outputs" / (str(time.time_ns()) + "-five-top50-mlx")
    try:
        result = run(output, snapshot=args.model, timeout=args.timeout_seconds)
        print(json.dumps({"status": result["status"],
                          "completed_users": result["completed_users"],
                          "accepted_users": result["accepted_users"],
                          "fallback_users": result["fallback_users"],
                          "prediction_rows": result.get("prediction_rows"),
                          "output": str(output)}, indent=2))
    finally:
        if output.exists():
            print("batch_receipt:", output / "batch_receipt.json")


if __name__ == "__main__":
    main()
