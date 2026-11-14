"""Phase 1B: two synthetic format probes or the same three real smoke users.

No evaluation inputs, no quality metrics, no 100-user generation path.
"""
import argparse
import hashlib
import importlib.metadata
import importlib.util
import json
import os
from pathlib import Path
import resource
import shutil
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from hw2.inference import run_smoke as original
from hw2.inference.format_recovery import CLARIFICATION, REVISION, clarify, synthetic_fixture
from hw2.inference.output_validation import parse_ranking
from hw2.ranking.scoring import rank_top10


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["synthetic", "real"], required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--model-inventory", type=Path, required=True)
    parser.add_argument("--prompt-source", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--synthetic-run", type=Path)
    args = parser.parse_args()
    if os.environ.get("PYTHONHASHSEED") != "0" or os.environ.get("HF_HUB_OFFLINE") != "1":
        parser.error("Require fresh PYTHONHASHSEED=0 and HF_HUB_OFFLINE=1")
    if sys.flags.optimize:
        parser.error("Do not disable verification assertions")
    output = args.output_dir.resolve()
    if not output.is_relative_to(ROOT / "outputs") or output.exists():
        parser.error("Use a fresh ignored output directory")
    if shutil.disk_usage(ROOT).free < 5 * 1024**3:
        parser.error("Need five GiB disk headroom")
    sys.addaudithook(original.deny_evaluation_artifacts)
    if original.sha(args.prompt_source) != original.PROMPT_SHA:
        raise ValueError("Shared feature prompt source differs")
    spec = importlib.util.spec_from_file_location("shared_feature_prompt", args.prompt_source)
    shared = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(shared)
    settings = dict(original.SETTINGS)
    format_hash = hashlib.sha256(CLARIFICATION.encode()).hexdigest()
    source_hash = original.sha(Path(__file__))
    format_source_hash = original.sha(ROOT / "hw2/inference/format_recovery.py")
    if args.mode == "synthetic":
        ids, rows = synthetic_fixture()
        entries = [dict(candidate_ids=ids, feature_rows=rows, variant=v)
                   for v in ("original", REVISION)]
    else:
        if not all((args.baseline, args.manifest, args.synthetic_run)):
            parser.error("Real mode requires baseline, manifest and passing synthetic run")
        previous = json.loads((args.synthetic_run / "summary.json").read_text())
        prior_contract = json.loads((args.synthetic_run / "contract.json").read_text())
        if (previous["mode"] != "synthetic" or not previous["attempts"][1]["valid"]
                or prior_contract["clarification_sha256"] != format_hash
                or prior_contract["adapter_sha256"] != source_hash
                or prior_contract["format_source_sha256"] != format_source_hash):
            raise ValueError("Exact corrected configuration must pass synthetic validation first")
        selected, shared = original.load_inputs(args.baseline, args.manifest, args.prompt_source)
        entries = [dict(e, variant=REVISION) for e in selected]
    inventory = json.loads(args.model_inventory.read_text())
    if inventory["revision"] != original.REVISION or inventory["repo"] != original.MODEL_REPO:
        raise ValueError("Wrong model snapshot")
    for name, metadata in inventory["files"].items():
        if original.sha(args.model / name) != metadata["sha256"]:
            raise ValueError("Snapshot file mismatch")
    if original.sha(args.model / "model.safetensors") != original.WEIGHT_SHA:
        raise ValueError("Weights differ")
    output.mkdir(parents=True, exist_ok=False)
    original.save(output / "selection.json", dict(mode=args.mode,
        policy="two predefined synthetic variants" if args.mode == "synthetic" else "same frozen manifest indices 0,1,2",
        selected_indices=[0,1,2] if args.mode == "real" else None,
        user_ids=[e["user_id"] for e in entries] if args.mode == "real" else None))
    import mlx.core as mx
    from mlx_lm import load, stream_generate
    from mlx_lm.models.cache import make_prompt_cache
    from mlx_lm.sample_utils import greedy_sampler, make_sampler
    if make_sampler(temp=0.0) is not greedy_sampler:
        raise ValueError("Greedy sampler not active")
    start = time.perf_counter()
    model, tokenizer = load(str(args.model.resolve()), trust_remote_code=False,
                            tokenizer_config={"trust_remote_code": False})
    mx.synchronize()
    load_seconds = time.perf_counter()-start
    snapshot_template = json.loads((args.model / "tokenizer_config.json").read_text())["chat_template"]
    if tokenizer.chat_template != snapshot_template:
        raise ValueError("Chat template differs from pinned snapshot")
    if tokenizer.convert_tokens_to_ids("<|im_end|>") not in tokenizer.eos_token_ids:
        raise ValueError("Missing Qwen end-of-turn token")
    prepared = []
    for e in entries:
        payload = shared.build_feature_prompt(e["candidate_ids"], e["feature_rows"])
        prompt = clarify(payload) if e["variant"] == REVISION else payload
        if not prompt.startswith(payload):
            raise ValueError("Feature payload changed")
        rendered = tokenizer.apply_chat_template([dict(role="user", content=prompt)],
                                                 tokenize=False, add_generation_prompt=True)
        if (rendered.count(prompt) != 1 or rendered.count("<|im_start|>") != 3
                or not rendered.endswith("<|im_start|>assistant\n")):
            raise ValueError("Unexpected chat wrapping")
        tokens = tokenizer.encode(rendered, add_special_tokens=False)
        if len(tokens)+512 > 8192:
            raise ValueError("Context overflow")
        prepared.append((prompt, rendered, tokens))
    contract = dict(mode=args.mode, prompt_revision=REVISION,
        clarification_sha256=format_hash, clarification=CLARIFICATION,
        adapter_sha256=source_hash, format_source_sha256=format_source_hash,
        parser_sha256=original.sha(ROOT/"hw2/inference/output_validation.py"),
        dependency_lock_sha256=original.sha(ROOT/"hw2/inference/requirements-mlx-py312-macos.lock"),
        model_repo=original.MODEL_REPO, model_revision=original.REVISION, model_inventory=inventory,
        prompt_source_sha256=original.PROMPT_SHA, settings=settings, python=sys.version,
        packages={d.metadata["Name"]:d.version for d in importlib.metadata.distributions()},
        rendered_prompt_sha256=[hashlib.sha256(p[1].encode()).hexdigest() for p in prepared],
        template_sha256=hashlib.sha256(snapshot_template.encode()).hexdigest(),
        eos_token_ids=sorted(tokenizer.eos_token_ids), add_generation_prompt=True,
        greedy_sampler_verified=True, no_evaluation_inputs=True,
        manifest_sha256=original.MANIFEST_SHA if args.mode=="real" else None)
    original.save(output / "contract.json", contract)  # Freeze before any generation.
    results = []
    whole_start = time.perf_counter()
    for index, (entry, prepared_prompt) in enumerate(zip(entries, prepared)):
        prompt, rendered, tokens = prepared_prompt
        cache = make_prompt_cache(model)
        mx.random.seed(0)
        mx.reset_peak_memory()
        chunks, generated_ids = [], []
        final = None
        error = None
        first_seconds = None
        started = time.perf_counter()
        try:
            stream = stream_generate(model, tokenizer, tokens, max_tokens=512,
                sampler=make_sampler(temp=0.0), prompt_cache=cache, kv_bits=None,
                max_kv_size=None, prefill_step_size=2048, logits_processors=None, draft_model=None)
            try:
                for event in stream:
                    if first_seconds is None:
                        first_seconds = time.perf_counter()-started
                    chunks.append(event.text)
                    generated_ids.append(int(event.token))
                    final = event
                    if time.perf_counter()-started > 120:
                        raise TimeoutError("Token-boundary deadline")
            finally:
                stream.close()
            mx.synchronize()
        except Exception as exc:
            error = type(exc).__name__ + ": " + str(exc)
        elapsed = time.perf_counter()-started
        raw = "".join(chunks)
        decoded = tokenizer.decode([t for t in generated_ids if t not in tokenizer.eos_token_ids])
        ranking = None
        if not error:
            try:
                if final is None or final.finish_reason != "stop":
                    raise ValueError("Generation did not reach EOS")
                ranking = parse_ranking(raw, entry["candidate_ids"])
            except ValueError as exc:
                error = str(exc)
        valid = error is None
        fallback = None
        if not valid and args.mode == "real":
            ranking = rank_top10(entry["candidate_ids"], entry["feature_rows"])
            fallback = "deterministic_control"
        record = dict(index=index, variant=entry["variant"], valid=valid, failed=not valid,
            repaired=False, fallback=fallback, error=error, input_tokens=len(tokens),
            generated_tokens=final.generation_tokens if final else len(generated_ids),
            non_eos_tokens=sum(t not in tokenizer.eos_token_ids for t in generated_ids),
            finish_reason=final.finish_reason if final else None,
            terminal_token_is_eos=bool(generated_ids and generated_ids[-1] in tokenizer.eos_token_ids),
            truncated=bool(final and final.finish_reason=="length"),
            continuation_decode_matches_raw=decoded==raw,
            prompt_seconds=final.prompt_tokens/final.prompt_tps if final else None,
            generation_seconds=final.generation_tokens/final.generation_tps if final else None,
            first_response_seconds=first_seconds, wall_seconds=elapsed,
            mlx_peak_bytes=mx.get_peak_memory(),
            rss_high_water_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        original.save(output / f"attempt-{index}.json", dict(**record,
            user_id=entry.get("user_id"), candidate_ids=entry["candidate_ids"],
            feature_rows=entry["feature_rows"], prompt=prompt, rendered_prompt=rendered,
            raw_response=raw, generated_token_ids=generated_ids, final_ranked_ids=ranking))
        results.append(record)
        print(json.dumps(record), flush=True)
        del cache
        mx.clear_cache()
    summary = dict(mode=args.mode, model_load_seconds=load_seconds,
        attempts=results, valid_outputs=sum(r["valid"] for r in results),
        failures=sum(r["failed"] for r in results), repairs=0,
        fallbacks=sum(r["fallback"] is not None for r in results),
        wall_seconds=time.perf_counter()-whole_start, free_disk_bytes=shutil.disk_usage(ROOT).free,
        no_future_labels_loaded=True, no_quality_evaluation=True)
    original.save(output / "summary.json", summary)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
