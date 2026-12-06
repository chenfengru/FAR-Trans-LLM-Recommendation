"""Synthetic-only Qwen3 chat-template / MLX preflight for Chen's v1 May prompt.

Modes:
- contract: stdlib only, validates invented fixture and two-message prompt.
- tokens: local offline Qwen tokenizer, renders exact system+user with thinking OFF.
- mlx: same tokenizer gate, then ONE supervised offline MLX generation.

No original FAR-Trans CSVs, user records, future labels or historical evaluation.
Never downloads model weights; writes private local *synthetic* receipts only.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
from collections.abc import Mapping
from numbers import Integral
from pathlib import Path
import platform
import resource
import subprocess
import sys
import tempfile
import time

from . import prompt_contract as contract
from .test_prompt_contract import fixture

DEFAULT_LOCAL_SNAPSHOT = (
    "~/.cache/huggingface/hub/models--Qwen--Qwen3-4B/"
    "snapshots/1cfa9a7208912126459214e8b04321603b3df60c"
)
MAX_INPUT_TOKENS = 8192  # engineering safety gate, NOT an optimized choice
MAX_OUTPUT_TOKENS = 256  # one attempt, NOT a Final approved budget
MAX_WORKER_SECONDS = 180


def offline_environment() -> None:
    for key in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "HF_DATASETS_OFFLINE"):
        os.environ[key] = "1"


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def json_bytes(obj) -> bytes:
    return json.dumps(obj, ensure_ascii=True, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def safe_model_path(value: str) -> Path:
    path = Path(value).expanduser().resolve(strict=True)
    if not path.is_dir() or not (path / "config.json").is_file():
        raise ValueError("An existing local model snapshot with config.json is required")
    return path


def synthetic_prompt():
    # The fixture has 50 fake assets, one invented user and 60 fake Buy events.
    prepared = contract.prepare_prompt(fixture(event_count=60))
    messages = prepared.to_messages()
    if [m["role"] for m in messages] != ["system", "user"]:
        raise ValueError("Lost System+User message contract")
    if len(prepared.alias_to_asset) != 50 or prepared.selected_sequence_length != 20:
        raise ValueError("Synthetic Top50/history cap contract differs")
    if "INVENTED-ASSET" in prepared.user_message or "reference_only" in prepared.user_message:
        raise ValueError("Prompt contains original IDs or reference sidecar")
    return prepared, messages


def rendered_ids(tokenizer, messages) -> list[int]:
    """Normalize Transformers v5 BatchEncoding (or older list) into 1D IDs.

    Preserve exact System+User roles; fail closed on multiple sequences, malformed
    tokens or unexpected types. Do not silently flatten arbitrary batches.
    """
    result = tokenizer.apply_chat_template(
        messages, tokenize=True, add_generation_prompt=True,
        enable_thinking=False, return_dict=True, return_tensors=None,
    )
    # Transformers v5 returns BatchEncoding with input_ids; older tokenizer
    # wrappers may still return an unbatched list of integers.
    if isinstance(result, Mapping):
        if "input_ids" not in result:
            raise ValueError("Chat-template BatchEncoding has no input_ids")
        tokens = result["input_ids"]
    else:
        tokens = result
    if hasattr(tokens, "tolist"):
        tokens = tokens.tolist()
    # Accept only one batch row if returned as [[...]].
    if isinstance(tokens, list) and tokens and isinstance(tokens[0], list):
        if len(tokens) != 1:
            raise ValueError("Expected exactly one chat-template sequence")
        tokens = tokens[0]
    if (not isinstance(tokens, list) or not tokens or
            any(isinstance(t, bool) or not isinstance(t, Integral) or int(t) < 0
                for t in tokens)):
        raise ValueError("Unexpected tokenizer-rendered token IDs")
    return [int(t) for t in tokens]


def token_summary(tokenizer, messages, *, limit: int) -> dict:
    tokens = rendered_ids(tokenizer, messages)
    if not (1 <= len(tokens) <= limit):
        raise ValueError(f"Actual prompt is {len(tokens)} tokens; limit is {limit}")
    template = tokenizer.chat_template
    if not isinstance(template, str) or not template:
        raise ValueError("Tokenizer has no versionable text chat template")
    return {
        "input_tokens": len(tokens),
        "rendered_token_ids_sha256": sha_bytes(
            json.dumps(tokens, separators=(",", ":")).encode("utf-8")
        ),
        "chat_template_sha256": sha_bytes(template.encode("utf-8")),
        "tokenizer_identity": str(getattr(tokenizer, "name_or_path", "unknown")),
        "thinking_disabled": True,
        "message_roles": [m["role"] for m in messages],
    }


def tokenizer_preflight(snapshot: Path, messages, *, limit: int) -> dict:
    from transformers import AutoTokenizer
    # local_files_only and offline flags make network downloads unavailable.
    tokenizer = AutoTokenizer.from_pretrained(
        str(snapshot), trust_remote_code=False, local_files_only=True,
    )
    return token_summary(tokenizer, messages, limit=limit)


def synthetic_contract_summary(prepared, messages) -> dict:
    return {
        "synthetic_only": True,
        "contract": contract.SCHEMA,
        "prompt_sha256": prepared.prompt_sha256,
        "message_roles": [m["role"] for m in messages],
        "utf8_message_bytes": len(json_bytes(messages)),
        "canonical_pool_sha256": prepared.canonical_pool_sha256,
        "display_sha256": prepared.display_sha256,
        "alias_assignment_sha256": prepared.alias_assignment_sha256,
        "fake_user_id": "invented fixture only",
        "candidate_count": len(prepared.canonical_assets),
        "full_fake_candidate_events": prepared.original_sequence_length,
        "transmitted_fake_candidate_events": prepared.selected_sequence_length,
        "no_model_run": True,
    }


def _package_version(dist: str) -> str | None:
    try:
        return importlib.metadata.version(dist)
    except importlib.metadata.PackageNotFoundError:
        return None


def _write_json(path: Path, data: dict) -> None:
    # Parent creates the temp output directory; same-dir atomic replacement.
    tmp = path.with_suffix(path.suffix + ".partial")
    with tmp.open("w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=True, sort_keys=True, indent=2)
        file.write("\n")
        file.flush()
        os.fsync(file.fileno())
    os.replace(tmp, path)


def _worker(args) -> int:
    """One local synthetic Qwen3 inference. Called only by the timeout-supervised parent."""
    offline_environment()
    output = Path(args.receipt)
    prepared, messages = synthetic_prompt()
    if args.expected_prompt != prepared.prompt_sha256:
        raise ValueError("Synthetic prompt SHA drift between parent and worker")
    snapshot = safe_model_path(args.model)
    began = time.perf_counter()
    from mlx_lm import load, stream_generate
    from mlx_lm.models.cache import make_prompt_cache
    from mlx_lm.sample_utils import make_sampler
    import mlx.core as mx

    model, tokenizer = load(str(snapshot),
                            tokenizer_config={"trust_remote_code": False})
    load_seconds = time.perf_counter() - began
    summary = token_summary(tokenizer, messages, limit=args.max_input_tokens)
    if summary["rendered_token_ids_sha256"] != args.expected_tokens:
        raise ValueError("Tokenizer/MLX rendered token IDs mismatch")
    ids = rendered_ids(tokenizer, messages)

    mx.random.seed(0)
    chunks = []
    last = None
    generate_began = time.perf_counter()
    try:
        stream = stream_generate(
            model, tokenizer, ids, max_tokens=args.max_output_tokens,
            sampler=make_sampler(temp=0.0),
            prompt_cache=make_prompt_cache(model),
            kv_bits=None, max_kv_size=None, prefill_step_size=2048,
        )
        try:
            for event in stream:
                chunks.append(event.text)
                last = event
        finally:
            stream.close()
        mx.synchronize()
        output_text = "".join(chunks)
        eos_ids = set(getattr(tokenizer, "eos_token_ids", []) or [])
        eos = bool(last is not None and last.token in eos_ids)
        complete = bool(last is not None and last.finish_reason == "stop" and eos)
        try:
            decoded = contract.decode_alias_top10(output_text, prepared)
            syntax_valid = len(decoded) == 10
            parse_error = None
        except ValueError as exc:
            decoded = None
            syntax_valid = False
            parse_error = str(exc)
        # Native generation acceptance is strictly independent of JSON syntax.
        report = {
            "synthetic_only": True,
            "model_loaded": True,
            "single_generation_attempt": True,
            "load_seconds": load_seconds,
            "generation_seconds": time.perf_counter() - generate_began,
            "input_tokens": summary["input_tokens"],
            "rendered_token_ids_sha256": summary["rendered_token_ids_sha256"],
            "chat_template_sha256": summary["chat_template_sha256"],
            "generated_tokens": getattr(last, "generation_tokens", None),
            "finish_reason": getattr(last, "finish_reason", None),
            "eos_observed": eos,
            "native_complete": complete,
            "strict_raw_valid": syntax_valid,
            "method_accepted": bool(complete and syntax_valid),
            "fallback_used": False,
            "operational_failure": False,
            "parse_error": parse_error,
            "raw_text": output_text,  # Invented-only output, held locally.
            "decoded_fake_assets": decoded,
            "model_config_sha256": sha_bytes((snapshot / "config.json").read_bytes()),
            "tokenizer_identity": summary["tokenizer_identity"],
            "peak_rss_bytes_macos": (
                resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
                if platform.system() == "Darwin" else None
            ),
            "package_versions": {
                "mlx-lm": _package_version("mlx-lm"),
                "mlx": _package_version("mlx"),
                "transformers": _package_version("transformers"),
            },
        }
        _write_json(output, report)
        return 0
    except BaseException:
        # Worker failure is fail-closed; parent marks no accepted prediction.
        raise


def _run_supervised(args, prepared, tokens) -> dict:
    """A child with hard timeout and no retry; stderr retained in local report."""
    if args.phase != "mlx":
        raise ValueError("Explicit mlx mode is required")
    receipt = Path(tempfile.mkdtemp(prefix="far_qwen_preflight_")) / "worker.json"
    command = [
        sys.executable, "-m", "individual.chenfengru.final_llm_v1.preflight",
        "--phase", "_worker", "--model", str(safe_model_path(args.model)),
        "--receipt", str(receipt),
        "--expected-prompt", prepared.prompt_sha256,
        "--expected-tokens", tokens["rendered_token_ids_sha256"],
        "--max-input-tokens", str(args.max_input_tokens),
        "--max-output-tokens", str(args.max_output_tokens),
    ]
    try:
        result = subprocess.run(command, capture_output=True, text=True,
                                timeout=args.timeout_seconds, check=False,
                                env=os.environ.copy())
    except subprocess.TimeoutExpired:
        return {"status": "timeout", "method_accepted": False,
                "operational_failure": True, "fallback_used": False,
                "receipt_dir": str(receipt.parent),
                "timeout_seconds": args.timeout_seconds}
    if result.returncode != 0 or not receipt.is_file():
        return {"status": "worker_error", "method_accepted": False,
                "operational_failure": True, "fallback_used": False,
                "worker_exitcode": result.returncode,
                "error_tail": result.stderr[-1500:],
                "receipt_dir": str(receipt.parent)}
    with receipt.open(encoding="utf-8") as file:
        evidence = json.load(file)
    return {
        "status": "completed" if evidence["method_accepted"] else "not_accepted",
        "model_loaded": evidence["model_loaded"],
        "strict_raw_valid": evidence["strict_raw_valid"],
        "native_complete": evidence["native_complete"],
        "eos_observed": evidence["eos_observed"],
        "finish_reason": evidence["finish_reason"],
        "method_accepted": evidence["method_accepted"],
        "fallback_used": False,
        "input_tokens": evidence["input_tokens"],
        "generated_tokens": evidence["generated_tokens"],
        "load_seconds": evidence["load_seconds"],
        "generation_seconds": evidence["generation_seconds"],
        "peak_rss_bytes_macos": evidence["peak_rss_bytes_macos"],
        "receipt_dir": str(receipt.parent),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=("contract", "tokens", "mlx", "_worker"),
                        default="tokens")
    parser.add_argument("--model", default=DEFAULT_LOCAL_SNAPSHOT)
    parser.add_argument("--max-input-tokens", type=int, default=MAX_INPUT_TOKENS)
    parser.add_argument("--max-output-tokens", type=int, default=MAX_OUTPUT_TOKENS)
    parser.add_argument("--timeout-seconds", type=float, default=MAX_WORKER_SECONDS)
    parser.add_argument("--receipt", help=argparse.SUPPRESS)
    parser.add_argument("--expected-prompt", help=argparse.SUPPRESS)
    parser.add_argument("--expected-tokens", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    offline_environment()
    if type(args.max_input_tokens) is not int or not 1 <= args.max_input_tokens <= 32768:
        parser.error("input token budget must be within 1..32768")
    if type(args.max_output_tokens) is not int or not 1 <= args.max_output_tokens <= 512:
        parser.error("output token budget must be within 1..512")
    if not 1 <= args.timeout_seconds <= 600:
        parser.error("timeout must be within 1..600 seconds")
    if args.phase == "_worker":
        if not (args.receipt and args.expected_prompt and args.expected_tokens):
            parser.error("internal worker requires receipt and integrity pins")
        return _worker(args)
    prepared, messages = synthetic_prompt()
    report = synthetic_contract_summary(prepared, messages)
    if args.phase == "contract":
        print(json.dumps(report, indent=2))
        return 0
    snapshot = safe_model_path(args.model)
    tokens = tokenizer_preflight(snapshot, messages, limit=args.max_input_tokens)
    report["tokenizer_preflight"] = tokens
    report["local_model_config_sha256"] = sha_bytes((snapshot / "config.json").read_bytes())
    report["platform"] = platform.platform()
    report["python"] = platform.python_version()
    if args.phase == "mlx":
        report["no_model_run"] = False
        report["mlx_generation"] = _run_supervised(args, prepared, tokens)
    print(json.dumps(report, indent=2, ensure_ascii=True))
    return 0 if (args.phase != "mlx" or
                 report["mlx_generation"]["status"] == "completed") else 2


if __name__ == "__main__":
    raise SystemExit(main())
