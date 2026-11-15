"""Phase-1 only: real MLX inference for the first three frozen manifest users.

Does not read transactions, truth, predictions, per_user.csv or evaluation metrics.
Raw prompts/responses and routing identifiers must remain under ignored outputs.
No API for a 100-user run is provided in this phase.
"""
import argparse
import hashlib
import importlib.metadata
import importlib.util
import json
import os
import platform
from pathlib import Path
import resource
import shutil
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from hw2.inference.output_validation import parse_ranking
from hw2.ranking.scoring import rank_top10, score_candidate_rows

REVISION = "c26a38f6a37d0a51b4e9a1eb3026530fa35d9fed"
MODEL_REPO = "mlx-community/Qwen2.5-7B-Instruct-4bit"
MANIFEST_SHA = "fa5649afdf938ebb3a68447cc7e9fe4027c11df3ee1c3fb9b41cca25b7901be6"
PROTOCOL_SHA = "50efd4aeb415ba6f0c66dd0793a7c2033cdc32a42b86b58eebbca3e81eaf3417"
CONTEXT_SHA = "dec2d41c4ff52072b4f548102c102f0aacc743466204ccdf627f58f90e75427d"
PROMPT_SHA = "068edab61bdd6f9eb3bf10d926a8f690321bfdd8c1df043e06b04d2c8c19694b"
WEIGHT_SHA = "86110f368236b53cf4c2336f991a85703b17bcc60bb75f292b4002ec0219f071"
SETTINGS = dict(temperature=0.0, max_tokens=512, seed=0, batch_size=1,
                prefill_step_size=2048, kv_cache="fresh unquantized cache per user",
                attempts_per_user=1, per_user_deadline_seconds=120)


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(4*1024*1024), b""):
            h.update(block)
    return h.hexdigest()


def save(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def load_inputs(baseline, manifest_path, prompt_path):
    if sha(manifest_path) != MANIFEST_SHA or sha(prompt_path) != PROMPT_SHA:
        raise ValueError("Frozen manifest or shared prompt source differs")
    protocol = json.loads((baseline / "protocol.json").read_text())
    body = {k:v for k,v in protocol.items() if k != "protocol_hash"}
    digest = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    if digest != PROTOCOL_SHA or protocol["protocol_hash"] != PROTOCOL_SHA:
        raise ValueError("Protocol differs")
    if sha(baseline / "contexts.jsonl") != CONTEXT_SHA:
        raise ValueError("Frozen context bytes differ")
    # Only candidate IDs are extracted; no profiles/history text enter prompts.
    pools = [(c["user_id"], [a["id"] for a in c["candidate_assets"]])
             for c in map(json.loads, (baseline / "contexts.jsonl").read_text().splitlines())]
    manifest = json.loads(manifest_path.read_text())
    if manifest["protocol_hash"] != PROTOCOL_SHA or manifest["cutoff_exclusive"] != protocol["cutoff"]:
        raise ValueError("Manifest protocol/cutoff differs")
    if manifest["schema_version"] != 1 or len(manifest["users"]) != 100:
        raise ValueError("Invalid manifest version/cohort")
    if [e["user_id"] for e in manifest["users"]] != protocol["users"]:
        raise ValueError("User order differs")
    if [(e["user_id"], e["candidate_ids"]) for e in manifest["users"]] != pools:
        raise ValueError("Ordered candidate pools differ")
    for entry in manifest["users"]:
        score_candidate_rows(entry["candidate_ids"], entry["feature_rows"])
    spec = importlib.util.spec_from_file_location("shared_feature_prompt", prompt_path)
    shared = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(shared)
    for entry in manifest["users"]:
        prompt = shared.build_feature_prompt(entry["candidate_ids"], entry["feature_rows"])
        transmitted = json.loads(prompt.split("Rows:\n", 1)[1])
        expected = [[r[k] for k in shared.FEATURE_FIELDS] for r in entry["feature_rows"]]
        if transmitted != expected:
            raise ValueError("Feature prompt changes numerical input")
    return manifest["users"][:3], shared


def deny_evaluation_artifacts(event, args):
    """Fail closed if this smoke process attempts to open label/evaluation files."""
    if event == "open" and isinstance(args[0], (str, bytes)):
        name = Path(os.fsdecode(args[0])).name
        if name in {"transactions.csv", "predictions.csv", "per_user.csv", "metrics.json",
                    "verification-example.json", "verification-summary.json"}:
            raise PermissionError("Evaluation/label artifact access is prohibited in the smoke process")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--prompt-source", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--model-inventory", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    if os.environ.get("PYTHONHASHSEED") != "0" or os.environ.get("HF_HUB_OFFLINE") != "1":
        parser.error("Require fresh PYTHONHASHSEED=0 HF_HUB_OFFLINE=1 process")
    if sys.flags.optimize:
        parser.error("Do not use optimized Python for verification")
    output = args.output_dir.resolve()
    if not output.is_relative_to(ROOT / "outputs"):
        parser.error("Private smoke artifacts must stay beneath ignored outputs")
    sys.addaudithook(deny_evaluation_artifacts)
    entries, shared = load_inputs(args.baseline, args.manifest, args.prompt_source)
    inventory = json.loads(args.model_inventory.read_text())
    if inventory["revision"] != REVISION or inventory["repo"] != MODEL_REPO:
        raise ValueError("Unexpected model snapshot")
    for name, item in inventory["files"].items():
        if sha(args.model / name) != item["sha256"]:
            raise ValueError(f"Model file differs: {name}")
    if sha(args.model / "model.safetensors") != WEIGHT_SHA:
        raise ValueError("Pinned weights differ")
    if shutil.disk_usage(ROOT).free < 5 * 1024**3:
        raise RuntimeError("Need at least five GiB free before loading the model")
    output.mkdir(parents=True, exist_ok=False)
    save(output / "selection.json", dict(policy="first three manifest users, zero-based indices 0,1,2; selected before inference",
         indices=[0,1,2], user_ids=[e["user_id"] for e in entries], manifest_sha256=MANIFEST_SHA))
    import mlx.core as mx
    from mlx_lm import load, stream_generate
    from mlx_lm.models.cache import make_prompt_cache
    from mlx_lm.sample_utils import make_sampler
    from mlx.utils import tree_flatten
    packages = {d.metadata["Name"]: d.version for d in importlib.metadata.distributions()}
    load_start = time.perf_counter()
    model, tokenizer = load(str(args.model.resolve()), tokenizer_config={"trust_remote_code": False},
                            trust_remote_code=False)
    mx.eval([v for _, v in tree_flatten(model.parameters())])
    mx.synchronize()
    load_seconds = time.perf_counter() - load_start
    load_info = dict(model_load_success=True, model_load_seconds=load_seconds,
                     device_info=mx.device_info(), mlx_active_bytes=mx.get_active_memory(),
                     mlx_peak_bytes=mx.get_peak_memory(),
                     process_max_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    save(output / "model-load.json", load_info)
    prompts = []
    for entry in entries:
        payload = shared.build_feature_prompt(entry["candidate_ids"], entry["feature_rows"])
        rendered = tokenizer.apply_chat_template([{"role":"user", "content":payload}],
                                                 tokenize=False, add_generation_prompt=True)
        tokens = tokenizer.encode(rendered, add_special_tokens=False)
        if len(tokens) + 512 > 8192:
            raise ValueError("Working context budget exceeded; no truncation allowed")
        prompts.append((payload, rendered, tokens))
    contract = dict(model_repo=MODEL_REPO, model_revision=REVISION,
                    model_inventory=inventory, settings=SETTINGS, python=sys.version,
                    platform=platform.platform(), hardware=mx.device_info(),
                    packages=packages, manifest_sha256=MANIFEST_SHA, protocol_hash=PROTOCOL_SHA,
                    prompt_source_sha256=PROMPT_SHA, adapter_sha256=sha(Path(__file__)),
                    parser_sha256=sha(ROOT/"hw2/inference/output_validation.py"),
                    dependency_lock_sha256=sha(ROOT/"hw2/inference/requirements-mlx-py312-macos.lock"),
                    scoring_sha256=sha(ROOT/"hw2/ranking/scoring.py"),
                    chat_template_sha256=hashlib.sha256(tokenizer.chat_template.encode()).hexdigest(),
                    rendered_prompt_sha256=[hashlib.sha256(p[1].encode()).hexdigest() for p in prompts],
                    selected_indices=[0,1,2], no_labels_loaded=True,
                    label_artifact_open_guard=True)
    save(output / "frozen-run-contract.json", contract)
    (output / "chat-template.txt").write_text(tokenizer.chat_template)
    public_results = []
    whole_start = time.perf_counter()
    for index, (entry, prompt) in enumerate(zip(entries, prompts)):
        payload, rendered, tokens = prompt
        save(output / f"input-{index}.json", dict(user_id=entry["user_id"], payload=payload,
                                                 rendered_prompt=rendered, input_tokens=len(tokens)))
        cache = make_prompt_cache(model)
        mx.random.seed(0)
        mx.reset_peak_memory()
        start = time.perf_counter()
        first_token_seconds = None
        chunks, token_ids = [], []
        final = None
        error = None
        try:
            stream = stream_generate(model, tokenizer, tokens, max_tokens=512,
                     sampler=make_sampler(temp=0.0), prompt_cache=cache,
                     prefill_step_size=2048, logits_processors=None, kv_bits=None,
                     max_kv_size=None, draft_model=None)
            try:
                for response in stream:
                    if first_token_seconds is None:
                        first_token_seconds = time.perf_counter()-start
                    chunks.append(response.text)
                    token_ids.append(int(response.token))
                    final = response
                    if time.perf_counter()-start > 120:
                        raise TimeoutError("120s deadline exceeded at token boundary")
            finally:
                stream.close()
            mx.synchronize()
        except Exception as exc:
            error = type(exc).__name__ + ": " + str(exc)
        elapsed = time.perf_counter()-start
        raw = "".join(chunks)
        truncated = final is not None and final.finish_reason == "length"
        ranking = None
        if error is None:
            try:
                if truncated:
                    raise ValueError("Generation reached token limit")
                ranking = parse_ranking(raw, entry["candidate_ids"])
                shared.wrap_ranker_response(entry["user_id"], PROTOCOL_SHA, ranking, entry["candidate_ids"])
            except ValueError as exc:
                error = type(exc).__name__ + ": " + str(exc)
        valid = error is None
        if not valid:
            ranking = rank_top10(entry["candidate_ids"], entry["feature_rows"])
        prompt_seconds = final.prompt_tokens/final.prompt_tps if final is not None and final.prompt_tps else None
        generation_seconds = final.generation_tokens/final.generation_tps if final is not None and final.generation_tps else None
        result = dict(index=index, input_tokens=len(tokens), generated_tokens_backend=final.generation_tokens if final else len(token_ids),
                      output_non_eos_tokens=sum(t not in tokenizer.eos_token_ids for t in token_ids),
                      time_to_first_response_seconds=first_token_seconds,
                      backend_prompt_seconds=prompt_seconds, backend_generation_seconds=generation_seconds,
                      wall_inference_seconds=elapsed, finish_reason=final.finish_reason if final else None,
                      truncated=truncated, valid=valid, failed=not valid, repaired=False,
                      fallback=None if valid else "deterministic_control", error=error,
                      mlx_peak_bytes=mx.get_peak_memory(), mlx_active_bytes=mx.get_active_memory(),
                      process_max_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        save(output / f"attempt-{index}.json", dict(user_id=entry["user_id"], raw_response=raw,
             generated_token_ids=token_ids, final_ranked_ids=ranking, **result))
        public_results.append(result)
        print(json.dumps(result), flush=True)
        del cache
        mx.clear_cache()
    summary = dict(scope="exactly three real generations; no quality evaluation",
                   selection="first three users in frozen manifest order, selected before inference",
                   users_attempted=len(public_results), valid_outputs=sum(r["valid"] for r in public_results),
                   failures=sum(r["failed"] for r in public_results),
                   repairs=0, fallbacks=sum(r["fallback"] is not None for r in public_results),
                   model_load=load_info, wall_three_users_seconds=time.perf_counter()-whole_start,
                   per_user=public_results, no_future_labels_loaded=True, no_ndcg_calculated=True)
    save(output / "smoke-summary.json", summary)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
