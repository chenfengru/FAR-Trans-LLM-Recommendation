"""Single invented Top50/three-feature user through the existing MLX executor.

No official dataset access, hidden labels, score calculation, model download,
automatic retry or multi-user production serving.
"""
import argparse
import hashlib
import json
from pathlib import Path
import time

from individual.xiayuqi.final_integration.fixture import make_fixture, digest
from .core import fingerprint, submission_csv
from .executor import Executor, atomic_json, utc_now
from .model import SETTINGS
from .smoke import DEFAULT_SNAPSHOT, discover
from .three_feature_adapter import prepare, project


def run(output, snapshot=DEFAULT_SNAPSHOT, timeout=180, executor=None,
        worker=None, discovery=discover, user_index=0):
    if type(user_index) is not int or not 0 <= user_index < 5:
        raise ValueError("Only the five invented fixture users (indices 0..4) are supported")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    receipt_file = output / "receipt.json"
    began = time.monotonic()
    receipt = {"run_id": output.name, "synthetic_only": True, "status": "initializing",
               "started_at": utc_now(), "requested_snapshot": snapshot,
               "attempts": []}
    atomic_json(receipt_file, receipt)
    try:
        root = Path(__file__).resolve().parents[2]
        fixture, _ = make_fixture()  # In-memory Yuqi fixture, fully validated by prepare().
        prepared = prepare(fixture, user_index)
        model_path = str(Path(snapshot).expanduser().resolve())
        config = {"contract": "yuqi-three-feature-synthetic-v1",
                  "snapshot_requested": snapshot, "snapshot_resolved": model_path,
                  "settings": dict(SETTINGS), "timeout_seconds": timeout,
                  "completion_policy": "strict_json_and_eos",
                  "invalid_returned": "synthetic_control_original_ids",
                  "operational_error": "unserved"}
        receipt.update(config=config, config_sha256=fingerprint(config),
                       fixture_input_sha256=prepared["input_sha256"],
                       mapping_sha256=prepared["mapping_sha256"])
        atomic_json(receipt_file, receipt)
        receipt.update(discovery(root, "mlx"))
        record = {"attempt_id": output.name + ":0",
                  "started_at": utc_now(), "user_id": prepared["user_id"],
                  "fixture_input_sha256": prepared["input_sha256"],
                  "mapping_sha256": prepared["mapping_sha256"],
                  "prompt_sha256": hashlib.sha256(prepared["prompt"].encode("utf-8")).hexdigest(),
                  "prompt_hash_recipe": "SHA256(UTF8(prompt))",
                  "config_sha256": receipt["config_sha256"],
                  "status": "starting", "raw": "", "strict_raw_valid": None,
                  "native_complete": None, "method_accepted": None,
                  "fallback_used": False, "operational_failure": None,
                  "final_asset_ids": None, "failure_reason": None}
        receipt["attempts"].append(record)
        atomic_json(receipt_file, receipt)
        executor = executor if executor is not None else Executor()
        kwargs = {"worker": worker} if worker is not None else {}
        try:
            outcome = executor.run(output / "worker_0.json", record["attempt_id"],
                                   model_path, prepared["prompt"], timeout, **kwargs)
        except BaseException as exc:
            record.update(status="error", operational_failure=True,
                          failure_reason=type(exc).__name__ + ": " + str(exc))
            atomic_json(receipt_file, receipt)
            raise
        record.update(outcome["state"])
        record.update({key: value for key, value in outcome.items() if key != "state"})
        if outcome["status"] != "completed":
            reason = outcome["failure_reason"] or "worker_execution_error"
            record.update(status="error", operational_failure=True,
                          failure_reason=reason)
            atomic_json(receipt_file, receipt)
            raise RuntimeError(reason)
        projected = project(prepared, record["raw"], record.get("complete"))
        record.update(projected)
        record["raw_output_valid"] = projected["method_accepted"]
        atomic_json(receipt_file, receipt)
        csv_text = submission_csv(prepared["user_id"], projected["final_asset_ids"],
                                  prepared["user"]["candidate_ids"],
                                  method="synthetic_qwen3_top50_three_features")
        # Data is invented; this checks CSV syntax and original-ID projection only.
        (output / "synthetic_top50_predictions.csv").write_text(csv_text, encoding="utf-8")
        receipt["status"] = "completed"
    except BaseException as exc:
        receipt.update(status="error", error=type(exc).__name__ + ": " + str(exc))
        raise
    finally:
        receipt["elapsed_seconds"] = time.monotonic() - began
        atomic_json(receipt_file, receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=DEFAULT_SNAPSHOT)
    parser.add_argument("--timeout-seconds", type=float, default=180)
    args = parser.parse_args()
    output = Path(__file__).resolve().parent / "outputs" / (str(time.time_ns()) + "-top50-mlx")
    try:
        receipt = run(output, snapshot=args.model, timeout=args.timeout_seconds)
        record = receipt["attempts"][0]
        print(json.dumps({"run_status": receipt["status"],
                          "method_accepted": record["method_accepted"],
                          "strict_raw_valid": record["strict_raw_valid"],
                          "native_complete": record["native_complete"],
                          "fallback_used": record["fallback_used"],
                          "exitcode": record["exitcode"],
                          "generated_tokens": record.get("generated_tokens"),
                          "output": str(output)}, indent=2))
    finally:
        if output.exists():
            print("receipt:", output / "receipt.json")


if __name__ == "__main__":
    main()
