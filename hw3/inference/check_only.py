"""Check-only HW3 Qwen inference preflight. Never loads or generates with a model.

Inputs were prepared from historical-only PR #19 manifests. This program verifies
their local integrity, exact A0/A1 prompt parity, the real local tokenizer,
chat-template rendering, token budgets, model inventory and version pins.

No attempts, future labels, model responses, retries, Qwen weight loading,
MLX memory allocation, output directories or private per-user logs are created.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import sys

from hw2.ranking.scoring import rank_top10
from hw3.handoff.normalized_inputs import (
    INPUT_SCHEMA, SETTINGS_SCHEMA, canonical, digest, validate_settings,
)
from hw3.id_swap.prompt_adapter import build_prompt_pair
from hw3.id_swap.aliases import mapping_sha256

ROOT = Path(__file__).resolve().parents[2]
MODEL_CONFIG = ROOT / "hw2/inference/frozen_phase1b.json"
CHAT_TEMPLATE = ROOT / "hw2/inference/qwen_chat_template.jinja"
CORE_PACKAGES = ("mlx", "mlx-lm", "transformers", "tokenizers")


def sha_file(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as source:
        for block in iter(lambda: source.read(4 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read_pinned_json(path: Path, expected_sha256: str) -> dict:
    if type(expected_sha256) is not str or len(expected_sha256) != 64:
        raise ValueError("Missing exact file checksum")
    raw = Path(path).read_bytes()
    if digest(raw) != expected_sha256:
        raise ValueError("Pinned file checksum mismatch")
    value = json.loads(raw)
    if type(value) is not dict:
        raise ValueError("Expected JSON object")
    return value


def check_historical_envelope(
    inputs: dict, settings: dict, *, permutation_seed: int
) -> list[tuple[str, str, str]]:
    """Validate all original 50-row historical/prompt bindings without Yuqi's code.

    Returns private (user_id, arm_name, prompt) triples in stable interleaved
    user/A0/A1 order. The caller must NEVER print or commit the triples.
    """
    validate_settings(settings)
    if type(permutation_seed) is not int or permutation_seed < 0:
        raise ValueError("A1 permutation seed must be pinned")
    if type(inputs) is not dict or set(inputs) != {"schema", "protocol", "users"}:
        raise ValueError("Unexpected normalized envelope fields")
    if inputs["schema"] != INPUT_SCHEMA:
        raise ValueError("Unsupported input schema")
    protocol = inputs["protocol"]
    expected = {"protocol_hash", "cutoff", "end_exclusive", "users",
                "eligible_assets", "candidate_count", "k", "exclude_seen"}
    if type(protocol) is not dict or set(protocol) != expected:
        raise ValueError("Unexpected normalized protocol")
    from datetime import date
    try:
        a = date.fromisoformat(protocol["cutoff"])
        b = date.fromisoformat(protocol["end_exclusive"])
        if (str(a) != protocol["cutoff"] or str(b) != protocol["end_exclusive"]
                or b <= a):
            raise ValueError("Invalid historical interval")
    except (TypeError, ValueError) as exc:
        raise ValueError("Invalid exact ISO historical interval") from exc
    users, assets = protocol["users"], protocol["eligible_assets"]
    if (type(users) is not list or not users or any(type(u) is not str or not u for u in users)
            or len(set(users)) != len(users) or type(assets) is not list
            or len(assets) < 50 or any(type(a) is not str or not a for a in assets)
            or assets != sorted(set(assets))
            or type(protocol["candidate_count"]) is not int or protocol["candidate_count"] != 50
            or type(protocol["k"]) is not int or protocol["k"] != 10
            or protocol["exclude_seen"] is not False):
        raise ValueError("Invalid frozen cohort or candidate contract")
    frozen = inputs["users"]
    if (type(frozen) is not list or [r.get("user_id") for r in frozen] != users):
        raise ValueError("User membership/order differs from frozen protocol")
    setting_pin = digest(canonical(settings))
    result = []
    for row in frozen:
        if type(row) is not dict or set(row) != {
            "user_id", "candidate_ids", "feature_rows", "control_asset_ids", "arms"
        }:
            raise ValueError("Unexpected frozen user fields")
        candidates, features, arms = row["candidate_ids"], row["feature_rows"], row["arms"]
        if (type(candidates) is not list or len(candidates) != 50
                or len(set(candidates)) != 50 or not set(candidates) <= set(assets)
                or type(arms) is not dict or set(arms) != {"A0", "A1"}):
            raise ValueError("Frozen candidate or arm binding differs")
        if row["control_asset_ids"] != rank_top10(candidates, features):
            raise ValueError("Deterministic Control differs; fallback must use asset IDs")
        # The A1 seed is a proposal, explicitly provided by the producer;
        # this check obtains it separately rather than inferring from shuffled IDs.
        # It is validated below by the exact recorded arm assignment, not regenerated.
        if type(arms["A1"].get("aliases_by_position")) is not list:
            raise ValueError("Missing A1 alias assignment")
        from hw3.id_swap.aliases import AliasAssignment
        expected_a0_arm, expected_a1_arm = build_prompt_pair(
            candidates, features, permutation_seed=permutation_seed)
        expected_a0 = expected_a0_arm.assignment.aliases_by_position
        a1_labels = list(expected_a1_arm.assignment.aliases_by_position)
        if arms["A1"]["aliases_by_position"] != a1_labels:
            raise ValueError("A1 binding differs from provenance-pinned permutation seed")
        # Reconstruct prompt text from the pinned row/alias assignments, not
        # from any claimed metadata or supplied model-validity flag.
        from hw3.id_swap.aliases import alias_feature_rows
        from hw2.ranking.features import build_feature_prompt, validate_feature_rows
        from hw2.inference.format_recovery import clarify
        original_rows = validate_feature_rows(candidates, features)
        prefixes, suffixes = set(), set()
        for arm_name, labels in (("A0", list(expected_a0)), ("A1", a1_labels)):
            arm = arms[arm_name]
            if type(arm) is not dict or set(arm) != {
                "candidate_ids", "aliases_by_position", "mapping_sha256",
                "settings_sha256", "feature_payload", "prompt"
            }:
                raise ValueError("Unexpected arm fields")
            if arm["candidate_ids"] != candidates or arm["aliases_by_position"] != labels:
                raise ValueError("Candidate/alias order changed")
            if arm["settings_sha256"] != setting_pin:
                raise ValueError("Model/settings pin differs from supplied preimage")
            assignment = AliasAssignment(tuple(candidates), tuple(labels))
            if arm["mapping_sha256"] != mapping_sha256(assignment):
                raise ValueError("Frozen alias mapping hash mismatch")
            payload = build_feature_prompt(labels, alias_feature_rows(assignment, original_rows))
            prompt = clarify(payload)
            if arm["feature_payload"] != payload or arm["prompt"] != prompt:
                raise ValueError("Prompt changed beyond the intended alias binding")
            prefixes.add(payload.split("Rows:\n", 1)[0])
            suffixes.add(prompt[len(payload):])
            result.append((row["user_id"], arm_name, prompt))
        if len(prefixes) != 1 or len(suffixes) != 1:
            raise ValueError("A0/A1 instruction or output suffix parity failed")
    return result


def check_input_provenance(inputs: dict, settings: dict, provenance: dict,
                           *, settings_file_sha256: str) -> int:
    """Verify the PR #19 canonical input seal and exact selected A1 seed."""
    if type(provenance) is not dict or provenance.get("schema") != "hw3-independent-inputs-provenance-v1":
        raise ValueError("Unexpected PR #19 input provenance")
    if (provenance.get("inputs_sha256") != digest(canonical(inputs))
            or provenance.get("settings_preimage_sha256") != digest(canonical(settings))
            or provenance.get("settings_file_sha256") != settings_file_sha256
            or provenance.get("protocol_hash") != inputs["protocol"]["protocol_hash"]
            or provenance.get("users") != len(inputs["users"])
            or provenance.get("candidate_rows") != len(inputs["users"]) * 50
            or provenance.get("contains_labels") is not False
            or provenance.get("contains_model_attempts") is not False):
        raise ValueError("PR #19 inputs/settings/protocol provenance differs")
    seed = provenance.get("permutation_seed")
    if type(seed) is not int or seed < 0:
        raise ValueError("PR #19 A1 seed is not pinned")
    return seed


def check_config(settings: dict, frozen_config: dict, runner_source: Path) -> dict:
    """Check planned settings against the unchanged HW2 MLX baseline.

    This checks the *claimed* runner source file, not whether future inference
    actually executes it. A separate model worker must attest to that.
    """
    validate_settings(settings)
    inventory = frozen_config["model_inventory"]
    if (settings["schema"] != SETTINGS_SCHEMA
            or settings["model_repo"] != inventory["repo"]
            or settings["model_revision"] != inventory["revision"]
            or settings["generation"] != frozen_config["settings"]):
        raise ValueError("Model or generation settings differ from frozen HW2")
    if (settings["model_inventory_sha256"] != digest(canonical(inventory))
            or settings["tokenizer_sha256"] != inventory["files"]["tokenizer.json"]["sha256"]
            or settings["chat_template_sha256"] != frozen_config["chat_template_sha256"]
            or settings["runner_source_sha256"] != sha_file(runner_source)):
        raise ValueError("Model/config/template/source pin mismatch")
    if sha_file(CHAT_TEMPLATE) != frozen_config["chat_template_sha256"]:
        raise ValueError("Local chat template differs from pinned HW2 template")
    return inventory


def check_model_inventory(model_dir: Path, inventory: dict) -> int:
    """Verify actual model file bytes, including weights, without importing MLX."""
    model_dir = Path(model_dir).resolve(strict=True)
    count = 0
    for filename, info in inventory["files"].items():
        path = model_dir / filename
        if not path.is_file() or path.stat().st_size != info["bytes"]:
            raise ValueError("Model file absent or byte length differs")
        if sha_file(path) != info["sha256"]:
            raise ValueError("Model file checksum differs")
        count += 1
    return count


def render_token_plan(
    prompts: list[tuple[str, str, str]], tokenizer, *,
    reserved_generation_tokens: int = 512, context_limit: int = 8192,
) -> dict:
    """Dry-run chat template render and token-budget validation only."""
    if (type(reserved_generation_tokens) is not int or reserved_generation_tokens <= 0
            or type(context_limit) is not int or context_limit <= reserved_generation_tokens):
        raise ValueError("Invalid model context budget")
    if type(prompts) is not list or not prompts:
        raise ValueError("Empty prompt plan")
    observations = []
    arm_counts = {"A0": 0, "A1": 0}
    for user_id, arm, prompt in prompts:
        if (type(user_id) is not str or arm not in arm_counts or type(prompt) is not str):
            raise ValueError("Invalid private prompt plan")
        rendered = tokenizer.apply_chat_template(
            [{"role": "user", "content": prompt}], tokenize=False,
            add_generation_prompt=True)
        tokens = tokenizer.encode(rendered, add_special_tokens=False)
        if not isinstance(rendered, str) or not isinstance(tokens, (list, tuple)):
            raise ValueError("Unexpected tokenizer output")
        if len(tokens) + reserved_generation_tokens > context_limit:
            raise ValueError("Prompt exceeds context limit; never truncate candidates")
        observations.append((user_id, arm, len(tokens), digest(rendered.encode("utf-8"))))
        arm_counts[arm] += 1
    if arm_counts["A0"] != arm_counts["A1"] or arm_counts["A0"] * 2 != len(prompts):
        raise ValueError("A0/A1 prompt count differs")
    return {
        "users": arm_counts["A0"],
        "arms": arm_counts,
        "prompt_count": len(prompts),
        "candidate_rows": arm_counts["A0"] * 50,
        "min_input_tokens": min(v[2] for v in observations),
        "max_input_tokens": max(v[2] for v in observations),
        "reserved_generation_tokens": reserved_generation_tokens,
        "context_limit": context_limit,
        "ordered_private_render_digest": digest(canonical(observations)),
        "model_loaded": False, "generation_calls": 0,
        "label_inputs_opened": False,
    }


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--inputs", type=Path, required=True)
    p.add_argument("--inputs-sha256", required=True)
    p.add_argument("--settings-preimage", type=Path, required=True)
    p.add_argument("--settings-preimage-sha256", required=True)
    p.add_argument("--input-provenance", type=Path, required=True)
    p.add_argument("--input-provenance-sha256", required=True)
    p.add_argument("--runner-source", type=Path, required=True)
    p.add_argument("--model-dir", type=Path, required=True)
    p.add_argument("--frozen-hw2-config", type=Path, default=MODEL_CONFIG)
    args = p.parse_args()
    try:
        if (os.environ.get("PYTHONHASHSEED") != "0"
                or os.environ.get("HF_HUB_OFFLINE") != "1"
                or os.environ.get("TRANSFORMERS_OFFLINE") != "1"
                or sys.flags.optimize):
            raise ValueError("Require offline unoptimized fresh seed-0 process")
        inputs = read_pinned_json(args.inputs, args.inputs_sha256)
        settings = read_pinned_json(args.settings_preimage, args.settings_preimage_sha256)
        provenance = read_pinned_json(args.input_provenance, args.input_provenance_sha256)
        a1_seed = check_input_provenance(
            inputs, settings, provenance,
            settings_file_sha256=args.settings_preimage_sha256)
        config = json.loads(args.frozen_hw2_config.read_bytes())
        if (settings["python_version"] != platform.python_version()
                or settings["python_version"] != config["python_version"]):
            raise ValueError("Inference interpreter version differs from frozen Qwen")
        packages = {name: importlib.metadata.version(name) for name in CORE_PACKAGES}
        if any(packages[name] != config["packages"][name] for name in CORE_PACKAGES):
            raise ValueError("Core model dependency versions differ")
        inventory = check_config(settings, config, args.runner_source)
        count = check_model_inventory(args.model_dir, inventory)
        prompts = check_historical_envelope(
            inputs, settings, permutation_seed=a1_seed)
        # Only a LOCAL tokenizer is read. No model weights are loaded or
        # inference calls made. Verify actual applied chat template.
        from transformers import AutoTokenizer
        tokenizer = AutoTokenizer.from_pretrained(
            str(args.model_dir.resolve()), local_files_only=True,
            trust_remote_code=False)
        if (tokenizer.chat_template != CHAT_TEMPLATE.read_text(encoding="utf-8")
                or tokenizer.eos_token_id not in config["eos_token_ids"]):
            raise ValueError("Loaded tokenizer/chat template/EOS differs")
        plan = render_token_plan(
            prompts, tokenizer,
            reserved_generation_tokens=config["settings"]["max_tokens"])
        output = {
            "mode": "check-only-no-inference",
            "input_sha256": args.inputs_sha256,
            "settings_preimage_file_sha256": args.settings_preimage_sha256,
            "settings_preimage_canonical_sha256": digest(canonical(settings)),
            "model_inventory_sha256": digest(canonical(inventory)),
            "source_runner_file_sha256": sha_file(args.runner_source),
            "input_provenance_file_sha256": args.input_provenance_sha256,
            "permutation_seed": a1_seed,
            "model_files_checked": count,
            "python": platform.python_version(),
            "packages": packages,
            **plan,
            "not_attested": "No model loaded; no actual Qwen generations, native journal, or authorized evaluation",
        }
        print(json.dumps(output, indent=2, sort_keys=True))
    except (OSError, TypeError, ValueError, KeyError, ImportError, AttributeError, json.JSONDecodeError):
        # Do not leak private paths, user IDs, raw prompts or model data on failure.
        p.exit(2, "HW3 preflight refused: pin, history, model or prompt mismatch.\n")


if __name__ == "__main__":
    main()
