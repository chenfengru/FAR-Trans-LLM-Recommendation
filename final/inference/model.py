"""Lazy local-only MLX adapter, following HW2/HW3 fresh-cache/greedy policy."""
import hashlib
import os
from pathlib import Path
import time

SETTINGS = dict(seed=0, temperature=0.0, max_tokens=512, prefill_step_size=2048,
                enable_thinking=False, kv_bits=None, max_kv_size=None)


class Model:
    def __init__(self, snapshot):
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"
        path = Path(snapshot).expanduser().resolve(strict=True)
        if not (path / "config.json").is_file():
            raise ValueError("Local model directory required")
        import mlx.core as mx
        from mlx_lm import load
        began = time.perf_counter()
        self.model, self.tokenizer = load(str(path),
                                         tokenizer_config={"trust_remote_code": False})
        mx.synchronize()
        self.provenance = dict(snapshot_path=str(path), revision=path.name,
            load_seconds=time.perf_counter()-began, device=mx.device_info(),
            chat_template_sha256=hashlib.sha256(self.tokenizer.chat_template.encode()).hexdigest(),
            tokenizer_identity=str(getattr(self.tokenizer, "name_or_path", path)),
            eos_token_ids=sorted(self.tokenizer.eos_token_ids),
            integrity="directory identity only; weights not cryptographically verified",
            config_sha256=hashlib.sha256((path / "config.json").read_bytes()).hexdigest())

    def generate(self, prompt, progress=lambda update: None):
        import mlx.core as mx
        from mlx_lm import stream_generate
        from mlx_lm.models.cache import make_prompt_cache
        from mlx_lm.sample_utils import make_sampler
        tokens = self.tokenizer.apply_chat_template(
            [{"role": "user", "content": prompt}], tokenize=True,
            add_generation_prompt=True, enable_thinking=False)
        mx.random.seed(SETTINGS["seed"])
        began = time.perf_counter()
        chunks, last = [], None
        # Bind the actual child-side token IDs after Qwen's chat template,
        # without publishing the potentially sensitive rendered prompt.
        import json
        rendered_token_ids = [int(token) for token in tokens]
        token_sha256 = hashlib.sha256(json.dumps(
            rendered_token_ids, separators=(",", ":")).encode("utf-8")).hexdigest()
        progress(dict(input_tokens=len(tokens), rendered_token_ids_sha256=token_sha256))
        stream = stream_generate(self.model, self.tokenizer, tokens,
            max_tokens=SETTINGS["max_tokens"], sampler=make_sampler(temp=0.0),
            prompt_cache=make_prompt_cache(self.model), kv_bits=None, max_kv_size=None,
            prefill_step_size=SETTINGS["prefill_step_size"])
        original_error = None
        try:
            for event in stream:
                chunks.append(event.text)
                last = event
                progress(dict(raw="".join(chunks), finish_reason=event.finish_reason,
                              eos_observed=event.token in self.tokenizer.eos_token_ids,
                              generated_tokens=event.generation_tokens,
                              runtime_seconds=time.perf_counter()-began))
        except BaseException as exc:
            original_error = exc
            raise
        finally:
            try:
                stream.close()
            except BaseException as cleanup_error:
                if original_error is None:
                    raise
                try:
                    progress(dict(cleanup_error=type(cleanup_error).__name__ + ": " + str(cleanup_error)))
                except Exception:
                    pass  # Preserve the original error even if evidence storage also fails.
        mx.synchronize()
        complete = bool(last and last.finish_reason == "stop"
                        and last.token in self.tokenizer.eos_token_ids)
        return dict(raw="".join(chunks), complete=complete,
                    finish_reason=last.finish_reason if last else None,
                    eos_observed=last.token in self.tokenizer.eos_token_ids if last else None,
                    input_tokens=len(tokens), generated_tokens=last.generation_tokens if last else 0,
                    runtime_seconds=time.perf_counter()-began)
