"""One authorized, monitored CPU generation on the existing synthetic prompt only."""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
import shutil
import subprocess
import sys
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BASE = HERE / "local/cpu-synthetic-trial"
ENVIRONMENT = BASE / "venv"
PYTHON = ENVIRONMENT / "Scripts/python.exe"
MODEL = "Qwen/Qwen3-0.6B"
REVISION = "c1899de289a04d12100db370d81485cdf75e47ca"
MAX_NEW_TOKENS = 128


def save(name, value):
    target = BASE / name
    temporary = target.with_suffix(target.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(target)


def environment():
    env = os.environ.copy()
    env.update({"PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1",
                "PIP_CACHE_DIR": str(BASE / "pip-cache"),
                "HF_HOME": str(BASE / "huggingface"),
                "HF_HUB_CACHE": str(BASE / "huggingface/hub"),
                "HF_HUB_DISABLE_XET": "1", "HF_HUB_DISABLE_SYMLINKS_WARNING": "1",
                "CUDA_VISIBLE_DEVICES": "", "TOKENIZERS_PARALLELISM": "false",
                "OMP_NUM_THREADS": "4", "MKL_NUM_THREADS": "4",
                "TEMP": str(BASE / "tmp"), "TMP": str(BASE / "tmp")})
    return env


def step(name, command, timeout=1800):
    save("status.json", {"stage": name, "running": True, "command": command})
    start = time.perf_counter()
    with (BASE / f"{name}.log").open("w", encoding="utf-8") as log:
        completed = subprocess.run(command, cwd=ROOT, env=environment(), stdout=log,
                                   stderr=subprocess.STDOUT, timeout=timeout)
    record = {"command": command, "seconds": time.perf_counter() - start,
              "returncode": completed.returncode, "log": f"{name}.log"}
    save(f"{name}.json", record)
    if completed.returncode:
        raise RuntimeError(f"{name} failed with code {completed.returncode}; see local log")
    return record


def protected_hashes():
    paths = list((ROOT / "third_party/teacher_far_trans").glob("*"))
    paths += [HERE / name for name in ("run-summary.json", "coverage-summary.json", "evaluation-summary.json",
                                      "EVALUATION_RESULTS.md", "feature-manifest-summary.json",
                                      "SYNTHETIC_FEATURE_PROMPT.txt")]
    return {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in paths if path.is_file()}


def run():
    protected = protected_hashes()
    save("protected-before.json", protected)
    steps = {}
    try:
        if not PYTHON.is_file():
            steps["venv"] = step("create-venv", [sys.executable, "-m", "venv", str(ENVIRONMENT)])
        steps["torch"] = step("install-torch", [str(PYTHON), "-m", "pip", "install", "--disable-pip-version-check",
                                                "--no-input", "--index-url", "https://download.pytorch.org/whl/cpu",
                                                "torch==2.11.0+cpu"])
        steps["dependencies"] = step("install-dependencies", [str(PYTHON), "-m", "pip", "install",
            "--disable-pip-version-check", "--no-input", "transformers==4.57.6", "accelerate", "psutil"])
        step("pip-check", [str(PYTHON), "-m", "pip", "check"])
        step("pip-freeze", [str(PYTHON), "-m", "pip", "freeze"])
        steps["trial"] = step("supervised-trial", [str(PYTHON), "-B", str(Path(__file__).resolve()), "--role", "supervise"], 3900)
        if protected_hashes() != protected:
            raise RuntimeError("Protected source/evaluation artifact changed")
        save("status.json", {"stage": "complete", "running": False, "steps": steps,
                              "protected_files_unchanged": True})
    except Exception:
        save("status.json", {"stage": "failed", "running": False, "steps": steps,
                              "error": traceback.format_exc(),
                              "protected_files_unchanged": protected_hashes() == protected})
        raise


def stage(name, **details):
    save("worker-stage.json", {"stage": name, "time": time.time(), **details})


def worker():
    result = {"model": MODEL, "requested_revision": REVISION, "synthetic_only": True,
              "model_generation_calls": 0, "device": "cpu", "dtype": "float32", "batch_size": 1,
              "max_new_tokens": MAX_NEW_TOKENS, "torch_threads": 4,
              "do_sample": False, "thinking": False, "errors": []}
    try:
        stage("imports")
        import torch
        import transformers
        from huggingface_hub import snapshot_download
        from transformers import AutoModelForCausalLM, AutoTokenizer
        from feature_prompt import build_feature_prompt
        from synthetic_feature_demo import synthetic_rows, load_pinned_parser
        torch.set_num_threads(4)
        torch.set_num_interop_threads(1)
        result.update(python=sys.version, executable=sys.executable, prefix=sys.prefix,
                      base_prefix=sys.base_prefix, torch=torch.__version__, transformers=transformers.__version__,
                      cuda_available=torch.cuda.is_available(), cpu_capability=torch.backends.cpu.get_cpu_capability(),
                      versions={name: importlib.metadata.version(name) for name in
                                ("torch", "transformers", "huggingface-hub", "tokenizers", "safetensors", "accelerate", "psutil")})
        if sys.prefix == sys.base_prefix:
            raise RuntimeError("Worker is not in an isolated environment")
        ids, rows = synthetic_rows()
        prompt = (HERE / "SYNTHETIC_FEATURE_PROMPT.txt").read_text(encoding="utf-8").rstrip("\n")
        if prompt != build_feature_prompt(ids, rows):
            raise RuntimeError("Existing synthetic prompt differs from the synthetic-only builder")
        result["prompt_sha256"] = hashlib.sha256(prompt.encode()).hexdigest()
        result["disk_free_bytes_before_download"] = shutil.disk_usage(BASE).free
        stage("download")
        started = time.perf_counter()
        snapshot = snapshot_download(MODEL, revision=REVISION, max_workers=2,
            allow_patterns=["config.json", "generation_config.json", "model.safetensors", "tokenizer.json",
                            "tokenizer_config.json", "vocab.json", "merges.txt"])
        result["download_seconds"] = time.perf_counter() - started
        result["snapshot_path"] = snapshot
        result["resolved_revision"] = Path(snapshot).name
        if Path(snapshot).name != REVISION:
            raise RuntimeError("Resolved model revision differs from pin")
        result["snapshot_files"] = {p.name: p.stat().st_size for p in Path(snapshot).iterdir() if p.is_file()}
        save("result.json", result)
        stage("tokenizer")
        started = time.perf_counter()
        tokenizer = AutoTokenizer.from_pretrained(snapshot, local_files_only=True, trust_remote_code=False)
        result["tokenizer_load_seconds"] = time.perf_counter() - started
        rendered = tokenizer.apply_chat_template([{"role": "user", "content": prompt}], tokenize=False,
                                                  add_generation_prompt=True, enable_thinking=False)
        inputs = tokenizer(rendered, return_tensors="pt")
        count = inputs["input_ids"].shape[1]
        result["input_tokens"] = count
        if count + MAX_NEW_TOKENS > 4096:
            raise RuntimeError("Synthetic trial exceeds 4096-token total resource bound")
        stage("load")
        started = time.perf_counter()
        model = AutoModelForCausalLM.from_pretrained(snapshot, local_files_only=True, trust_remote_code=False,
            torch_dtype=torch.float32, low_cpu_mem_usage=True, attn_implementation="sdpa")
        model.to("cpu").eval()
        result["model_load_seconds"] = time.perf_counter() - started
        result["load_seconds_including_tokenizer"] = result["model_load_seconds"] + result["tokenizer_load_seconds"]
        result["actual_parameter_dtype"] = str(next(model.parameters()).dtype)
        result["actual_parameter_device"] = str(next(model.parameters()).device)
        result["parameter_count"] = sum(p.numel() for p in model.parameters())
        result["attention_implementation"] = model.config._attn_implementation
        save("result.json", result)
        marker = BASE / "generation-started.json"
        with marker.open("x", encoding="utf-8") as stream:
            json.dump({"authorized_calls": 1, "synthetic_only": True, "time": time.time()}, stream)
        result["model_generation_calls"] = 1
        stage("generation")
        started = time.perf_counter()
        with torch.inference_mode():
            output = model.generate(**inputs, max_new_tokens=MAX_NEW_TOKENS, do_sample=False,
                                    use_cache=True, pad_token_id=tokenizer.eos_token_id)
        result["generation_seconds"] = time.perf_counter() - started
        # Self-observation avoids Windows venv launcher ambiguity on future trials.
        import psutil
        own_memory = psutil.Process(os.getpid()).memory_info()
        result["self_peak_working_set_bytes"] = getattr(own_memory, "peak_wset", own_memory.rss)
        result["self_peak_committed_bytes"] = getattr(own_memory, "peak_pagefile", own_memory.vms)
        tokens = output[0, count:]
        raw = tokenizer.decode(tokens, skip_special_tokens=True)
        (BASE / "raw-output.txt").write_text(raw, encoding="utf-8")
        result.update(output_tokens=len(tokens), raw_output=raw,
                      tokens_per_second=len(tokens) / result["generation_seconds"],
                      output_limit_reached=len(tokens) == MAX_NEW_TOKENS,
                      final_token_id=int(tokens[-1]) if len(tokens) else None)
        stage("parse")
        try:
            ranking, repaired = load_pinned_parser()(raw, set(ids))
            result.update(valid_ten_candidate_ids=True, parse_repaired=repaired, ranked_ids=ranking)
        except Exception as error:
            result.update(valid_ten_candidate_ids=False, parser_error=f"{type(error).__name__}: {error}")
        result["status"] = "completed_actual_synthetic_cpu_generation"
        save("result.json", result)
        stage("complete")
        print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)
    except Exception:
        result["errors"].append(traceback.format_exc())
        result["status"] = "failed"
        save("result.json", result)
        stage("failed")
        raise


def supervise():
    import psutil
    if (BASE / "generation-started.json").exists():
        raise RuntimeError("A generation has already been attempted; refuse another call")
    start = time.perf_counter()
    monitor = {"sample_interval_seconds": 0.1, "peak_rss_bytes": 0,
               "peak_committed_bytes": 0, "min_system_available_bytes": psutil.virtual_memory().available,
               "ram_before_worker_bytes": psutil.virtual_memory().available,
               "rss_limit_bytes": int(5.5 * 1024**3), "available_ram_floor_bytes": 1024**3,
               "generation_timeout_seconds": 180, "overall_timeout_seconds": 3600}
    with (BASE / "worker.log").open("w", encoding="utf-8") as log:
        process = subprocess.Popen([sys.executable, "-B", str(Path(__file__).resolve()), "--role", "worker"],
                                   cwd=ROOT, env=environment(), stdout=log, stderr=subprocess.STDOUT)
        observed = psutil.Process(process.pid)
        monitor["worker_pid"] = process.pid
        below_floor = 0
        last_write = 0.0
        while process.poll() is None:
            try:
                # Windows venv python.exe can be a launcher with the real interpreter as its child.
                infos = [p.memory_info() for p in [observed, *observed.children(recursive=True)]]
                tree_rss = sum(info.rss for info in infos)
                monitor["peak_rss_bytes"] = max(monitor["peak_rss_bytes"], tree_rss,
                                                *(getattr(info, "peak_wset", info.rss) for info in infos))
                monitor["peak_committed_bytes"] = max(monitor["peak_committed_bytes"],
                    sum(getattr(info, "peak_pagefile", info.vms) for info in infos))
                available = psutil.virtual_memory().available
                monitor["min_system_available_bytes"] = min(monitor["min_system_available_bytes"], available)
                below_floor = below_floor + 1 if available < monitor["available_ram_floor_bytes"] else 0
                worker_stage = json.loads((BASE / "worker-stage.json").read_text(encoding="utf-8")) if (BASE / "worker-stage.json").exists() else {}
                reason = None
                if tree_rss > monitor["rss_limit_bytes"]:
                    reason = "worker memory bound exceeded"
                elif below_floor >= 30:
                    reason = "available RAM below 1 GiB for three seconds"
                elif time.perf_counter() - start > 3600:
                    reason = "overall one-hour trial timeout"
                elif worker_stage.get("stage") == "generation" and time.time() - worker_stage["time"] > 180:
                    reason = "generation exceeded 180 seconds"
                elif worker_stage.get("stage") == "load" and time.time() - worker_stage["time"] > 300:
                    reason = "model load exceeded 300 seconds"
                if reason:
                    monitor["termination_reason"] = reason
                    process.kill()
                    break
                if time.perf_counter() - last_write > 1:
                    monitor["current_stage"] = worker_stage.get("stage", "startup")
                    monitor["elapsed_seconds"] = time.perf_counter() - start
                    save("monitor.json", monitor)
                    last_write = time.perf_counter()
            except (psutil.NoSuchProcess, FileNotFoundError, json.JSONDecodeError):
                pass
            time.sleep(0.1)
        process.wait()
    monitor.update(worker_returncode=process.returncode, elapsed_seconds=time.perf_counter() - start)
    save("monitor.json", monitor)
    if process.returncode:
        raise RuntimeError(f"Worker failed/stopped ({process.returncode}); inspect worker.log and monitor.json")


def start_background():
    BASE.mkdir(exist_ok=False)
    for name in ("tmp", "pip-cache", "huggingface"):
        (BASE / name).mkdir()
    save("status.json", {"stage": "starting", "running": True})
    with (BASE / "orchestrator.log").open("w", encoding="utf-8") as log:
        process = subprocess.Popen([sys.executable, "-B", str(Path(__file__).resolve()), "--role", "run"],
            cwd=ROOT, env=environment(), stdout=log, stderr=subprocess.STDOUT,
            creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP)
    print(json.dumps({"pid": process.pid, "artifacts": str(BASE), "status": str(BASE / "status.json")}, indent=2))


def audit_monitor():
    """Attach to the active trial; include the Windows launcher's real child process."""
    import psutil
    root_pid = json.loads((BASE / "monitor.json").read_text(encoding="utf-8"))["worker_pid"]
    root = psutil.Process(root_pid)
    record = {"root_launcher_pid": root_pid, "sample_interval_seconds": 0.1,
              "peak_worker_process_rss_bytes": 0, "peak_worker_process_committed_bytes": 0,
              "peak_process_tree_rss_sampled_bytes": 0, "process_ids": [],
              "min_system_available_bytes": psutil.virtual_memory().available,
              "measurement": "OS peak_wset/peak_pagefile high-water marks, including real child interpreter"}
    ids = set()
    below_floor = 0
    last_write = 0.0
    start = time.perf_counter()
    while root.is_running():
        try:
            processes = [root, *root.children(recursive=True)]
            infos = [(p.pid, p.memory_info()) for p in processes]
            ids.update(p.pid for p in processes)
            for pid, info in infos:
                peak = getattr(info, "peak_wset", info.rss)
                if peak > record["peak_worker_process_rss_bytes"]:
                    record["peak_worker_process_rss_bytes"] = peak
                    record["peak_worker_pid"] = pid
                record["peak_worker_process_committed_bytes"] = max(
                    record["peak_worker_process_committed_bytes"], getattr(info, "peak_pagefile", info.vms))
            rss = sum(info.rss for _, info in infos)
            record["peak_process_tree_rss_sampled_bytes"] = max(record["peak_process_tree_rss_sampled_bytes"], rss)
            available = psutil.virtual_memory().available
            record["min_system_available_bytes"] = min(record["min_system_available_bytes"], available)
            below_floor = below_floor + 1 if available < 1024**3 else 0
            if rss > 5.5 * 1024**3 or below_floor >= 30:
                record["termination_reason"] = "Process-tree memory/RAM bound exceeded"
                for process in reversed(processes):
                    process.kill()
                break
            record["process_ids"] = sorted(ids)
            if time.perf_counter() - last_write > 1:
                record["elapsed_monitor_seconds"] = time.perf_counter() - start
                save("worker-memory.json", record)
                last_write = time.perf_counter()
        except psutil.NoSuchProcess:
            break
        time.sleep(0.1)
    record["complete"] = True
    record["elapsed_monitor_seconds"] = time.perf_counter() - start
    save("worker-memory.json", record)


def start_audit_monitor():
    with (BASE / "memory-audit.log").open("w", encoding="utf-8") as log:
        process = subprocess.Popen([str(PYTHON), "-B", str(Path(__file__).resolve()), "--role", "audit-monitor"],
            cwd=ROOT, env=environment(), stdout=log, stderr=subprocess.STDOUT,
            creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP)
    print(f"Attached process-tree memory auditor launcher: {process.pid}")


def summarize():
    """Preserve raw evidence and explicitly flag unavailable memory measurements."""
    result = json.loads((BASE / "result.json").read_text(encoding="utf-8"))
    monitor = json.loads((BASE / "monitor.json").read_text(encoding="utf-8"))
    status = json.loads((BASE / "status.json").read_text(encoding="utf-8"))
    peak = result.get("self_peak_working_set_bytes")
    issues = []
    if peak is None:
        issues.append("Original monitor measured the Windows venv launcher, not its real child interpreter. "
                      "The model process exited before the attached corrected monitor started. "
                      "The original 3584000-byte RSS peak is invalid as model-process memory; actual peak is unavailable.")
    summary = {"status": "actual_synthetic_cpu_generation_completed", "synthetic_only": True,
        "model": result["model"], "revision": result["resolved_revision"],
        "python": result["python"], "dependencies": result["versions"],
        "isolated_environment": result["prefix"] != result["base_prefix"],
        "settings": {key: result[key] for key in ("device", "dtype", "batch_size", "max_new_tokens",
                                                  "torch_threads", "do_sample", "thinking", "attention_implementation")},
        "timings_seconds": {key: result[key] for key in ("download_seconds", "tokenizer_load_seconds",
                  "model_load_seconds", "load_seconds_including_tokenizer", "generation_seconds")},
        "setup_seconds": {key: value["seconds"] for key, value in status["steps"].items() if key != "trial"},
        "supervised_trial_seconds": status["steps"]["trial"]["seconds"],
        "input_tokens": result["input_tokens"], "output_tokens": result["output_tokens"],
        "tokens_per_second": result["tokens_per_second"], "output_limit_reached": result["output_limit_reached"],
        "valid_ten_candidate_ids": result["valid_ten_candidate_ids"], "parser_error": result.get("parser_error"),
        "actual_generation_calls": result["model_generation_calls"],
        "peak_model_process_memory_bytes": peak,
        "peak_model_process_memory_status": "measured inside worker" if peak is not None else "unavailable_due_to_instrumentation_error",
        "invalid_launcher_peak_rss_bytes": monitor["peak_rss_bytes"] if peak is None else None,
        "minimum_observed_system_available_bytes": monitor["min_system_available_bytes"],
        "minimum_observed_system_available_GiB": monitor["min_system_available_bytes"] / 1024**3,
        "system_available_before_worker_GiB": monitor["ram_before_worker_bytes"] / 1024**3,
        "worker_errors": result["errors"], "instrumentation_errors": issues,
        "warnings": ["torch_dtype is deprecated; dtype should be used in future code",
                     "Model-default temperature/top_p/top_k flags are ignored for greedy generation"],
        "raw_output_path": "individual/xiayuqi/hw2/local/cpu-synthetic-trial/raw-output.txt",
        "protected_files_unchanged": status["protected_files_unchanged"],
        "real_users_run": 0, "ndcg_calculated": False,
        "conclusion": "CPU execution demonstrated; real-user pilot requires corrected memory instrumentation, "
                      "more RAM headroom, and valid-output handling. This one capped response was invalid."}
    snapshot = Path(result["snapshot_path"])
    digest = hashlib.sha256()
    with (snapshot / "model.safetensors").open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    summary["model_safetensors_sha256"] = digest.hexdigest()
    (HERE / "cpu-synthetic-trial-summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--role", choices=("start", "run", "supervise", "worker", "audit-monitor", "start-audit-monitor", "summarize"), default="start")
    {"start": start_background, "run": run, "supervise": supervise, "worker": worker,
     "audit-monitor": audit_monitor, "start-audit-monitor": start_audit_monitor,
     "summarize": summarize}[parser.parse_args().role]()
