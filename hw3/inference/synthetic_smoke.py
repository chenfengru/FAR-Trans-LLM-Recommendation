"""Strictly scoped real-MLX *synthetic* paired smoke for draft PR #21.

This is a development integration probe, NOT the approved FAR-Trans experiment.
Default: offline check-only. Real generation requires TWO explicit CLI opt-ins,
one synthetic user and exactly fifty synthetic asset IDs, and a fresh private run.

No data generation, labels, truth, metrics, or automatic retries.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from hw3.inference import paired_runner as runner
from hw3.inference import check_only
from hw3.inference.paired_worker import deny_labels
from hw3.handoff.normalized_inputs import canonical, digest

SYN_USER = "SYN-USER-MLX-SMOKE-001"
SYN_ASSETS = [f"SYN-ASSET-{i:03d}" for i in range(1, 51)]
APPROVAL = "I_APPROVE_TWO_SYNTHETIC_MLX_ATTEMPTS"


def verify_synthetic_scope(inputs: dict, provenance: dict) -> None:
    """Reject any real cohort, real identifier, alternate-sized or impure fixture."""
    if type(inputs) is not dict or type(provenance) is not dict:
        raise ValueError("Expected pinned synthetic input and provenance objects")
    protocol = inputs.get("protocol")
    rows = inputs.get("users")
    if (type(protocol) is not dict or type(rows) is not list or len(rows) != 1
            or protocol.get("users") != [SYN_USER]
            or rows[0].get("user_id") != SYN_USER):
        raise ValueError("Synthetic smoke requires exactly one fixed invented user")
    if (rows[0].get("candidate_ids") != SYN_ASSETS
            or protocol.get("eligible_assets") != sorted(SYN_ASSETS)
            or protocol.get("candidate_count") != 50
            or protocol.get("k") != 10
            or protocol.get("exclude_seen") is not False):
        raise ValueError("Synthetic smoke requires the exact fixed 50-asset universe/order")
    arms = rows[0].get("arms")
    if (type(arms) is not dict or set(arms) != {"A0", "A1"}
            or any(type(arms[arm]) is not dict
                   or arms[arm].get("candidate_ids") != SYN_ASSETS
                   for arm in ("A0", "A1"))):
        raise ValueError("Synthetic smoke requires exactly the same candidate pool in A0/A1")
    if (provenance.get("schema") != "hw3-independent-inputs-provenance-v1"
            or provenance.get("users") != 1
            or provenance.get("candidate_rows") != 50
            or provenance.get("contains_labels") is not False
            or provenance.get("contains_model_attempts") is not False):
        raise ValueError("Synthetic smoke provenance must contain no labels or native attempts")


def verify_two_bundles(bundles: list[dict]) -> None:
    if (type(bundles) is not list or len(bundles) != 2
            or [(b.get("user_id"), b.get("arm")) for b in bundles]
               != [(SYN_USER, "A0"), (SYN_USER, "A1")]):
        raise ValueError("Refuse any plan other than one synthetic A0/A1 pair")
    if any(b.get("candidate_ids") != SYN_ASSETS for b in bundles):
        raise ValueError("Bundle contains a non-synthetic asset or changed candidate order")


def check_scope(args) -> tuple[dict, dict, list[dict], dict]:
    """Read the explicitly pinned file bytes before model/tokenizer preflight."""
    inputs = runner.pinned_document(args.inputs, args.inputs_sha256)
    provenance = runner.pinned_document(args.input_provenance, args.input_provenance_sha256)
    verify_synthetic_scope(inputs, provenance)
    config, contract, bundles, plan = runner.preflight(args)
    verify_two_bundles(bundles)
    # Include the smoke wrapper's exact bytes in the hash-bound run contract and
    # worker source recheck; do not alter the PR #21 runner or frozen HW2 files.
    contract["source_sha256"]["hw3/inference/synthetic_smoke.py"] = check_only.sha_file(Path(__file__))
    contract["synthetic_smoke_scope"] = dict(
        schema="hw3-one-user-two-arm-synthetic-smoke-v1",
        synthetic_user=SYN_USER,
        synthetic_assets_sha256=digest(canonical(SYN_ASSETS)),
        routes=["A0", "A1"], user_count=1, candidate_count=50,
        purpose="diagnostic-mlx-integration-only-not-evaluation",
        raw_validity_policy="PR18-proposal-not-frozen",
    )
    return config, contract, bundles, plan


def summarize_private_native(path: Path) -> dict:
    """Public output only aggregate operational categories; do not echo raw text."""
    from hw3.inference.attempt_journal import loads
    document = loads((path / "attempts-native.json").read_bytes())
    records = document["records"]
    if type(records) is not list or len(records) != 2:
        raise ValueError("Incomplete two-attempt smoke, do not summarize as PASS")
    statuses = {}
    for r in records:
        key = r["status"]
        statuses[key] = statuses.get(key, 0) + 1
    return {
        "smoke_mode": "synthetic-real-mlx-two-attempts",
        "attempts_recorded": len(records),
        "statuses": statuses,
        "native_complete_count": sum(r["native_complete"] is True for r in records),
        "proposed_raw_valid_count": sum(r["raw_valid"] is True for r in records),
        "control_fallback_count": sum(r["fallback"] == "deterministic_control" for r in records),
        "native_sha256": check_only.sha_file(path / "attempts-native.json"),
        "normalized_sha256": check_only.sha_file(path / "attempts-normalized.json"),
        "not_an_evaluation": True,
        "native_status_mapping_not_frozen": True,
    }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("inputs", "settings-preimage", "input-provenance"):
        parser.add_argument("--" + name, type=Path, required=True)
        parser.add_argument("--" + name + "-sha256", required=True)
    parser.add_argument("--model-dir", type=Path, required=True)
    parser.add_argument("--run-dir", type=Path)
    parser.add_argument("--execute-synthetic-pair", action="store_true")
    parser.add_argument("--acknowledge", help="Required literal confirmation for two real MLX generations")
    args = parser.parse_args(argv)
    try:
        # PR #21's guard is normally installed by paired_runner.main().
        # Install it explicitly because this wrapper calls preflight/execute directly.
        sys.addaudithook(deny_labels)
        if args.execute_synthetic_pair:
            if args.acknowledge != APPROVAL or args.run_dir is None:
                raise ValueError("Synthetic two-attempt execution requires explicit approval and a new private run-dir")
        elif args.acknowledge is not None or args.run_dir is not None:
            raise ValueError("Check-only cannot create a run directory or accept execution approval")
        config, contract, bundles, plan = check_scope(args)
        if not args.execute_synthetic_pair:
            print(json.dumps({
                "mode": "synthetic-check-only",
                "synthetic_users": 1, "arms": ["A0", "A1"],
                "generation_calls": 0, "model_loaded": False,
                "contract_sha256": digest(canonical(contract)),
                "source_wrapper_sha256": check_only.sha_file(Path(__file__)),
                "token_plan": {key: value for key, value in plan.items()
                               if key not in {"ordered_private_render_digest"}},
                "no_labels_or_metrics": True,
            }, sort_keys=True))
            return
        dest = runner.private_run_path(args.run_dir, resume=False)
        runner.execute(dest, config, contract, bundles, args.model_dir)
        print(json.dumps(summarize_private_native(dest), sort_keys=True))
    except (OSError, EOFError, ValueError, TypeError, KeyError, AttributeError, ImportError,
            runner.WorkerFailure, runner.ProducerStillAlive):
        # Protect synthetic/raw outputs and real local machine/model paths.
        parser.exit(2, "Synthetic smoke refused/stopped; inspect private evidence. No automatic retry.\n")


if __name__ == "__main__":
    main()
