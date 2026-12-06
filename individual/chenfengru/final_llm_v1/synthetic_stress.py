"""Bounded synthetic-only multi-case Qwen3-4B MLX stress preflight.

Eight INVENTED users, with 0/1/5/19/20/21/60/300 fake candidate Buy
events. No real CSVs, labels, official evaluation, training, or score use.

--phase contract: no tokenizer/model imports.
--phase tokens: offline pinned local tokenizer, eight exact System+User inputs.
--phase mlx: one supervised child, one model load, eight fresh per-user KV caches.
No auto-retry, no fallback, no automatic model download.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import tempfile
import time

from . import preflight
from . import prompt_contract as contract
from .test_prompt_contract import fixture, seal

# Counts span below/equal/above the 20-event cap; 0 is an invented-only
# negative control (not asserted to belong to the historical warm cohort).
CASE_COUNTS = (0, 1, 5, 19, 20, 21, 60, 300)
EXPECTED_CONFIG_SHA256 = "76eae114d67a444c7296be7a6bc0409ecc15c340e113f1bac7572cb7d0928b6f"
PINNED_REVISION = "52a5ab34fa604bc8af6d3ce0cac0cab10b7eb495"
DEFAULT_MODEL = (
    "~/.cache/huggingface/hub/models--Qwen--Qwen3-4B-MLX-4bit/"
    f"snapshots/{PINNED_REVISION}"
)


def cases():
    """Only invent inputs; each case uses the exact shared v1 Prompt contract."""
    results = []
    for index, n in enumerate(CASE_COUNTS):
        record = fixture(event_count=n)
        payload = copy.deepcopy(record["payload"])
        payload["user_id"] = f"INVENTED-STRESS-USER-{index:02}"
        prepared = contract.prepare_prompt(seal(payload))
        assert len(prepared.canonical_assets) == 50
        assert prepared.original_sequence_length == n
        assert prepared.selected_sequence_length == min(n, contract.MAX_HISTORY_EVENTS)
        assert [x["role"] for x in prepared.to_messages()] == ["system", "user"]
        if ("INVENTED-ASSET-" in prepared.user_message or
                "reference_only" in prepared.user_message):
            raise ValueError("Original asset/baseline leaked into synthetic prompt")
        results.append((n, prepared))
    return results


def _model_snapshot(value: str, *, need_weights: bool) -> Path:
    path = preflight.safe_model_path(value)
    config_sha = preflight.sha_bytes((path / "config.json").read_bytes())
    if config_sha != EXPECTED_CONFIG_SHA256:
        raise ValueError("Expected EXACT pinned official 4-bit MLX model config")
    if (path.parent.name != "snapshots" or path.name != PINNED_REVISION or
            path.parent.parent.name != "models--Qwen--Qwen3-4B-MLX-4bit"):
        raise ValueError("Model path/revision does not match pinned official 4-bit snapshot")
    if need_weights:
        file = path / "model.safetensors"
        if not file.is_file() or file.stat().st_size != 2137326367:
            raise ValueError("Missing or incomplete 4-bit model.safetensors")
    return path


def _tokens(snapshot: Path, suite, limit: int):
    from transformers import AutoTokenizer
    tokenizer = AutoTokenizer.from_pretrained(
        str(snapshot), trust_remote_code=False, local_files_only=True,
    )
    summaries = []
    for index, (events, prepared) in enumerate(suite):
        data = preflight.token_summary(tokenizer, prepared.to_messages(), limit=limit)
        summaries.append({
            "case_index": index,
            "invented_event_count": events,
            "shown_event_count": prepared.selected_sequence_length,
            "user_prompt_sha256": prepared.prompt_sha256,
            "input_tokens": data["input_tokens"],
            "rendered_token_ids_sha256": data["rendered_token_ids_sha256"],
            "chat_template_sha256": data["chat_template_sha256"],
            "message_roles": data["message_roles"],
            "thinking_disabled": data["thinking_disabled"],
        })
    if len(set(s["chat_template_sha256"] for s in summaries)) != 1:
        raise ValueError("Inconsistent local chat-template hash")
    return summaries


def _suite_digest(summaries):
    return preflight.sha_bytes(preflight.json_bytes(summaries))


def _memory(mx):
    """MLX allocator accounting, NOT OS total unified-memory pressure."""
    return {
        "mlx_active_bytes": int(mx.get_active_memory()),
        "mlx_cache_bytes": int(mx.get_cache_memory()),
        "mlx_peak_bytes_since_worker_start": int(mx.get_peak_memory()),
    }


def _child(args) -> int:
    preflight.offline_environment()
    suite = cases()
    expected_suite = preflight.sha_bytes(preflight.json_bytes(
        [[n, p.prompt_sha256] for n, p in suite]))
    if expected_suite != args.expected_suite_sha256:
        raise ValueError("Parent-child synthetic prompt content drift")
    snapshot = _model_snapshot(args.model, need_weights=True)
    begun = time.perf_counter()

    from mlx_lm import load, stream_generate
    from mlx_lm.models.cache import make_prompt_cache
    from mlx_lm.sample_utils import make_sampler
    import mlx.core as mx

    model, tokenizer = load(
        str(snapshot), tokenizer_config={"trust_remote_code": False},
    )
    load_seconds = time.perf_counter() - begun

    # Compare child MLX tokenizer IDs with parent Transformers rendered IDs
    # BEFORE allowing any generation on the model.
    tok_summary = []
    tokens = []
    for i, (n, prepared) in enumerate(suite):
        item = preflight.token_summary(
            tokenizer, prepared.to_messages(), limit=args.max_input_tokens)
        tok_summary.append({
            "case_index": i, "invented_event_count": n,
            "shown_event_count": prepared.selected_sequence_length,
            "user_prompt_sha256": prepared.prompt_sha256,
            "input_tokens": item["input_tokens"],
            "rendered_token_ids_sha256": item["rendered_token_ids_sha256"],
            "chat_template_sha256": item["chat_template_sha256"],
            "message_roles": item["message_roles"],
            "thinking_disabled": item["thinking_disabled"],
        })
        tokens.append(preflight.rendered_ids(tokenizer, prepared.to_messages()))
    if _suite_digest(tok_summary) != args.expected_tokens_sha256:
        raise ValueError("Child tokenizer diverges from parent rendered tokens")

    receipt = Path(args.receipt)
    state = {
        "synthetic_only": True, "status": "generating",
        "model_revision": PINNED_REVISION,
        "model_config_sha256": EXPECTED_CONFIG_SHA256,
        "child_token_profiles_sha256": _suite_digest(tok_summary),
        "one_loaded_model": True, "fresh_kv_cache_per_user": True,
        "single_attempt_per_case": True, "fallback_used": False,
        "model_load_seconds": load_seconds, "attempts": [],
        "peak_rss_bytes_macos": None,
        "memory_caveat": (
            "MLX allocator active/cache/peak are not total macOS "
            "unified memory; RSS separately excludes Metal allocations."
        ),
    }
    preflight._write_json(receipt, state)
    for i, ((n, prepared), ids) in enumerate(zip(suite, tokens)):
        # Fresh cache and deterministic seed for each synthetic user; model
        # weights stay loaded once. Never reuse another user's KV state.
        mx.random.seed(0)
        chunks, last = [], None
        began = time.perf_counter()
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
        raw = "".join(chunks)
        eos_ids = set(getattr(tokenizer, "eos_token_ids", []) or [])
        eos = bool(last is not None and last.token in eos_ids)
        complete = bool(last is not None and last.finish_reason == "stop" and eos)
        try:
            decoded = contract.decode_alias_top10(raw, prepared)
            syntax_valid = len(decoded) == 10
            parse_error = None
        except ValueError as exc:
            decoded = None
            syntax_valid = False
            parse_error = str(exc)
        result = {
            "case_index": i,
            "invented_event_count": n,
            "shown_event_count": prepared.selected_sequence_length,
            "input_tokens": len(ids),
            "output_tokens": int(getattr(last, "generation_tokens", 0) or 0),
            "generation_seconds": time.perf_counter() - began,
            "native_eos": eos,
            "finish_reason": getattr(last, "finish_reason", None),
            "strict_raw_valid": syntax_valid,
            "method_accepted": bool(syntax_valid and complete),
            "fallback_used": False,
            "raw_synthetic_output": raw,
            "decoded_fake_assets": decoded,
            "parse_error": parse_error,
            "memory": _memory(mx),
        }
        state["attempts"].append(result)
        preflight._write_json(receipt, state)  # partial invented-only audit per case
    state["peak_rss_bytes_macos"] = (
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        if platform.system() == "Darwin" else None
    )
    state["status"] = "completed"
    state["all_accepted"] = all(x["method_accepted"] for x in state["attempts"])
    state["total_generation_seconds"] = sum(x["generation_seconds"] for x in state["attempts"])
    preflight._write_json(receipt, state)
    return 0


def _supervised(args, suite, summaries) -> dict:
    receipt = Path(tempfile.mkdtemp(prefix="far_qwen_stress_")) / "stress_receipt.json"
    expected_suite = preflight.sha_bytes(preflight.json_bytes(
        [[n, p.prompt_sha256] for n, p in suite]))
    command = [
        sys.executable, "-m", "individual.chenfengru.final_llm_v1.synthetic_stress",
        "--phase", "_worker",
        "--model", str(_model_snapshot(args.model, need_weights=True)),
        "--receipt", str(receipt),
        "--expected-suite-sha256", expected_suite,
        "--expected-tokens-sha256", _suite_digest(summaries),
        "--max-input-tokens", str(args.max_input_tokens),
        "--max-output-tokens", str(args.max_output_tokens),
    ]
    try:
        process = subprocess.run(
            command, timeout=args.timeout_seconds, capture_output=True,
            text=True, env=os.environ.copy(), check=False)
    except subprocess.TimeoutExpired:
        return {
            "status": "timeout", "operational_failure": True,
            "all_accepted": False, "fallback_used": False,
            "receipt_path": str(receipt),
        }
    if process.returncode != 0 or not receipt.exists():
        return {
            "status": "worker_error", "operational_failure": True,
            "all_accepted": False, "fallback_used": False,
            "worker_exitcode": process.returncode,
            "error_tail": process.stderr[-1500:],
            "receipt_path": str(receipt),
        }
    with receipt.open(encoding="utf-8") as file:
        evidence = json.load(file)
    attempts = evidence["attempts"]
    if (evidence["status"] != "completed" or len(attempts) != len(CASE_COUNTS) or
            any(a["case_index"] != i or a["invented_event_count"] != n
                for i, (a, n) in enumerate(zip(attempts, CASE_COUNTS)))):
        return {
            "status": "invalid_worker_receipt", "operational_failure": True,
            "all_accepted": False, "fallback_used": False,
            "receipt_path": str(receipt),
        }
    return {
        "status": "completed",
        "operational_failure": False,
        "all_accepted": evidence["all_accepted"],
        "valid_count": sum(a["strict_raw_valid"] for a in attempts),
        "accepted_count": sum(a["method_accepted"] for a in attempts),
        "eos_count": sum(a["native_eos"] for a in attempts),
        "total_cases": len(attempts),
        "model_load_seconds": evidence["model_load_seconds"],
        "total_generation_seconds": evidence["total_generation_seconds"],
        "mlx_peak_bytes_since_worker_start": max(
            a["memory"]["mlx_peak_bytes_since_worker_start"] for a in attempts),
        "peak_rss_bytes_macos": evidence["peak_rss_bytes_macos"],
        "per_case": [{
            "events": a["invented_event_count"],
            "input_tokens": a["input_tokens"],
            "output_tokens": a["output_tokens"],
            "seconds": a["generation_seconds"],
            "strict_raw_valid": a["strict_raw_valid"],
            "native_eos": a["native_eos"],
            "method_accepted": a["method_accepted"],
            "mlx_active_bytes": a["memory"]["mlx_active_bytes"],
            "mlx_cache_bytes": a["memory"]["mlx_cache_bytes"],
        } for a in attempts],
        "receipt_path": str(receipt),
    }


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--phase", choices=("contract", "tokens", "mlx", "_worker"),
                   default="contract")
    p.add_argument("--model", default=DEFAULT_MODEL)
    p.add_argument("--max-input-tokens", type=int, default=8192)
    p.add_argument("--max-output-tokens", type=int, default=256)
    p.add_argument("--timeout-seconds", type=float, default=600)
    p.add_argument("--receipt", help=argparse.SUPPRESS)
    p.add_argument("--expected-suite-sha256", help=argparse.SUPPRESS)
    p.add_argument("--expected-tokens-sha256", help=argparse.SUPPRESS)
    args = p.parse_args(argv)
    if not 1 <= args.max_input_tokens <= 32768:
        p.error("input token budget out of range")
    if not 1 <= args.max_output_tokens <= 512:
        p.error("output token budget out of range")
    if not 30 <= args.timeout_seconds <= 900:
        p.error("timeout must be in [30,900] seconds")
    preflight.offline_environment()
    if args.phase == "_worker":
        if not (args.receipt and args.expected_suite_sha256 and
                args.expected_tokens_sha256):
            p.error("worker integrity pins missing")
        return _child(args)
    suite = cases()
    result = {
        "synthetic_only": True, "phase": args.phase,
        "source_contract": contract.SCHEMA,
        "case_event_counts": list(CASE_COUNTS),
        "case_count": len(CASE_COUNTS),
        "model_revision": PINNED_REVISION,
        "untrusted_real_cohort": False,
        "model_loaded": False,
    }
    if args.phase == "contract":
        result["messages_sha256"] = preflight.sha_bytes(preflight.json_bytes(
            [[n, s.prompt_sha256] for n, s in suite]))
        result["shown_event_counts"] = [s.selected_sequence_length for _, s in suite]
        print(json.dumps(result, indent=2))
        return 0
    snapshot = _model_snapshot(args.model, need_weights=args.phase == "mlx")
    summaries = _tokens(snapshot, suite, args.max_input_tokens)
    result["token_profiles"] = [{
        "events": s["invented_event_count"], "input_tokens": s["input_tokens"],
        "shown_events": s["shown_event_count"],
    } for s in summaries]
    result["token_profiles_sha256"] = _suite_digest(summaries)
    if args.phase == "mlx":
        result["mlx"] = _supervised(args, suite, summaries)
        result["model_loaded"] = result["mlx"].get("status") == "completed"
    print(json.dumps(result, indent=2))
    if args.phase == "mlx" and (
            result["mlx"]["status"] != "completed" or
            not result["mlx"]["all_accepted"]):
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
