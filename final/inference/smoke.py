"""Generated synthetic fixtures only; never reads user datasets or labels."""
import argparse
from dataclasses import asdict, replace
import importlib.metadata
import hashlib
import json
from pathlib import Path
import platform
import random
import subprocess
import time

from .core import Request, build_prompt, fingerprint, select, submission_csv
from .model import SETTINGS
from .executor import Executor, atomic_json, utc_now
from hw2.inference.output_validation import parse_ranking

DEFAULT_SNAPSHOT = "~/.cache/huggingface/hub/models--Qwen--Qwen3-4B/snapshots/1cfa9a7208912126459214e8b04321603b3df60c"


def fixture():
    ids = tuple(f"SYN{i:03d}" for i in range(15))
    rows = tuple(dict(candidate_id=cid, as_of="2026-10-31", affinity=(i % 5)/4,
                      popularity=(15-i)/15) for i, cid in enumerate(ids))
    return Request("SYN_USER_001", ids, rows, tuple(reversed(ids)), "2026-11-01").validate()


def permute(request, seed=17):
    indices = list(range(len(request.candidate_ids)))
    random.Random(seed).shuffle(indices)
    return replace(request, candidate_ids=tuple(request.candidate_ids[i] for i in indices),
                   feature_rows=tuple(request.feature_rows[i] for i in indices)).validate()


def discover(root, backend):
    return dict(python=platform.python_version(), platform=platform.platform(),
        packages={p: importlib.metadata.version(p) for p in
                  ("mlx", "mlx-lm", "transformers", "tokenizers", "numpy")}
                 if backend == "mlx" else {},
        git_commit=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root,
                                          text=True, timeout=5).strip(),
        git_status=subprocess.check_output(["git", "status", "--porcelain"], cwd=root,
                                          text=True, timeout=5),
        source_sha256={str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in
                      list(Path(__file__).parent.glob("*.py")) +
                      [root / "hw2/inference/output_validation.py",
                       root / "hw2/inference/format_recovery.py"]})


def run(output, backend="fixture", snapshot=DEFAULT_SNAPSHOT, timeout=180,
        diagnostic=False, executor=None, worker=None, discovery=discover):
    """Persist identity before discovery/spawn; operational failures never select fallback."""
    root = Path(__file__).resolve().parents[2]
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    receipt_path = output / "receipt.json"
    receipt = dict(run_id=output.name, started_at=utc_now(), status="initializing",
                   requested_snapshot=snapshot, attempts=[])
    atomic_json(receipt_path, receipt)
    began = time.monotonic()
    executor = executor or Executor()
    try:
        resolved = str(Path(snapshot).expanduser().resolve())
        config = dict(backend=backend, settings=dict(SETTINGS), diagnostic=diagnostic,
                      timeout_seconds=timeout, permutation_seed=17, synthetic_only=True,
                      contract="proposed-v1", requested_snapshot=snapshot,
                      resolved_snapshot=resolved)
        receipt.update(config=config, config_sha256=fingerprint(config))
        atomic_json(receipt_path, receipt)
        receipt.update(discovery(root, backend))
        requests = [fixture()]
        if diagnostic:
            requests.append(permute(requests[0]))
        for index, request in enumerate(requests):
            prompt = build_prompt(request)
            record = dict(attempt_id=f"{output.name}:{index}", started_at=utc_now(),
                input_sha256=fingerprint(asdict(request)), prompt_sha256=fingerprint(prompt),
                config_sha256=receipt["config_sha256"], requested_snapshot=snapshot,
                resolved_snapshot=resolved, raw="", complete=None, finish_reason=None,
                eos_observed=None, generated_tokens=None, runtime_seconds=None,
                elapsed_seconds=None, raw_output_valid=None,
                fallback_attempted=False, fallback_used=False, failure_reason=None,
                repaired=False, status="starting", strict_raw_valid=None,
                native_complete=None, method_accepted=None,
                operational_failure=None)
            receipt["attempts"].append(record)
            atomic_json(receipt_path, receipt)
            if backend == "mlx":
                kwargs = dict(worker=worker) if worker is not None else {}
                attempt_began = time.monotonic()
                try:
                    outcome = executor.run(output / f"worker_{index}.json", record["attempt_id"],
                                           resolved, prompt, timeout, **kwargs)
                except BaseException as exc:
                    record.update(status="error", elapsed_seconds=time.monotonic()-attempt_began,
                                  operational_failure=True,
                                  failure_reason=type(exc).__name__ + ": " + str(exc))
                    raise
                record.update(outcome["state"])
                record.update({k: v for k, v in outcome.items() if k != "state"})
                atomic_json(receipt_path, receipt)
                if outcome["status"] != "completed":
                    record["operational_failure"] = True
                    atomic_json(receipt_path, receipt)
                    raise RuntimeError(outcome["failure_reason"])
            else:
                record.update(raw=json.dumps(list(request.candidate_ids[:10])), complete=True,
                              runtime_seconds=0, elapsed_seconds=0, finish_reason="fixture",
                              status="completed", termination_confirmed=True)
            try:
                parse_ranking(record["raw"], request.candidate_ids)
                strict_raw_valid = True
            except ValueError:
                strict_raw_valid = False
            ranking, valid, reason = select(request, record["raw"], record["complete"])
            record.update(ranking=ranking, strict_raw_valid=strict_raw_valid,
                          native_complete=record["complete"], method_accepted=valid,
                          operational_failure=False, raw_output_valid=valid,
                          fallback_attempted=not valid, fallback_used=not valid,
                          invalid_reason=reason)
            atomic_json(receipt_path, receipt)
            method = "synthetic_qwen3_mlx" if backend == "mlx" else "synthetic_fixture"
            (output / f"synthetic_predictions_{index}.csv").write_text(
                submission_csv(request.user_id, ranking, request.candidate_ids, method))
        if diagnostic:
            a, b = receipt["attempts"]
            receipt["diagnostic"] = dict(
                top10_overlap=len(set(a["ranking"]) & set(b["ranking"])),
                identical_order=a["ranking"] == b["ranking"],
                interpretation="One controlled permutation is descriptive only; no evidence of robustness or feature use.")
        receipt["status"] = "completed"
    except BaseException as exc:
        receipt.update(status="error", error=type(exc).__name__ + ": " + str(exc))
        raise
    finally:
        receipt["total_runtime_seconds"] = time.monotonic()-began
        atomic_json(receipt_path, receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=DEFAULT_SNAPSHOT)
    parser.add_argument("--backend", choices=("fixture", "mlx"), default="fixture")
    parser.add_argument("--diagnostic", action="store_true")
    parser.add_argument("--timeout-seconds", type=float, default=180)
    args = parser.parse_args()
    output = Path(__file__).parent / "outputs" / (str(time.time_ns()) + "-" + args.backend)
    try:
        run(output, args.backend, args.model, args.timeout_seconds, args.diagnostic)
    finally:
        print(output)


if __name__ == "__main__":
    main()
