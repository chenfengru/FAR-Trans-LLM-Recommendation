"""HW3 spawned MLX producer. Model imports occur only in model_worker.

Uses the unchanged HW2 watchdog, with termination before sealing any failure.
The worker receives only token IDs, an attempt identity and its raw spool path.
"""
from __future__ import annotations

import fcntl
import importlib.metadata
import os
from pathlib import Path
import platform
import sys
import threading
import time

from hw2.inference.cohort_worker import WorkerClient as HW2WorkerClient
from hw3.inference.attempt_journal import Spool, WorkerFailure
from hw3.handoff.normalized_inputs import canonical, digest
from hw3.inference.check_only import check_model_inventory, sha_file, CORE_PACKAGES


class ProducerStillAlive(RuntimeError):
    """Abort without reading/sealing a spool that may still have a writer."""


def deny_labels(event, args):
    if event == "open" and isinstance(args[0], (str, bytes)):
        import os
        name = Path(os.fsdecode(args[0])).name
        if name in {"transactions.csv", "truth.json", "metrics.json", "per_user.csv", "predictions.csv",
                    "verification-example.json", "verification-summary.json"}:
            raise PermissionError("Label/evaluation artifacts prohibited")


def verify_worker_spec(spec):
    if (os.environ.get("PYTHONHASHSEED") != "0" or os.environ.get("HF_HUB_OFFLINE") != "1"
            or os.environ.get("TRANSFORMERS_OFFLINE") != "1" or sys.flags.optimize):
        raise ValueError("Worker must remain offline/unoptimized/seed-0")
    if platform.python_version() != spec["python_version"]:
        raise ValueError("Worker runtime differs")
    if {p: importlib.metadata.version(p) for p in CORE_PACKAGES} != spec["packages"]:
        raise ValueError("Worker packages differ")
    if package_snapshot() != spec["installed_packages"]:
        raise ValueError("Worker installed distribution set changed")
    for name, checksum in spec["source_files"].items():
        if sha_file(Path(name)) != checksum:
            raise ValueError("Worker source bytes changed after preflight")
    check_model_inventory(Path(spec["model_dir"]), spec["model_inventory"])


def package_snapshot():
    return {d.metadata["Name"]: d.version for d in importlib.metadata.distributions()}


def model_worker(connection, spec, template_hash, eos_ids):
    """Never invoked by check-only or synthetic test workers."""
    sys.addaudithook(deny_labels)
    with os.fdopen(os.open(spec["producer_lock"], os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600), "a+") as producer:
        fcntl.flock(producer, fcntl.LOCK_EX | fcntl.LOCK_NB)
        started = time.perf_counter()
        try:
            verify_worker_spec(spec)  # Recheck bytes before any model import/load.
            import hashlib
            import resource
            import mlx.core as mx
            from mlx_lm import load, stream_generate
            from mlx_lm.models.cache import make_prompt_cache
            from mlx_lm.sample_utils import make_sampler, greedy_sampler
            model, tokenizer = load(spec["model_dir"], trust_remote_code=False,
                                    tokenizer_config={"trust_remote_code": False})
            mx.synchronize()
            if (hashlib.sha256(tokenizer.chat_template.encode()).hexdigest() != template_hash
                    or sorted(tokenizer.eos_token_ids) != eos_ids
                    or make_sampler(temp=0.0) is not greedy_sampler):
                raise ValueError("Loaded tokenizer/template/EOS/sampler differs")
            connection.send(dict(type="ready", load_seconds=time.perf_counter()-started,
                                 pid=os.getpid(),
                                 source_files=spec["source_files"], device=mx.device_info(),
                                 model_inventory=spec["model_inventory"], packages=spec["packages"],
                                 python=sys.version))
        except Exception as exc:
            connection.send(dict(type="startup_error", error=type(exc).__name__ + ": " + str(exc)))
            return
        while True:
            try:
                request = connection.recv()
            except EOFError:
                return
            if request is None:
                return
            chunks, final, error, stream, cache, spool = [], None, None, None, None, None
            began = time.perf_counter()
            try:
                spool = Spool(request["raw_path"], request["identity"],
                              input_tokens_sha256=digest(canonical(request["tokens"])))
                cache = make_prompt_cache(model)
                mx.random.seed(spec["settings"]["seed"])
                mx.reset_peak_memory()
                stream = stream_generate(model, tokenizer, request["tokens"],
                    max_tokens=spec["settings"]["max_tokens"], sampler=make_sampler(temp=0.0),
                    prompt_cache=cache, kv_bits=None, max_kv_size=None,
                    prefill_step_size=spec["settings"]["prefill_step_size"],
                    logits_processors=None, draft_model=None)
                for event in stream:
                    chunks.append(event.text)
                    spool.write("chunk", dict(text=event.text, token=int(event.token)))
                    final = event
                mx.synchronize()
            except Exception as exc:
                error = type(exc).__name__ + ": " + str(exc)
            finally:
                if stream is not None:
                    try:
                        stream.close()
                    except Exception as exc:
                        detail = "stream_close_error: " + type(exc).__name__ + ": " + str(exc)
                        error = detail if error is None else error + "\n" + detail
            result = dict(identity=request["identity"], raw_text="".join(chunks), error=error,
                          finish_reason=final.finish_reason if final else None,
                          terminal_token_is_eos=bool(final and final.token in tokenizer.eos_token_ids),
                          terminal_token_id=int(final.token) if final else None,
                          stats=dict(input_tokens=len(request["tokens"]),
                                     generated_tokens=final.generation_tokens if final else None,
                                     wall_seconds=time.perf_counter()-began,
                                     mlx_peak_bytes=mx.get_peak_memory(),
                                     rss_high_water_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
            if spool is None:
                connection.send(dict(identity=request["identity"], fatal=True, error=error))
                return
            try:
                spool.write("terminal", result)
            finally:
                spool.close()
            connection.send(result)
            del cache
            mx.clear_cache()
            if error:
                return


class WorkerClient(HW2WorkerClient):
    def __init__(self, *args, target=model_worker, **kwargs):
        self._closed = False
        super().__init__(*args, target=target, **kwargs)

    def close(self):
        if not self._closed:
            # Never send a shutdown message into a potentially blocked pipe.
            if self.process.is_alive():
                self.process.terminate()
                self.process.join(timeout=2)
            if self.process.is_alive():
                self.process.kill()
                self.process.join(timeout=2)
            if self.process.is_alive():
                raise ProducerStillAlive("producer_could_not_be_stopped")
            self.process.join()
            self.connection.close()
            self._closed = True

    def generate(self, bundle, raw_path):
        # Bound the entire IPC exchange, including a blocked send/partial recv.
        began = time.perf_counter()
        done, reply = threading.Event(), {}
        def exchange():
            try:
                self.connection.send(dict(identity=bundle["identity"], tokens=bundle["tokens"], raw_path=str(raw_path)))
                reply["result"] = self.connection.recv()
            except (EOFError, OSError, BrokenPipeError, ValueError) as exc:
                reply["error"] = type(exc).__name__
            finally:
                done.set()
        sender = threading.Thread(target=exchange, daemon=True)
        sender.start()
        try:
            if not done.wait(self.timeout):
                raise WorkerFailure("generation_hard_timeout", dict(deadline_seconds=self.timeout))
            result = reply.get("result")
            if result is None:
                raise WorkerFailure("worker_process_lost", reply)
            if not isinstance(result, dict) or result.get("identity") != bundle["identity"]:
                raise WorkerFailure("worker_attempt_identity_mismatch", dict(worker_reply=result))
            if result.get("fatal") or result.get("error"):
                raise WorkerFailure("worker_generation_error", dict(worker_reply=result))
            return result
        except BaseException as exc:
            self.close()  # Producer must be dead before parent reads partial spool.
            sender.join(timeout=1)
            if isinstance(exc, WorkerFailure):
                exc.details.update(parent_wall_seconds=time.perf_counter()-began, process_exitcode=self.process.exitcode)
            raise
