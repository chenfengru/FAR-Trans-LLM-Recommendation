"""Frozen Phase-1B full-cohort runner. Default check-only; no evaluation code.

Phase 2A must not invoke --execute-full-cohort. Model imports are worker-only.
"""
import argparse
import csv
import hashlib
import importlib.metadata
import importlib.util
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from hw2.inference.cohort_journal import Journal, canonical, digest, drive, publish
from hw2.inference.cohort_worker import WorkerClient
from hw2.inference.format_recovery import CLARIFICATION, clarify
from hw2.inference.output_validation import parse_ranking
from hw2.ranking.scoring import score_candidate_rows

CONFIG = ROOT / "hw2/inference/frozen_phase1b.json"


def file_hash(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda:stream.read(4*1024*1024), b""):
            value.update(block)
    return value.hexdigest()


def deny_labels(allowed_control_predictions):
    allowed = Path(allowed_control_predictions).resolve()
    def guard(event, args):
        if event != "open" or not isinstance(args[0], (str, bytes)):
            return
        path = Path(os.fsdecode(args[0]))
        if path.name in {"transactions.csv", "per_user.csv", "metrics.json",
                         "verification-example.json", "verification-summary.json"}:
            raise PermissionError("Evaluation/label inputs prohibited")
        if path.name == "predictions.csv" and path.resolve() != allowed:
            raise PermissionError("Only frozen deterministic predictions are allowed")
    return guard


def validated_inputs(baseline, manifest_path, control, prompt_source, pins):
    """Historical-only input audit. Never loads truth, metrics, or per_user.csv."""
    paths = dict(manifest=manifest_path, contexts=baseline/"contexts.jsonl",
                 protocol=baseline/"protocol.json", fallback=control/"predictions.csv",
                 shared_prompt=prompt_source)
    for name,path in paths.items():
        if file_hash(path) != pins["input_sha256"][name]:
            raise ValueError("Pinned input hash differs: "+name)
    protocol = json.loads(paths["protocol"].read_text())
    body = {k:v for k,v in protocol.items() if k!="protocol_hash"}
    computed = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    if computed != pins["protocol_hash"] or protocol["protocol_hash"] != computed:
        raise ValueError("Protocol seal differs")
    if json.loads((control/"protocol.json").read_text()) != protocol:
        raise ValueError("Control protocol differs")
    if file_hash(control/"contexts.jsonl") != pins["input_sha256"]["contexts"]:
        raise ValueError("Control ordered contexts differ")
    users = protocol["users"]
    if (len(users)!=100 or len(set(users))!=100 or protocol["cutoff"]!="2021-06-01"
            or protocol["end_exclusive"]!="2021-07-01" or protocol["candidate_count"]!=50
            or protocol["k"]!=10 or protocol["exclude_seen"] is not False
            or protocol["cohort_selection"]!="warm"):
        raise ValueError("Teaching protocol differs")
    manifest = json.loads(manifest_path.read_text())
    if (manifest["protocol_hash"]!=computed or manifest["cutoff_exclusive"]!=protocol["cutoff"]
            or type(manifest["schema_version"]) is not int or manifest["schema_version"]!=1):
        raise ValueError("Manifest protocol/schema differs")
    entries = manifest["users"]
    contexts = [json.loads(line) for line in paths["contexts"].read_text().splitlines()]
    if ([e["user_id"] for e in entries]!=users or [c["user_id"] for c in contexts]!=users):
        raise ValueError("Cohort/order differs")
    eligible = set(protocol["eligible_assets"])
    for e,c in zip(entries, contexts):
        if set(e)!={"user_id","candidate_ids","feature_rows"}:
            raise ValueError("Unexpected manifest user fields")
        score_candidate_rows(e["candidate_ids"],e["feature_rows"])
        if e["candidate_ids"] != [a["id"] for a in c["candidate_assets"]]:
            raise ValueError("Ordered candidate pool differs")
        if not set(e["candidate_ids"]) <= eligible:
            raise ValueError("Ineligible manifest candidate")
    with paths["fallback"].open(encoding="utf-8",newline="") as stream:
        rows = [row for row in csv.DictReader(stream) if row["method"]=="custom"]
    if len(rows)!=1000:
        raise ValueError("Frozen control must cover all 100 users")
    fallbacks = {}
    for i,e in enumerate(entries):
        block=rows[10*i:10*i+10]
        if ([row["user_id"] for row in block] != [e["user_id"]]*10
                or [int(row["rank"]) for row in block]!=list(range(1,11))):
            raise ValueError("Frozen control user/rank order differs")
        ids=[row["ISIN"] for row in block]
        parse_ranking(json.dumps(ids),e["candidate_ids"])
        fallbacks[e["user_id"]]=ids
    spec=importlib.util.spec_from_file_location("frozen_shared_prompt",prompt_source)
    shared=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(shared)
    return protocol,entries,fallbacks,shared


def preflight(args):
    pins=json.loads(CONFIG.read_text())
    from hw2.inference.run_smoke import MODEL_REPO, REVISION, SETTINGS
    if (pins["model_repo"]!=MODEL_REPO or pins["model_revision"]!=REVISION
            or pins["model_inventory"]["repo"]!=MODEL_REPO
            or pins["model_inventory"]["revision"]!=REVISION
            or pins["settings"]!=SETTINGS):
        raise ValueError("Frozen model/generation settings differ")
    if sys.version.split()[0]!=pins["python_version"]:
        raise ValueError("Inference Python version differs")
    observed_hardware={
        "model":subprocess.check_output(["sysctl","-n","hw.model"],text=True).strip(),
        "chip":subprocess.check_output(["sysctl","-n","machdep.cpu.brand_string"],text=True).strip(),
        "physical_memory_bytes":int(subprocess.check_output(["sysctl","-n","hw.memsize"],text=True).strip())}
    if observed_hardware!=pins["hardware"]:
        raise ValueError("Pinned Mac hardware differs")
    installed={d.metadata["Name"]:d.version for d in importlib.metadata.distributions()}
    if installed!=pins["packages"]:
        raise ValueError("Installed dependency set/versions differ")
    for name,expected in pins["source_sha256"].items():
        if file_hash(ROOT/name)!=expected:
            raise ValueError("Frozen Phase-1B source differs: "+name)
    sys.addaudithook(deny_labels(args.control/"predictions.csv"))
    protocol,entries,fallbacks,shared=validated_inputs(
        args.baseline,args.manifest,args.control,args.prompt_source,pins)
    for name,metadata in pins["model_inventory"]["files"].items():
        if file_hash(args.model/name)!=metadata["sha256"]:
            raise ValueError("Pinned snapshot differs: "+name)
    template=(ROOT/"hw2/inference/feature_prompt_template.txt").read_text()
    chat=(ROOT/"hw2/inference/qwen_chat_template.jinja").read_text()
    if (hashlib.sha256(template.encode()).hexdigest()!=pins["prompt_template_sha256"]
            or hashlib.sha256(chat.encode()).hexdigest()!=pins["chat_template_sha256"]
            or hashlib.sha256(CLARIFICATION.encode()).hexdigest()!=pins["clarification_sha256"]):
        raise ValueError("Frozen prompt/template differs")
    from transformers import AutoTokenizer
    tokenizer=AutoTokenizer.from_pretrained(str(args.model.resolve()),
        local_files_only=True,trust_remote_code=False)
    if tokenizer.chat_template!=chat or tokenizer.eos_token_id not in pins["eos_token_ids"]:
        raise ValueError("Loaded tokenizer/template differs")
    bundles=[]
    for e in entries:
        payload=shared.build_feature_prompt(e["candidate_ids"],e["feature_rows"])
        transmitted=json.loads(payload.split("Rows:\n",1)[1])
        if transmitted != [[row[k] for k in shared.FEATURE_FIELDS] for row in e["feature_rows"]]:
            raise ValueError("Prompt feature parity differs")
        prompt=clarify(payload)
        rows_text=payload[len(shared.PROMPT_INSTRUCTIONS):]
        if template.replace("__ROWS_JSON__",rows_text)!=prompt:
            raise ValueError("Frozen static prompt template differs")
        rendered=tokenizer.apply_chat_template([dict(role="user",content=prompt)],
            tokenize=False,add_generation_prompt=True)
        tokens=tokenizer.encode(rendered,add_special_tokens=False)
        if len(tokens)+512>8192:
            raise ValueError("No candidate truncation permitted")
        bundle=dict(user_id=e["user_id"],candidate_ids=e["candidate_ids"],
                    feature_rows=e["feature_rows"],fallback_ids=fallbacks[e["user_id"]],
                    prompt=rendered,tokens=tokens)
        bundle["identity"]=digest(bundle)
        bundles.append(bundle)
    if [hashlib.sha256(b["prompt"].encode()).hexdigest() for b in bundles[:3]]!=pins["smoke_prompt_sha256"]:
        raise ValueError("First three prompts differ from successful Phase 1B")
    sources=["hw2/inference/"+name for name in
        ("cohort_runner.py","cohort_journal.py","cohort_worker.py","output_validation.py",
         "format_recovery.py","run_smoke.py")]
    contract=dict(schema=1,phase1b_config_sha256=file_hash(CONFIG),
        source_sha256={name:file_hash(ROOT/name) for name in sources},
        protocol_hash=protocol["protocol_hash"],manifest_sha256=pins["input_sha256"]["manifest"],
        fallback_sha256=pins["input_sha256"]["fallback"],
        bundle_identities=[b["identity"] for b in bundles],
        model_inventory=pins["model_inventory"],settings=pins["settings"],
        python=sys.version,packages=installed,platform=platform.platform(),hardware=observed_hardware,
        fallback_policy="one reserved attempt; no repairs/retries; frozen deterministic Top-10",
        interruption_policy="uncertain reserved completion seals failure/fallback; never regenerate")
    return pins,contract,bundles


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline",type=Path,required=True)
    parser.add_argument("--manifest",type=Path,required=True)
    parser.add_argument("--control",type=Path,required=True)
    parser.add_argument("--model",type=Path,required=True)
    parser.add_argument("--prompt-source",type=Path,required=True)
    parser.add_argument("--run-dir",type=Path)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument("--check-only",action="store_true")
    mode.add_argument("--execute-full-cohort",action="store_true")
    args=parser.parse_args()
    if (os.environ.get("PYTHONHASHSEED")!="0" or os.environ.get("HF_HUB_OFFLINE")!="1"
            or sys.flags.optimize):
        parser.error("Require fresh seed-0 offline unoptimized Python")
    pins,contract,bundles=preflight(args)
    if not args.execute_full_cohort:
        print(json.dumps(dict(mode="check-only",model_loaded=False,generation_calls=0,
            users=len(bundles),candidate_rows=sum(len(b["candidate_ids"]) for b in bundles),
            prompt_config_sha256=file_hash(CONFIG),run_identity=digest(contract),
            min_input_tokens=min(len(b["tokens"]) for b in bundles),
            max_input_tokens=max(len(b["tokens"]) for b in bundles),
            all_phase1b_prompt_checks_passed=True),indent=2))
        return
    if (args.run_dir is None or not args.run_dir.resolve().is_relative_to(ROOT/"outputs")
            or shutil.disk_usage(ROOT).free<5*1024**3):
        parser.error("Use ignored outputs run directory with five GiB free")
    with Journal(args.run_dir,contract,bundles) as journal:
        journal.recover()
        if len(journal.sealed)<len(bundles):
            with WorkerClient(str(args.model.resolve()),pins["chat_template_sha256"],
                              pins["eos_token_ids"]) as worker:
                publish(journal.directory/"worker-sessions"/(uuid.uuid4().hex+".json"),
                        canonical(dict(contract_hash=digest(contract),**worker.startup))+b"\n")
                drive(journal,worker.generate)
        else:
            journal.finish()
        print("Complete sealed cohort: responses.jsonl and evaluation-events.jsonl; no evaluation performed.")


if __name__=="__main__":
    main()
