"""Tokenizer-only real-cohort feasibility; never loads a language model or labels."""
from __future__ import annotations

import hashlib
import json
import math
import os
import shutil
import statistics
import sys
import time
from pathlib import Path

from feature_manifest import read_shared_manifest, shared_rows
from feature_prompt import FEATURE_FIELDS, validate_feature_rows
from cpu_synthetic_validation2 import tightened_prompt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LOCAL = HERE / "local"
BASE = LOCAL / "cpu-cohort-preflight"
FIRST = LOCAL / "cpu-synthetic-trial"
SECOND = LOCAL / "cpu-synthetic-validation-2"
MANIFEST = LOCAL / "proposed-feature-manifest/manifest.json"
MANIFEST_HASH = "57f5bb35982add551980a11031578c4011eeebf4a03f2417ec5a1327ff02d89c"
REVISION = "c1899de289a04d12100db370d81485cdf75e47ca"
OUTPUT_BUDGET = 256
CONTEXT_BUDGET = 4096


def require(condition, message):
    if not condition:
        raise ValueError(message)


def prompt_from_rows(ids, rows):
    rows = validate_feature_rows(ids, rows)
    header = tightened_prompt()[0].split("Rows:\n", 1)[0] + "Rows:\n"
    return header + "[\n" + ",\n".join(json.dumps([row[key] for key in FEATURE_FIELDS],
        separators=(",", ":"), allow_nan=False) for row in rows) + "\n]"


def compact_ascii_byte_bound(ids):
    """Worst compact ten-ID serialization length, independent of rank/order."""
    require(len(ids) >= 10 and all(type(item) is str for item in ids), "Need ten candidate string IDs")
    quoted = sorted((len(json.dumps(item, ensure_ascii=True).encode("ascii")) for item in ids), reverse=True)
    return 2 + 9 + sum(quoted[:10])  # brackets + commas + quoted string values


def required_ram_bytes(measured_peak, max_prompt_tokens, measured_total_tokens, kv_bytes_per_token,
                       output_tokens=OUTPUT_BUDGET):
    """Conservative FP32 gate: prior measured peak + extra KV + 2 GiB reserve."""
    require(measured_peak > 0 and kv_bytes_per_token > 0, "Missing measured memory/config evidence")
    extra_tokens = max(0, max_prompt_tokens + output_tokens - measured_total_tokens)
    unrounded = measured_peak + extra_tokens * kv_bytes_per_token + 2 * 1024**3
    quarter_gib = 1024**3 // 4
    return max(7 * 1024**3, math.ceil(unrounded / quarter_gib) * quarter_gib), extra_tokens


def main():
    import psutil
    started = time.perf_counter()
    BASE.mkdir(exist_ok=False)
    before_ram = psutil.virtual_memory()
    relevant_before = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in
        (FIRST / "result.json", FIRST / "monitor.json", SECOND / "result.json", SECOND / "monitor.json",
         SECOND / "monitor-verified.json", HERE / "feature-manifest-summary.json")}
    # No broad process termination: completed trial workers were already found absent.
    old_names = {str((HERE / name).resolve()).casefold() for name in
                 ("cpu_synthetic_trial.py", "cpu_synthetic_validation2.py")}
    leftovers = []
    for process in psutil.process_iter(["pid", "name", "cmdline", "memory_info"]):
        try:
            arguments = process.info["cmdline"] or []
            if any(str(Path(arg).resolve()).casefold() in old_names for arg in arguments if arg.endswith(".py")):
                leftovers.append({"pid": process.pid, "name": process.info["name"],
                                  "rss_bytes": process.info["memory_info"].rss, "command": arguments})
        except (psutil.NoSuchProcess, psutil.AccessDenied, OSError):
            pass
    (BASE / "task-process-inventory.json").write_text(json.dumps({"leftovers": leftovers,
        "processes_terminated": [], "unrelated_processes_untouched": True}, indent=2) + "\n", encoding="utf-8")
    # If a new unmatched worker appeared, do not infer that it is unnecessary from its PID alone.
    require(not leftovers, "Task workers appeared; inspect their active status before cleanup or inference")
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", TOKENIZERS_PARALLELISM="false",
                      PYTHONDONTWRITEBYTECODE="1", HF_HOME=str(BASE / "huggingface"),
                      HF_HUB_CACHE=str(BASE / "huggingface/hub"))
    from transformers import AutoTokenizer  # No AutoModel import, construction or generation.
    protocol = json.loads((LOCAL / "baseline/protocol.json").read_text(encoding="utf-8"))
    payload = {key: value for key, value in protocol.items() if key != "protocol_hash"}
    require(hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest() == protocol["protocol_hash"],
            "Frozen protocol hash mismatch")
    contexts = [json.loads(line) for line in
                (LOCAL / "baseline/contexts.jsonl").read_text(encoding="utf-8").splitlines()]
    require([row["user_id"] for row in contexts] == protocol["users"] and len(contexts) == 100,
            "Frozen 100-user order differs")
    pools = {row["user_id"]: [asset["id"] for asset in row["candidate_assets"]] for row in contexts}
    document = read_shared_manifest(MANIFEST, MANIFEST_HASH, protocol, pools)
    first = json.loads((FIRST / "result.json").read_text(encoding="utf-8"))
    second = json.loads((SECOND / "result.json").read_text(encoding="utf-8"))
    observed = json.loads((SECOND / "monitor.json").read_text(encoding="utf-8"))
    snapshot = Path(first["snapshot_path"])
    require(snapshot.name == REVISION, "Wrong cached model snapshot revision")
    begin_tokenizer = time.perf_counter()
    tokenizer = AutoTokenizer.from_pretrained(snapshot, local_files_only=True, trust_remote_code=False)
    tokenizer_seconds = time.perf_counter() - begin_tokenizer
    decoder = tokenizer.backend_tokenizer.decoder.__getstate__()
    decoder_text = decoder.decode() if isinstance(decoder, bytes) else str(decoder)
    require("ByteLevel" in decoder_text, "ASCII byte bound requires the verified byte-level decoder")
    config = json.loads((snapshot / "config.json").read_text(encoding="utf-8"))
    kv_bytes_per_token = 2 * config["num_hidden_layers"] * config["num_key_value_heads"] * config["head_dim"] * 4
    lengths = []
    with (BASE / "prompts.jsonl").open("w", encoding="utf-8") as prompt_log:
        for index, uid in enumerate(protocol["users"]):
            rows = shared_rows(document, uid)
            ids = pools[uid]
            prompt = prompt_from_rows(ids, rows)
            rendered = tokenizer.apply_chat_template([{"role": "user", "content": prompt}], tokenize=False,
                                                      add_generation_prompt=True, enable_thinking=False)
            input_tokens = len(tokenizer.encode(rendered, add_special_tokens=True))
            # Capacity examples, not recommendations or a reranking/control method.
            compact = json.dumps(ids[:10], separators=(",", ":"))
            fenced = "```json\n" + json.dumps(ids[:10], indent=2) + "\n```"
            longest = sorted(ids, key=lambda item: len(tokenizer.encode(json.dumps(item))), reverse=True)[:10]
            stress = json.dumps(longest, separators=(",", ":"))
            compact_tokens = len(tokenizer.encode(compact, add_special_tokens=False))
            fenced_tokens = len(tokenizer.encode(fenced, add_special_tokens=False))
            stress_tokens = len(tokenizer.encode(stress, add_special_tokens=False))
            byte_bound = compact_ascii_byte_bound(ids)
            require(all(item.isascii() for item in ids), "Non-ASCII IDs require a revised conservative bound")
            lengths.append({"user_id": uid, "frozen_index": index, "input_tokens": input_tokens,
                            "input_plus_output_cap": input_tokens + OUTPUT_BUDGET,
                            "compact_cbf_prefix_ten_tokens": compact_tokens,
                            "fenced_cbf_prefix_ten_tokens": fenced_tokens,
                            "longest_id_stress_ten_tokens": stress_tokens,
                            "compact_any_ten_ascii_byte_upper_bound": byte_bound,
                            "compact_any_ten_with_eos_token_upper_bound": byte_bound + 1,
                            "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest()})
            prompt_log.write(json.dumps({"user_id": uid, "protocol_hash": protocol["protocol_hash"],
                "manifest_sha256": MANIFEST_HASH, "feature_policy_status": document["status"],
                "prompt": prompt, "input_tokens": input_tokens}) + "\n")
            if index == 0:
                (BASE / "first-user-prompt.txt").write_text(prompt, encoding="utf-8")
    (BASE / "prompt-lengths.json").write_text(json.dumps(lengths, indent=2) + "\n", encoding="utf-8")
    samples = []
    for _ in range(5):
        samples.append(psutil.virtual_memory().available)
        time.sleep(0.5)
    largest_prompt = max(row["input_tokens"] for row in lengths)
    measured_peak = max(second["self_memory_final"]["peak_working_set_bytes"],
                        observed["peak_actual_worker_committed_bytes"])
    required, extra_tokens = required_ram_bytes(measured_peak, largest_prompt,
        second["input_tokens"] + second["output_tokens"], kv_bytes_per_token)
    disk_free = shutil.disk_usage(BASE).free
    gates = {"cohort_order_and_50_candidate_rows": len(lengths) == 100,
             "all_prompt_plus_256_within_4096": largest_prompt + OUTPUT_BUDGET <= CONTEXT_BUDGET,
             "256_fits_any_compact_ten_ascii_ids_plus_eos": max(row["compact_any_ten_with_eos_token_upper_bound"] for row in lengths) <= OUTPUT_BUDGET,
             "256_fits_all_measured_fenced_examples_plus_eos": max(row["fenced_cbf_prefix_ten_tokens"] for row in lengths) + 1 <= OUTPUT_BUDGET,
             "available_ram_minimum": min(samples) >= required,
             "disk_free_at_least_10_GiB": disk_free >= 10 * 1024**3,
             "no_leftover_task_processes": not leftovers}
    lengths_sorted = sorted(row["input_tokens"] for row in lengths)
    summary = {"status": "resources_passed_first_user_only" if all(gates.values()) else "inference_blocked_by_resource_gates",
        "model": "Qwen/Qwen3-0.6B", "revision": REVISION, "tokenizer_class": type(tokenizer).__name__,
        "tokenizer_only": True, "model_loaded": False, "real_user_generations": 0, "ndcg_calculated": False,
        "feature_policy_status": document["status"], "protocol_hash": protocol["protocol_hash"],
        "manifest_sha256": MANIFEST_HASH, "users_tokenized": len(lengths), "user_order_unchanged": True,
        "candidate_order_unchanged": True, "first_user_frozen_index": 0,
        "prompt_tokens": {"min": min(lengths_sorted), "median": statistics.median(lengths_sorted),
                          "p95_nearest_rank": lengths_sorted[math.ceil(0.95 * len(lengths_sorted)) - 1],
                          "max": largest_prompt, "first_user": lengths[0]["input_tokens"]},
        "ten_id_output_capacity": {"output_budget": OUTPUT_BUDGET,
            "compact_prefix_example_min_tokens": min(row["compact_cbf_prefix_ten_tokens"] for row in lengths),
            "compact_prefix_example_max_tokens": max(row["compact_cbf_prefix_ten_tokens"] for row in lengths),
            "fenced_prefix_example_min_tokens": min(row["fenced_cbf_prefix_ten_tokens"] for row in lengths),
            "fenced_prefix_example_max_tokens": max(row["fenced_cbf_prefix_ten_tokens"] for row in lengths),
            "longest_id_stress_max_tokens": max(row["longest_id_stress_ten_tokens"] for row in lengths),
            "any_compact_ten_ascii_bytes_max": max(row["compact_any_ten_ascii_byte_upper_bound"] for row in lengths),
            "any_compact_ten_with_eos_token_bound_max": max(row["compact_any_ten_with_eos_token_upper_bound"] for row in lengths),
            "byte_level_decoder_verified": True,
            "caveat": "Capacity for ten IDs is not a guarantee of instruction compliance or arbitrarily verbose output"},
        "memory_gate": {"measured_worker_peak_working_set_GiB": second["self_memory_final"]["peak_working_set_bytes"] / 1024**3,
            "measured_peak_committed_GiB": observed["peak_actual_worker_committed_bytes"] / 1024**3,
            "measured_reference_total_tokens": second["input_tokens"] + second["output_tokens"],
            "fp32_kv_bytes_per_token": kv_bytes_per_token, "extra_budgeted_tokens": extra_tokens,
            "extra_kv_GiB": extra_tokens * kv_bytes_per_token / 1024**3, "system_reserve_GiB": 2,
            "required_available_GiB": required / 1024**3, "system_total_GiB": before_ram.total / 1024**3,
            "available_before_tokenizer_GiB": before_ram.available / 1024**3,
            "available_after_tokenizer_samples_GiB": [value / 1024**3 for value in samples],
            "available_min_GiB": min(samples) / 1024**3,
            "shortfall_GiB": max(0, required - min(samples)) / 1024**3,
            "method": "ceil to 0.25 GiB of max prior RSS/commit + additional FP32 KV allowance + 2 GiB reserve; floor 7 GiB"},
        "gates": gates, "failed_gates": [key for key, passed in gates.items() if not passed],
        "disk_free_GiB": disk_free / 1024**3, "old_task_processes": len(leftovers),
        "task_processes_terminated": 0, "unrelated_applications_untouched": True,
        "parser_policy": {"instructor_fence_extraction_accepted": True, "record_raw_format_and_parse_repaired": True,
                          "must_validate_all_ten_unique_candidate_ids": True, "first_ten_truncation_allowed": False},
        "runtime_gates_for_any_later_single_request": {"verified_worker_tree_before_generation": True,
            "rss_cap_GiB": 5.5, "system_available_floor_GiB": 2, "generation_timeout_seconds": 180,
            "batch_size": 1, "max_new_tokens": OUTPUT_BUDGET, "total_token_cap": CONTEXT_BUDGET},
        "timings": {"tokenizer_load_seconds": tokenizer_seconds, "preflight_seconds": time.perf_counter() - started}}
    require(all(hashlib.sha256(Path(path).read_bytes()).hexdigest() == value for path, value in relevant_before.items()),
            "Prior trial or feature evidence changed")
    summary["relevant_prior_artifacts_unchanged"] = True
    save_path = HERE / "cpu-cohort-preflight-summary.json"
    save_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
