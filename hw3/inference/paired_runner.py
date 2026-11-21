"""HW3 paired MLX runner. Default is read-only, tokenizer-only preflight.

Generation is opt-in with --execute. Tests never invoke the real model worker.
No CSV retrieval, relevance, evaluation metrics, repairs or extra attempts.
"""
from __future__ import annotations

import argparse
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import shutil
import sys
import uuid

from hw2.inference.cohort_journal import publish
from hw2.ranking.features import preflight_private_paths
from hw3.handoff.normalized_inputs import canonical, digest
from hw3.inference import check_only
from hw3.inference.attempt_journal import Journal, WorkerFailure, drive, loads
from hw3.inference.paired_worker import WorkerClient, ProducerStillAlive, deny_labels, package_snapshot

ROOT = Path(__file__).resolve().parents[2]
SOURCE_FILES = (
    "hw3/inference/paired_runner.py", "hw3/inference/paired_worker.py", "hw3/inference/attempt_journal.py",
    "hw3/inference/check_only.py", "hw3/handoff/normalized_inputs.py", "hw3/id_swap/aliases.py",
    "hw3/id_swap/prompt_adapter.py", "hw2/inference/cohort_worker.py", "hw2/inference/cohort_journal.py",
    "hw2/inference/output_validation.py", "hw2/inference/format_recovery.py", "hw2/ranking/scoring.py",
    "hw2/ranking/features.py", "hw2/_yuqi_interfaces.py", "hw2/inference/frozen_phase1b.json",
    "hw2/inference/qwen_chat_template.jinja", "individual/xiayuqi/hw2/feature_interface_v2.py",
    "individual/xiayuqi/hw2/feature_prompt.py", "individual/xiayuqi/hw2/feature_manifest.py",
    "individual/xiayuqi/hw2/audit_coverage.py", "third_party/teacher_far_trans/starter.py",
)


def pinned_document(path, checksum):
    raw = Path(path).read_bytes()
    if digest(raw) != checksum:
        raise ValueError("Pinned file bytes differ")
    value = loads(raw)
    if type(value) is not dict:
        raise ValueError("Expected input object")
    return value


def make_bundles(inputs, settings, provenance, tokenizer):
    prompts = check_only.check_historical_envelope(inputs, settings, permutation_seed=provenance["permutation_seed"])
    plan = check_only.render_token_plan(prompts, tokenizer, reserved_generation_tokens=settings["generation"]["max_tokens"])
    rows = {row["user_id"]: row for row in inputs["users"]}
    bundles = []
    observations = []
    for uid, arm, prompt in prompts:
        rendered = tokenizer.apply_chat_template([dict(role="user", content=prompt)],
                                                  tokenize=False, add_generation_prompt=True)
        tokens = tokenizer.encode(rendered, add_special_tokens=False, truncation=False)
        if (type(tokens) is not list or not tokens or any(type(t) is not int or t < 0 for t in tokens)
                or len(tokens) + settings["generation"]["max_tokens"] > 8192):
            raise ValueError("Invalid/no-truncation token plan")
        observations.append((uid, arm, len(tokens), digest(rendered.encode())))
        row = rows[uid]
        bundle = dict(user_id=uid, arm=arm, candidate_ids=row["candidate_ids"],
                      aliases_by_position=row["arms"][arm]["aliases_by_position"],
                      mapping_sha256=row["arms"][arm]["mapping_sha256"],
                      settings_sha256=row["arms"][arm]["settings_sha256"],
                      control_asset_ids=row["control_asset_ids"], prompt=rendered, tokens=tokens,
                      inputs_sha256=digest(canonical(inputs)))
        bundle["identity"] = digest(canonical(bundle))
        bundles.append(bundle)
    if digest(canonical(observations)) != plan["ordered_private_render_digest"]:
        raise ValueError("Tokenizer rendering changed between checks")
    return bundles, plan


def preflight(args):
    if (os.environ.get("PYTHONHASHSEED") != "0" or os.environ.get("HF_HUB_OFFLINE") != "1"
            or os.environ.get("TRANSFORMERS_OFFLINE") != "1" or sys.flags.optimize):
        raise ValueError("Require offline, unoptimized, fresh seed-0 Python")
    inputs = pinned_document(args.inputs, args.inputs_sha256)
    settings = pinned_document(args.settings_preimage, args.settings_preimage_sha256)
    provenance = pinned_document(args.input_provenance, args.input_provenance_sha256)
    check_only.check_input_provenance(inputs, settings, provenance,
                                     settings_file_sha256=args.settings_preimage_sha256)
    config = loads(check_only.MODEL_CONFIG.read_bytes())
    sources = {name: check_only.sha_file(ROOT / name) for name in SOURCE_FILES}
    if canonical(settings["generation"]) != canonical(config["settings"]):
        raise ValueError("Exact generation settings preimage differs")
    if settings["python_version"] != platform.python_version() or settings["python_version"] != config["python_version"]:
        raise ValueError("Pinned inference Python differs")
    packages = {p: importlib.metadata.version(p) for p in check_only.CORE_PACKAGES}
    if packages != {p: config["packages"][p] for p in check_only.CORE_PACKAGES}:
        raise ValueError("Pinned inference packages differ")
    inventory = check_only.check_config(settings, config, Path(__file__))
    check_only.check_model_inventory(args.model_dir, inventory)
    # Verify historical bindings before any tokenizer import. Never retrieve CBF.
    check_only.check_historical_envelope(inputs, settings, permutation_seed=provenance["permutation_seed"])
    from transformers import AutoTokenizer
    tokenizer = AutoTokenizer.from_pretrained(str(args.model_dir.resolve()), local_files_only=True, trust_remote_code=False)
    if (tokenizer.chat_template != check_only.CHAT_TEMPLATE.read_text(encoding="utf-8")
            or tokenizer.eos_token_id not in config["eos_token_ids"]):
        raise ValueError("Actual tokenizer/template/EOS differs")
    bundles, plan = make_bundles(inputs, settings, provenance, tokenizer)
    if sources != {name: check_only.sha_file(ROOT / name) for name in SOURCE_FILES}:
        raise ValueError("Source changed during preflight")
    contract = dict(schema="hw3-mlx-run-v1", protocol_hash=inputs["protocol"]["protocol_hash"],
                    inputs_canonical_sha256=digest(canonical(inputs)),
                    input_file_sha256=args.inputs_sha256, settings_file_sha256=args.settings_preimage_sha256,
                    input_provenance_file_sha256=args.input_provenance_sha256,
                    input_provenance=provenance, settings_preimage=settings,
                    source_sha256=sources, bundle_identities=[b["identity"] for b in bundles],
                    model_inventory=inventory, eos_token_ids=config["eos_token_ids"],
                    python=sys.version, packages=packages, installed_packages=package_snapshot(),
                    platform=platform.platform(), machine=platform.machine(),
                    completion_policy="PR18 strict raw aliases; explicit errors use asset-ID Control; complete truncated JSON remains raw-valid",
                    interruption_policy="one reservation per user-arm per run; uncertain reserved completion fails without retry")
    return config, contract, bundles, plan


def private_run_path(path, *, resume):
    if path is None:
        raise ValueError("Execution requires a private run directory")
    path = Path(path)
    if path.is_symlink():
        raise ValueError("Run directory cannot be a symlink")
    dest = path.resolve()
    root = (ROOT / "outputs").resolve()
    if dest == root or not dest.is_relative_to(root) or (dest.exists() != resume):
        raise ValueError("Use a fresh ignored outputs directory or explicit --resume")
    if resume and (not (dest / "run.json").is_file() or not (dest / "bundles.json").is_file()):
        raise ValueError("Resume requires an existing owned run seal")
    if shutil.disk_usage(ROOT).free < 5 * 1024**3:
        raise ValueError("Require five GiB free before execution/resume")
    preflight_private_paths([dest / n for n in ("run.json", "bundles.json", "events/000000.json", "raw/000000.jsonl",
                                               "attempts-native.json", "attempts-normalized.json")], repository_root=ROOT)
    return dest


def execute(directory, config, contract, bundles, model_dir, *, client_factory=WorkerClient):
    with Journal(directory, contract, bundles) as journal:
        journal.recover()
        if len(journal.sealed) == len(bundles):
            journal.finish()
            return
        spec = dict(model_dir=str(Path(model_dir).resolve()), model_inventory=contract["model_inventory"],
                    producer_lock=str((directory / ".producer.lock").resolve()),
                    source_files={str(ROOT / n): h for n, h in contract["source_sha256"].items()},
                    settings=contract["settings_preimage"]["generation"],
                    python_version=contract["settings_preimage"]["python_version"], packages=contract["packages"],
                    installed_packages=contract["installed_packages"])
        sessions = directory / "worker-sessions"
        if sessions.is_symlink():
            raise ValueError("Worker sessions cannot be a symlink")
        session = sessions / (uuid.uuid4().hex + ".json")
        try:
            worker = client_factory(spec, config["chat_template_sha256"], config["eos_token_ids"],
                                    timeout=config["settings"]["per_user_deadline_seconds"])
        except (WorkerFailure, EOFError, OSError) as exc:
            publish(session, canonical(dict(type="startup_failure", error=type(exc).__name__ + ": " + str(exc))))
            raise
        with worker:
            publish(session, canonical(worker.startup))
            drive(journal, worker.generate)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("inputs", "settings-preimage", "input-provenance"):
        parser.add_argument("--" + name, type=Path, required=True)
        parser.add_argument("--" + name + "-sha256", required=True)
    parser.add_argument("--model-dir", type=Path, required=True)
    parser.add_argument("--run-dir", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check-only", action="store_true")
    mode.add_argument("--execute", action="store_true")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    try:
        sys.addaudithook(deny_labels)
        if args.resume and not args.execute:
            raise ValueError("Resume requires explicit execution")
        config, contract, bundles, plan = preflight(args)
        if not args.execute:
            print(json.dumps(dict(mode="check-only", contract_sha256=digest(canonical(contract)), **plan), indent=2))
            return
        dest = private_run_path(args.run_dir, resume=args.resume)
        execute(dest, config, contract, bundles, args.model_dir)
        print("Sealed paired attempts; no labels or evaluation metrics calculated.")
    except (OSError, EOFError, ValueError, TypeError, KeyError, AttributeError, ImportError, WorkerFailure, ProducerStillAlive):
        parser.exit(2, "HW3 runner refused or stopped; inspect private sealed evidence before explicit resume.\n")


if __name__ == "__main__":
    main()
