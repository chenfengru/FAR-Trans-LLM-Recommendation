"""Strictly invented one-user fake-executor rehearsal of the PR #37 record path.

No official bundle is read, no model may be loaded, and no command-line
entrypoint exists. This rehearsal writes private mock receipts and mock-only
CSV, never a Final submission. Production execution needs a separate reviewed,
authorized runner; do NOT substitute a real Executor into this harness.
"""
import hashlib
import json
import os
from pathlib import Path

from final.inference.core import submission_csv
from final.inference.executor import atomic_json
from final.inference.official_saved_projection import (
    check_declared_policy, normalize_attempt,
)

MOCK_METHOD = "synthetic_acceptance_only"


class InertMockExecutor:
    """Explicit non-model implementation of Executor.run's result contract."""
    def __init__(self, mode="accepted"):
        if mode not in {"accepted", "invalid", "no_eos", "timeout", "bad_identity"}:
            raise ValueError("Unknown mock mode")
        self.mode = mode
        self.calls = 0

    def run(self, state_path, identity, snapshot, prompt, timeout):
        self.calls += 1
        if (snapshot != "invented-no-model" or timeout != 1
                or not isinstance(prompt, str) or not prompt):
            raise ValueError("Mock runner contract differs")
        raw = json.dumps([f"C{i:02d}" for i in range(1, 11)])
        if self.mode == "invalid":
            raw = "[invalid"
        timed_out = self.mode == "timeout"
        finish = None if timed_out else ("length" if self.mode == "no_eos" else "stop")
        eos = None if timed_out else self.mode != "no_eos"
        return {
            "state": {
                "identity": "wrong-identity" if self.mode == "bad_identity" else identity,
                "phase": "generating" if timed_out else "finished",
                "raw": raw, "finish_reason": finish, "eos_observed": eos,
                "complete": None if timed_out else (finish == "stop" and eos),
            },
            "status": "timeout" if timed_out else "completed",
            "failure_reason": "invented_timeout" if timed_out else None,
            "termination_confirmed": True,
            "exitcode": -15 if timed_out else 0,
        }


def run_mock_one(prepared, output, executor, policy, *, private_root):
    """Run one invented route only, refusing actual Executor and any real user."""
    if type(executor) is not InertMockExecutor:
        raise ValueError("Only InertMockExecutor is allowed, never a model")
    if (type(prepared) is not dict or type(prepared.get("user_id")) is not str
            or not prepared["user_id"].startswith("SYN_USER_")
            or type(prepared.get("prompt")) is not str
            or not prepared["prompt"]
            or type(prepared.get("candidate_ids")) not in (tuple, list)
            or len(prepared["candidate_ids"]) != 50
            or len(set(prepared["candidate_ids"])) != 50
            or any(type(cid) is not str or not cid.startswith("SYN_ASSET_")
                   for cid in prepared["candidate_ids"])
            or any(cid in prepared["prompt"] for cid in prepared["candidate_ids"])):
        raise ValueError("Invented model-only prompt required")
    check_declared_policy(policy, synthetic_only=True)
    if (policy["status"] != "synthetic_test_only"
            or policy["method_label"] != MOCK_METHOD):
        raise ValueError("Production policy/method prohibited in mock rehearsal")
    private_root = Path(private_root).expanduser().resolve(strict=True)
    target = Path(output).expanduser()
    if (not target.is_absolute() or not target.parent.resolve(strict=True).is_relative_to(private_root)
            or not target.name.endswith("-mock") or target.exists() or target.is_symlink()):
        raise ValueError("Require a new mock-only private run directory")
    target.mkdir(mode=0o700)
    attempt_id = "invented-mock-attempt:0"
    receipt = {
        "schema": "fkn-final-one-user-mock-receipt-v1",
        "synthetic_only": True,
        "mode": executor.mode,
        "status": "starting",
        "attempt_id": attempt_id,
        "mapping_sha256": prepared["mapping_sha256"],
        "prompt_sha256": hashlib.sha256(prepared["prompt"].encode("utf-8")).hexdigest(),
        "model_calls": 0,
        "normalized_record": None,
        "mock_csv_sha256": None,
    }
    old_umask = os.umask(0o077)
    try:
        atomic_json(target / "receipt.json", receipt)
        outcome = executor.run(target / "invented-unused-worker.json", attempt_id,
                               "invented-no-model", prepared["prompt"], 1)
        normalized = normalize_attempt(
            prepared, outcome, policy, attempt_id, synthetic_only=True,
        )
        receipt["normalized_record"] = normalized
        if normalized["final_asset_ids"] is not None:
            payload = submission_csv(
                prepared["user_id"], normalized["final_asset_ids"],
                prepared["candidate_ids"], method=MOCK_METHOD,
            ).encode("utf-8")
            csv_path = target / "mock_only_predictions.csv"
            with csv_path.open("xb") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            receipt["mock_csv_sha256"] = hashlib.sha256(payload).hexdigest()
            receipt["status"] = "mock_served"
        else:
            receipt["status"] = "mock_unserved"
        atomic_json(target / "receipt.json", receipt)
    except BaseException:
        receipt["status"] = "mock_error"
        atomic_json(target / "receipt.json", receipt)
        raise
    finally:
        os.umask(old_umask)
    # Summary contains no user IDs, asset IDs, prompts or raw text.
    return {
        "status": receipt["status"],
        "executor_calls": executor.calls,
        "model_calls": 0,
        "strict_raw_valid": normalized["strict_raw_valid"],
        "native_complete": normalized["native_complete"],
        "method_accepted": normalized["method_accepted"],
        "fallback_used": normalized["fallback_used"],
        "operational_failure": normalized["operational_failure"],
        "prediction_rows": 10 if normalized["final_asset_ids"] is not None else 0,
        "mock_only": True,
    }
