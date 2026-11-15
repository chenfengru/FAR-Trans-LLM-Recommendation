"""One persistent MLX worker; parent enforces a hard per-attempt deadline."""
import multiprocessing
from pathlib import Path
import time

from hw2.inference.cohort_journal import WorkerFailure, append_chunk


def model_worker(connection, model_path, template_hash, eos_ids):
    # This function is never called by --check-only or synthetic unit fixtures.
    import hashlib
    import resource
    import mlx.core as mx
    from mlx_lm import load, stream_generate
    from mlx_lm.models.cache import make_prompt_cache
    from mlx_lm.sample_utils import make_sampler, greedy_sampler
    from hw2.inference.run_smoke import deny_evaluation_artifacts
    import sys
    sys.addaudithook(deny_evaluation_artifacts)
    started = time.perf_counter()
    try:
        model, tokenizer = load(model_path, trust_remote_code=False,
                               tokenizer_config={"trust_remote_code":False})
        mx.synchronize()
        if (hashlib.sha256(tokenizer.chat_template.encode()).hexdigest() != template_hash
                or sorted(tokenizer.eos_token_ids) != eos_ids
                or make_sampler(temp=0.0) is not greedy_sampler):
            raise ValueError("Loaded model/tokenizer/sampler contract differs")
        connection.send(dict(type="ready", load_seconds=time.perf_counter()-started,
                             mlx_active_bytes=mx.get_active_memory(),
                             device=mx.device_info()))
    except Exception as error:
        connection.send(dict(type="startup_error", error=type(error).__name__+": "+str(error)))
        return
    while True:
        request = connection.recv()
        if request is None:
            return
        path = Path(request["raw_path"])
        if path.exists():
            connection.send(dict(identity=request["identity"], fatal=True,
                                 error="Raw attempt file already exists"))
            return
        append_chunk(path, dict(type="start", identity=request["identity"]))
        cache = make_prompt_cache(model)
        mx.random.seed(0)
        mx.reset_peak_memory()
        chunks = []
        final = None
        error = None
        began = time.perf_counter()
        first = None
        stream = None
        try:
            stream = stream_generate(model, tokenizer, request["tokens"], max_tokens=512,
                sampler=make_sampler(temp=0.0), prompt_cache=cache, kv_bits=None,
                max_kv_size=None, prefill_step_size=2048, logits_processors=None, draft_model=None)
            for event in stream:
                if first is None:
                    first = time.perf_counter()-began
                chunks.append(event.text)
                append_chunk(path, dict(type="chunk", token=int(event.token), text=event.text))
                final = event
            mx.synchronize()
        except Exception as exc:
            error = type(exc).__name__+": "+str(exc)
        finally:
            if stream is not None:
                stream.close()
        result = dict(identity=request["identity"], raw_response="".join(chunks),
            error=error, finish_reason=final.finish_reason if final else None,
            terminal_token_is_eos=bool(final and final.token in tokenizer.eos_token_ids),
            stats=dict(input_tokens=len(request["tokens"]),
                generated_tokens=final.generation_tokens if final else None,
                time_to_first_response_seconds=first, wall_seconds=time.perf_counter()-began,
                prompt_seconds=final.prompt_tokens/final.prompt_tps if final else None,
                generation_seconds=final.generation_tokens/final.generation_tps if final else None,
                mlx_peak_bytes=mx.get_peak_memory(),
                rss_high_water_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
        append_chunk(path, dict(type="end", identity=request["identity"],
                               stats=result["stats"], error=error))
        connection.send(result)
        del cache
        mx.clear_cache()
        if error:
            return  # Parent seals failure and stops; restart is explicit on resume.


class WorkerClient:
    def __init__(self, model_path="", template_hash="", eos_ids=None,
                 timeout=120, startup_timeout=180, target=model_worker):
        context = multiprocessing.get_context("spawn")
        self.connection, child = context.Pipe()
        self.process = context.Process(target=target,
            args=(child, model_path, template_hash, eos_ids))
        self.timeout = timeout
        self.process.start()
        child.close()
        try:
            if not self.connection.poll(startup_timeout):
                raise WorkerFailure("model_startup_timeout")
            self.startup = self.connection.recv()
            if self.startup.get("type") != "ready":
                raise WorkerFailure("model_startup_failed: "+str(self.startup))
        except BaseException:
            self.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def close(self):
        if self.process.is_alive():
            try:
                self.connection.send(None)
            except (BrokenPipeError, EOFError, OSError):
                pass
            self.process.join(timeout=1)
            if self.process.is_alive():
                self.process.terminate()
                self.process.join(timeout=2)
            if self.process.is_alive():
                self.process.kill()
                self.process.join()
        else:
            self.process.join()
        self.connection.close()

    def generate(self, bundle, raw_path):
        began = time.perf_counter()
        try:
            # No fallback, profile, IDs or labels are supplied to the model worker.
            self.connection.send(dict(identity=bundle["identity"],
                tokens=bundle["tokens"], raw_path=str(raw_path)))
            if not self.connection.poll(self.timeout):
                # Stop the producer before reading/sealing its partial raw spool.
                self.process.terminate()
                self.process.join(timeout=2)
                if self.process.is_alive():
                    self.process.kill()
                    self.process.join()
                raise WorkerFailure("generation_hard_timeout", dict(
                    stats=dict(parent_wall_seconds=time.perf_counter()-began,
                               termination_reason="parent_hard_timeout", generated_tokens=None)))
            result = self.connection.recv()
            if result.get("identity") != bundle["identity"]:
                raise WorkerFailure("worker_attempt_identity_mismatch")
            if result.get("fatal") or result.get("error"):
                raise WorkerFailure("worker_generation_error: "+str(result.get("error")), result)
            return result
        except (EOFError, BrokenPipeError, OSError) as error:
            raise WorkerFailure("worker_process_lost", dict(stats=dict(
                parent_wall_seconds=time.perf_counter()-began,
                termination_reason="worker_process_lost", generated_tokens=None,
                process_exitcode=self.process.exitcode))) from error
