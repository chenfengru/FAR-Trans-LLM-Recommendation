"""Generated synthetic fixtures only; never reads user datasets or labels."""
import argparse
from dataclasses import asdict, replace
import importlib.metadata
import json
from pathlib import Path
import platform
import random
import subprocess
import time

from .core import Request, build_prompt, fingerprint, select, submission_csv
from .model import Model, SETTINGS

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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=DEFAULT_SNAPSHOT)
    parser.add_argument("--backend", choices=("fixture", "mlx"), default="fixture")
    parser.add_argument("--diagnostic", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    output = root / "final/inference/outputs" / (str(time.time_ns()) + "-" + args.backend)
    output.mkdir(parents=True, exist_ok=False)
    config = dict(backend=args.backend, settings=SETTINGS, diagnostic=args.diagnostic,
                  permutation_seed=17, synthetic_only=True, contract="proposed-v1")
    receipt = dict(config=config, config_sha256=fingerprint(config),
        python=platform.python_version(), platform=platform.platform(),
        packages={p: importlib.metadata.version(p) for p in ("mlx", "mlx-lm", "transformers")}
                 if args.backend == "mlx" else {},
        git_commit=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip(),
        git_status=subprocess.check_output(["git", "status", "--porcelain"], cwd=root, text=True),
        source_sha256={p.name: fingerprint(p.read_text()) for p in Path(__file__).parent.glob("*.py")},
        attempts=[])
    began = time.perf_counter()
    try:
        model = Model(args.model) if args.backend == "mlx" else None
        receipt["model"] = model.provenance if model else {"backend": "fixture", "model_loaded": False}
        requests = [fixture()]
        if args.diagnostic:
            requests.append(permute(requests[0]))
        for index, request in enumerate(requests):
            prompt = build_prompt(request)
            result = model.generate(prompt) if model else dict(
                raw=json.dumps(list(request.candidate_ids[:10])), complete=True,
                runtime_seconds=0, finish_reason="fixture")
            ranking, valid, reason = select(request, result["raw"], result["complete"])
            record = dict(input=asdict(request), input_sha256=fingerprint(asdict(request)),
                          prompt_sha256=fingerprint(prompt), **result, ranking=ranking,
                          raw_output_valid=valid, fallback_used=not valid, invalid_reason=reason,
                          repaired=False)
            receipt["attempts"].append(record)
            method = "synthetic_qwen3_mlx" if model else "synthetic_fixture"
            (output / f"synthetic_predictions_{index}.csv").write_text(
                submission_csv(request.user_id, ranking, request.candidate_ids, method))
        if args.diagnostic:
            a, b = receipt["attempts"]
            receipt["diagnostic"] = dict(
                top10_overlap=len(set(a["ranking"]) & set(b["ranking"])),
                identical_order=a["ranking"] == b["ranking"],
                interpretation="One controlled permutation is descriptive only; no evidence of robustness or feature use.")
        receipt["status"] = "completed"
    except Exception as exc:
        receipt.update(status="error", error=type(exc).__name__ + ": " + str(exc))
        raise
    finally:
        receipt["total_runtime_seconds"] = time.perf_counter()-began
        (output / "receipt.json").write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")
        print(output)


if __name__ == "__main__":
    main()
