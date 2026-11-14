"""Second authorized synthetic-only generation; verified worker/tree monitoring."""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
import subprocess
import sys
import threading
import time
import traceback
import uuid
from pathlib import Path

from feature_prompt import FEATURE_FIELDS, validate_feature_rows
from synthetic_feature_demo import load_pinned_parser, synthetic_rows

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FIRST = HERE / "local/cpu-synthetic-trial"
BASE = HERE / "local/cpu-synthetic-validation-2"
PYTHON = FIRST / "venv/Scripts/python.exe"
MODEL = "Qwen/Qwen3-0.6B"
REVISION = "c1899de289a04d12100db370d81485cdf75e47ca"
NEW_TOKENS = 256


def save(name, value):
    destination = BASE / name
    temporary = destination.with_suffix(destination.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(destination)


def digest(path):
    sha = hashlib.sha256()
    with path.open("rb") as stream:
        for data in iter(lambda: stream.read(1024 * 1024), b""):
            sha.update(data)
    return sha.hexdigest()


def first_trial_hashes():
    return {p.relative_to(FIRST).as_posix(): digest(p) for p in FIRST.rglob("*") if p.is_file()}


def env():
    values = os.environ.copy()
    values.update(PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1", CUDA_VISIBLE_DEVICES="",
                  TOKENIZERS_PARALLELISM="false", OMP_NUM_THREADS="4", MKL_NUM_THREADS="4",
                  HF_HOME=str(BASE / "huggingface"), HF_HUB_CACHE=str(BASE / "huggingface/hub"),
                  HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                  TEMP=str(BASE / "tmp"), TMP=str(BASE / "tmp"))
    return values


def tightened_prompt():
    ids, rows = synthetic_rows()
    rows = validate_feature_rows(ids, rows)
    instructions = (
        "Select and rank exactly TEN (10) candidate IDs using only the numerical features below.\n"
        "Return ONE compact JSON array with EXACTLY 10 unique candidate ID strings.\n"
        "Choose the best 10; DO NOT list all candidates. STOP immediately after the tenth ID and closing ].\n"
        "No Markdown, no code fences, no explanation, no additional text, no extra IDs.\n"
        "Definitions: candidate_id is a passive identifier; prior_asset_buys is the nonnegative integer count "
        "of prior purchases of this candidate; category_affinity is the supplied historical purchase-category "
        "affinity in [0,1]; normalized_popularity is the supplied historical buyer-popularity score in [0,1].\n"
        "Row column order: candidate_id, prior_asset_buys, category_affinity, normalized_popularity.\nRows:\n")
    return instructions + "[\n" + ",\n".join(
        json.dumps([row[k] for k in FEATURE_FIELDS], separators=(",", ":"), allow_nan=False)
        for row in rows) + "\n]", ids


def peak_self():
    import psutil
    info = psutil.Process(os.getpid()).memory_info()
    return {"pid": os.getpid(), "rss_bytes": info.rss,
            "peak_working_set_bytes": getattr(info, "peak_wset", info.rss),
            "peak_committed_bytes": getattr(info, "peak_pagefile", info.vms)}


def worker():
    result = {"synthetic_only": True, "model": MODEL, "revision": REVISION,
              "actual_generation_calls": 0, "errors": []}
    try:
        save("worker-stage.json", {"stage": "imports", "time": time.time(), "pid": os.getpid()})
        import psutil
        import torch
        import transformers
        from transformers import AutoModelForCausalLM, AutoTokenizer
        torch.set_num_threads(4)
        torch.set_num_interop_threads(1)
        result.update(python=sys.version, dependencies={name: importlib.metadata.version(name) for name in
                      ("torch", "transformers", "huggingface-hub", "tokenizers", "safetensors", "accelerate", "psutil")},
                      settings={"device": "cpu", "dtype": "float32", "batch_size": 1, "torch_threads": 4,
                                "interop_threads": 1, "do_sample": False, "thinking": False,
                                "attention_implementation": "sdpa", "use_cache": True, "max_new_tokens": NEW_TOKENS})
        first = json.loads((FIRST / "result.json").read_text(encoding="utf-8"))
        snapshot = Path(first["snapshot_path"])
        if snapshot.name != REVISION:
            raise RuntimeError("Cached snapshot differs from the required revision")
        if result["dependencies"] != first["versions"]:
            raise RuntimeError("Dependency versions differ from trial one")
        result.update(snapshot_path=str(snapshot), download_seconds=0.0, cached_weights_reused=True)
        prompt, allowed = tightened_prompt()
        (BASE / "prompt.txt").write_text(prompt, encoding="utf-8")
        result["prompt_sha256"] = hashlib.sha256(prompt.encode()).hexdigest()
        started = time.perf_counter()
        tokenizer = AutoTokenizer.from_pretrained(snapshot, local_files_only=True, trust_remote_code=False)
        result["tokenizer_load_seconds"] = time.perf_counter() - started
        text = tokenizer.apply_chat_template([{"role": "user", "content": prompt}], tokenize=False,
                                              add_generation_prompt=True, enable_thinking=False)
        inputs = tokenizer(text, return_tensors="pt")
        result["input_tokens"] = inputs["input_ids"].shape[1]
        if result["input_tokens"] + NEW_TOKENS > 4096:
            raise RuntimeError("Total token resource bound exceeded")
        save("worker-stage.json", {"stage": "load", "time": time.time(), "pid": os.getpid()})
        started = time.perf_counter()
        model = AutoModelForCausalLM.from_pretrained(snapshot, local_files_only=True,
            trust_remote_code=False, torch_dtype=torch.float32, low_cpu_mem_usage=True, attn_implementation="sdpa")
        model.to("cpu").eval()
        result["model_load_seconds"] = time.perf_counter() - started
        result["actual_dtype"] = str(next(model.parameters()).dtype)
        result["actual_device"] = str(next(model.parameters()).device)
        nonce = uuid.uuid4().hex
        ready = {"pid": os.getpid(), "parent_pid": os.getppid(), "nonce": nonce,
                 "self_memory": peak_self(), "input_tokens": result["input_tokens"], "time": time.time()}
        save("worker-ready.json", ready)
        save("worker-stage.json", {"stage": "awaiting_monitor", "time": time.time(), "pid": os.getpid()})
        deadline = time.monotonic() + 30
        while not (BASE / "monitor-verified.json").exists():
            if time.monotonic() > deadline:
                raise RuntimeError("Monitor did not verify the real worker before generation")
            time.sleep(0.05)
        verified = json.loads((BASE / "monitor-verified.json").read_text(encoding="utf-8"))
        if verified["actual_worker_pid"] != os.getpid() or verified["nonce"] != nonce:
            raise RuntimeError("Monitor acknowledgement does not match this worker")
        result["monitor_verified_before_generation"] = True
        result["worker_pid"] = os.getpid()
        result["self_memory_before_generation"] = peak_self()
        save("result.json", result)
        with (BASE / "generation-started.json").open("x", encoding="utf-8") as marker:
            json.dump({"calls_authorized": 1, "pid": os.getpid(), "nonce": nonce, "time": time.time()}, marker)
        save("worker-stage.json", {"stage": "generation", "time": time.time(), "pid": os.getpid()})
        result["actual_generation_calls"] = 1
        started = time.perf_counter()
        with torch.inference_mode():
            generated = model.generate(**inputs, max_new_tokens=NEW_TOKENS, do_sample=False,
                                       use_cache=True, pad_token_id=tokenizer.eos_token_id)
        result["generation_seconds"] = time.perf_counter() - started
        result["self_memory_after_generation"] = peak_self()
        tokens = generated[0, result["input_tokens"]:]
        raw = tokenizer.decode(tokens, skip_special_tokens=True)
        (BASE / "raw-output.txt").write_text(raw, encoding="utf-8")
        eos = model.generation_config.eos_token_id
        eos_ids = set(eos if isinstance(eos, list) else [eos])
        final_token = int(tokens[-1]) if len(tokens) else None
        result.update(output_tokens=len(tokens), raw_output=raw, final_token_id=final_token,
                      eos_token_ids=sorted(eos_ids), eos_observed=final_token in eos_ids,
                      output_cap_reached=len(tokens) == NEW_TOKENS,
                      tokens_per_second=len(tokens) / result["generation_seconds"])
        result["termination"] = "token_cap" if len(tokens) == NEW_TOKENS else (
            "eos" if final_token in eos_ids else "other")
        # Validate full output. Never select the first ten IDs or modify membership/order.
        try:
            ranked, repaired = load_pinned_parser()(raw, set(allowed))
            result.update(instructor_parser_valid=True, parse_repaired=repaired, ranked_ids=ranked)
        except Exception as error:
            ranked = None
            result.update(instructor_parser_valid=False, parser_error=f"{type(error).__name__}: {error}")
        try:
            native = json.loads(raw)
            strict_valid = (type(native) is list and len(native) == 10
                            and all(type(item) is str for item in native)
                            and len(set(native)) == 10 and set(native) <= set(allowed))
            result["native_json_ten_unique_candidate_ids"] = strict_valid
            result["compact_json_array"] = strict_valid and raw.strip() == json.dumps(native, separators=(",", ":"))
        except (ValueError, TypeError):
            result.update(native_json_ten_unique_candidate_ids=False, compact_json_array=False)
        result["complete_format_contract_valid"] = bool(
            result["instructor_parser_valid"] and not result.get("parse_repaired")
            and result["native_json_ten_unique_candidate_ids"] and result["compact_json_array"])
        result["status"] = "actual_synthetic_generation_completed"
        result["self_memory_final"] = peak_self()
        save("result.json", result)
        save("worker-stage.json", {"stage": "complete", "time": time.time(), "pid": os.getpid()})
    except Exception:
        result["errors"].append(traceback.format_exc())
        result["status"] = "failed"
        try:
            result["self_memory_on_error"] = peak_self()
        except Exception:
            pass
        save("result.json", result)
        raise


def supervisor():
    import psutil
    stats = {"sample_interval_seconds": 0.05, "min_system_available_bytes": psutil.virtual_memory().available,
             "available_before_worker_bytes": psutil.virtual_memory().available,
             "peak_process_tree_rss_bytes": 0, "actual_worker_pid": None,
             "peak_actual_worker_rss_bytes": 0, "peak_actual_worker_committed_bytes": 0,
             "process_high_water_marks": {}, "monitor_verified_before_generation": False}
    started = time.perf_counter()
    last_save = 0
    below_floor = 0
    with (BASE / "worker.log").open("w", encoding="utf-8") as log:
        proc = subprocess.Popen([str(PYTHON), "-B", str(Path(__file__).resolve()), "--role", "worker"],
                                cwd=ROOT, env=env(), stdout=log, stderr=subprocess.STDOUT)
        root = psutil.Process(proc.pid)
        stats["launcher_pid"] = proc.pid
        while proc.poll() is None:
            try:
                processes = [root, *root.children(recursive=True)]
                infos = [(p.pid, p.memory_info()) for p in processes]
                tree_rss = sum(info.rss for _, info in infos)
                stats["peak_process_tree_rss_bytes"] = max(stats["peak_process_tree_rss_bytes"], tree_rss)
                for pid, info in infos:
                    mark = stats["process_high_water_marks"].setdefault(str(pid), {"peak_rss_bytes": 0, "peak_committed_bytes": 0})
                    mark["peak_rss_bytes"] = max(mark["peak_rss_bytes"], getattr(info, "peak_wset", info.rss))
                    mark["peak_committed_bytes"] = max(mark["peak_committed_bytes"], getattr(info, "peak_pagefile", info.vms))
                    if pid == stats["actual_worker_pid"]:
                        stats["peak_actual_worker_rss_bytes"] = mark["peak_rss_bytes"]
                        stats["peak_actual_worker_committed_bytes"] = mark["peak_committed_bytes"]
                available = psutil.virtual_memory().available
                stats["min_system_available_bytes"] = min(stats["min_system_available_bytes"], available)
                below_floor = below_floor + 1 if available < 1024**3 else 0
                reason = None
                if tree_rss > 5.5 * 1024**3:
                    reason = "process-tree RSS exceeds 5.5 GiB"
                elif below_floor >= 60:
                    reason = "available RAM under 1 GiB for three seconds"
                elif time.perf_counter() - started > 600:
                    reason = "ten-minute overall validation timeout"
                stage_path = BASE / "worker-stage.json"
                current_stage = json.loads(stage_path.read_text(encoding="utf-8")) if stage_path.exists() else {}
                if current_stage.get("stage") == "generation" and time.time() - current_stage["time"] > 180:
                    reason = "generation exceeded 180 seconds"
                elif current_stage.get("stage") == "load" and time.time() - current_stage["time"] > 300:
                    reason = "model loading exceeded 300 seconds"
                stats["current_stage"] = current_stage.get("stage", "startup")
                if reason:
                    stats["termination_reason"] = reason
                    for p in reversed(processes):
                        p.kill()
                    break
                ready_path = BASE / "worker-ready.json"
                if ready_path.exists() and not stats["monitor_verified_before_generation"]:
                    ready = json.loads(ready_path.read_text(encoding="utf-8"))
                    if ready["pid"] not in {pid for pid, _ in infos}:
                        raise RuntimeError("Reported worker PID is not in launched process tree")
                    actual = psutil.Process(ready["pid"])
                    actual_info = actual.memory_info()
                    if actual_info.rss < 128 * 1024**2:
                        raise RuntimeError("Reported model worker resembles launcher, not loaded model")
                    stats["actual_worker_pid"] = ready["pid"]
                    stats["monitor_verified_before_generation"] = True
                    save("monitor-verified.json", {"actual_worker_pid": ready["pid"], "launcher_pid": proc.pid,
                        "nonce": ready["nonce"], "external_worker_rss_bytes": actual_info.rss,
                        "worker_reported_memory": ready["self_memory"], "process_tree_ids": [pid for pid, _ in infos],
                        "verified_time": time.time(), "checked_before_generation": True})
                if time.perf_counter() - last_save > 0.5:
                    stats["elapsed_seconds"] = time.perf_counter() - started
                    save("monitor.json", stats)
                    last_save = time.perf_counter()
            except psutil.NoSuchProcess:
                pass
            time.sleep(0.05)
        proc.wait()
    stats.update(returncode=proc.returncode, elapsed_seconds=time.perf_counter() - started)
    save("monitor.json", stats)
    if proc.returncode:
        raise RuntimeError(f"Worker returned {proc.returncode}; see preserved monitor/worker logs")


def protected_files():
    paths = list((ROOT / "third_party/teacher_far_trans").glob("*"))
    paths += [HERE / name for name in ("cpu_synthetic_trial.py", "cpu-synthetic-trial-summary.json",
        "CPU_SYNTHETIC_TRIAL.md", "SYNTHETIC_FEATURE_PROMPT.txt", "evaluation-summary.json", "feature-manifest-summary.json")]
    return {str(path): digest(path) for path in paths if path.is_file()}


def orchestrate():
    try:
        save("status.json", {"stage": "running", "running": True})
        started = time.perf_counter()
        with (BASE / "supervisor.log").open("w", encoding="utf-8") as log:
            done = subprocess.run([str(PYTHON), "-B", str(Path(__file__).resolve()), "--role", "supervisor"],
                                  cwd=ROOT, env=env(), stdout=log, stderr=subprocess.STDOUT, timeout=660)
        before_first = json.loads((BASE / "first-trial-hashes-before.json").read_text(encoding="utf-8"))
        first_unchanged = before_first == first_trial_hashes()
        protected = json.loads((BASE / "protected-before.json").read_text(encoding="utf-8"))
        protected_unchanged = all(digest(Path(path)) == value for path, value in protected.items())
        if not first_unchanged or not protected_unchanged:
            raise RuntimeError("First-trial or protected source/results changed")
        save("status.json", {"stage": "complete" if done.returncode == 0 else "failed",
                              "running": False, "returncode": done.returncode,
                              "wall_seconds": time.perf_counter() - started,
                              "first_trial_files_verified": len(before_first),
                              "first_trial_unchanged": first_unchanged, "protected_files_unchanged": protected_unchanged})
    except Exception:
        save("status.json", {"stage": "failed", "running": False, "error": traceback.format_exc()})
        raise


def start():
    BASE.mkdir(exist_ok=False)
    for name in ("tmp", "huggingface"):
        (BASE / name).mkdir()
    save("first-trial-hashes-before.json", first_trial_hashes())
    save("protected-before.json", protected_files())
    save("status.json", {"stage": "starting", "running": True})
    with (BASE / "orchestrator.log").open("w", encoding="utf-8") as log:
        proc = subprocess.Popen([sys.executable, "-B", str(Path(__file__).resolve()), "--role", "orchestrate"],
            cwd=ROOT, env=env(), stdout=log, stderr=subprocess.STDOUT,
            creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP)
    print(json.dumps({"pid": proc.pid, "artifacts": str(BASE)}, indent=2))


def summarize():
    result = json.loads((BASE / "result.json").read_text(encoding="utf-8"))
    monitor = json.loads((BASE / "monitor.json").read_text(encoding="utf-8"))
    verified = json.loads((BASE / "monitor-verified.json").read_text(encoding="utf-8"))
    marker = json.loads((BASE / "generation-started.json").read_text(encoding="utf-8"))
    status = json.loads((BASE / "status.json").read_text(encoding="utf-8"))
    first = json.loads((FIRST / "result.json").read_text(encoding="utf-8"))
    if status["stage"] != "complete" or not status["first_trial_unchanged"]:
        raise RuntimeError("Completed trial and first-trial preservation must be verified")
    pid = result["worker_pid"]
    if not (pid == monitor["actual_worker_pid"] == verified["actual_worker_pid"] == marker["pid"]):
        raise RuntimeError("Worker/monitor PID evidence disagrees")
    if verified["verified_time"] > marker["time"]:
        raise RuntimeError("Monitor acknowledgement was not before generation")
    if result["self_memory_final"]["peak_working_set_bytes"] != monitor["peak_actual_worker_rss_bytes"]:
        raise RuntimeError("Self and external memory high-water marks differ")
    unchanged_keys = ("device", "dtype", "batch_size", "torch_threads", "do_sample", "thinking", "attention_implementation")
    if any(result["settings"][key] != first[key] for key in unchanged_keys):
        raise RuntimeError("Inference settings other than the requested changes differ")
    ids, _ = synthetic_rows()
    parsed, repaired = load_pinned_parser()(result["raw_output"], set(ids))
    if parsed != result["ranked_ids"] or len(parsed) != 10 or len(set(parsed)) != 10:
        raise RuntimeError("Full ten-ID contract no longer validates")
    summary = {"status": "completed_actual_synthetic_only_validation", "model": MODEL, "revision": REVISION,
        "actual_generation_calls": result["actual_generation_calls"], "settings": result["settings"],
        "other_inference_settings_unchanged": True, "dependencies": result["dependencies"],
        "cached_weights_reused": True, "download_seconds": 0.0,
        "tokenizer_load_seconds": result["tokenizer_load_seconds"],
        "model_load_seconds": result["model_load_seconds"], "generation_seconds": result["generation_seconds"],
        "supervised_worker_seconds": monitor["elapsed_seconds"],
        "orchestrated_seconds_including_preservation_check": status["wall_seconds"],
        "input_tokens": result["input_tokens"], "output_tokens": result["output_tokens"],
        "tokens_per_second": result["tokens_per_second"], "termination": result["termination"],
        "eos_observed": result["eos_observed"], "output_cap_reached": result["output_cap_reached"],
        "full_parsed_ten_unique_candidate_contract_valid": True,
        "parse_repaired": repaired, "native_compact_json_contract_valid": result["complete_format_contract_valid"],
        "format_issue": "Raw response is fenced pretty-printed JSON; instructor parser strips fence without dropping any IDs",
        "raw_output_path": "individual/xiayuqi/hw2/local/cpu-synthetic-validation-2/raw-output.txt",
        "monitor_verified_before_generation": True, "actual_worker_pid": pid,
        "launcher_pid": monitor["launcher_pid"], "self_external_peak_agree": True,
        "peak_actual_worker_working_set_bytes": monitor["peak_actual_worker_rss_bytes"],
        "peak_actual_worker_working_set_GiB": monitor["peak_actual_worker_rss_bytes"] / 1024**3,
        "peak_actual_worker_committed_bytes": monitor["peak_actual_worker_committed_bytes"],
        "peak_actual_worker_committed_GiB": monitor["peak_actual_worker_committed_bytes"] / 1024**3,
        "sampled_peak_process_tree_rss_bytes": monitor["peak_process_tree_rss_bytes"],
        "processes_observed_in_tree": len(monitor["process_high_water_marks"]),
        "minimum_system_available_bytes": monitor["min_system_available_bytes"],
        "minimum_system_available_MiB": monitor["min_system_available_bytes"] / 1024**2,
        "system_available_before_worker_GiB": monitor["available_before_worker_bytes"] / 1024**3,
        "errors": result["errors"], "monitor_returncode": monitor["returncode"],
        "first_trial_files_verified": status["first_trial_files_verified"],
        "first_trial_unchanged": status["first_trial_unchanged"],
        "protected_files_unchanged": status["protected_files_unchanged"],
        "real_users_run": 0, "ndcg_calculated": False,
        "conclusion": "Ten-ID membership/count now validates after fence extraction, but the strict raw compact-JSON rule still fails. "
                      "Peak memory is now measured; critically low system RAM does not support starting a real-user pilot at current system load."}
    (HERE / "cpu-synthetic-validation2-summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--role", choices=("start", "orchestrate", "supervisor", "worker", "summarize"), default="start")
    {"start": start, "orchestrate": orchestrate, "supervisor": supervisor, "worker": worker,
     "summarize": summarize}[parser.parse_args().role]()
