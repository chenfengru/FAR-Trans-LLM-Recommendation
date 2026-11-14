"""Pinned upstream tests and a three-user prepare-only check; never infer."""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

from audit_coverage import HERE, ROOT, generate, require

REVISION = "f6850861ea20a51e1fb018ee4e5f840c2ac759e0"
MODEL_REVISION = "70d244cc86ccca08cf5af4e1e306ecf908b1ad5e"
LOCAL = HERE / "local"
CHECK = LOCAL / "instructor-prepare-check"
REFERENCE = LOCAL / f"instructor-reference-{REVISION}"
PACKAGE = REFERENCE / "project/far-trans-llm"
OUTPUT = CHECK / "prepared-three"
BASELINE = LOCAL / "baseline"
PROTECTED = ("run-summary.json", "coverage-summary.json", "evaluation-summary.json",
             "RESULTS.md", "EVALUATION_RESULTS.md",
             "local/baseline/protocol.json", "local/baseline/contexts.jsonl",
             "local/baseline/predictions.csv", "local/baseline/per_user.csv",
             "local/baseline/metrics.json")


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(*args):
    return subprocess.check_output(
        ["git", "-c", f"safe.directory={REFERENCE.as_posix()}", "-C", str(REFERENCE), *args],
        text=True, encoding="utf-8").strip()


def capture(name, command, cwd):
    before = time.perf_counter()
    result = subprocess.run(command, cwd=cwd, capture_output=True, text=True,
                            encoding="utf-8", errors="replace")
    elapsed = time.perf_counter() - before
    (CHECK / f"{name}.stdout.log").write_text(result.stdout, encoding="utf-8")
    (CHECK / f"{name}.stderr.log").write_text(result.stderr, encoding="utf-8")
    record = {"command": command, "cwd": str(cwd), "returncode": result.returncode,
              "elapsed_seconds": elapsed}
    (CHECK / f"{name}.execution.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(subprocess.list2cmdline(command), flush=True)
    print(result.stdout, end="")
    print(result.stderr, end="")
    require(result.returncode == 0, f"{name} failed; inspect ignored logs")
    return record


def prepare_reference():
    if not REFERENCE.exists():
        capture("clone", ["git", "clone", "--filter=blob:none", "--no-checkout", "--sparse",
                          "https://github.com/dryjins/RecSys-LLMs.git", str(REFERENCE)], ROOT)
        git("sparse-checkout", "set", "project/far-trans-llm", "project/far-trans")
        git("checkout", "--detach", REVISION)
    require(git("rev-parse", "HEAD") == REVISION, "Reference is not at the pinned SHA")
    require(not git("status", "--porcelain", "--untracked-files=all"), "Reference source is modified")
    require((PACKAGE / "test_ranker.py").is_file(), "Missing pinned reference tests")


def verify_outputs():
    protocol = json.loads((BASELINE / "protocol.json").read_text(encoding="utf-8"))
    payload = {k: v for k, v in protocol.items() if k != "protocol_hash"}
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    require(digest == protocol["protocol_hash"], "Frozen protocol hash mismatch")
    require(len(protocol["users"]) == 100 and protocol["cutoff"] == "2021-06-01"
            and protocol["candidate_count"] == 50 and not protocol["exclude_seen"],
            "Expected frozen teaching protocol")
    for name, expected in protocol["source_sha256"].items():
        require(sha256(ROOT / "data" / name) == expected, f"Dataset hash mismatch: {name}")
    teacher = ROOT / "third_party/teacher_far_trans/starter.py"
    require(sha256(teacher) == sha256(REFERENCE / "project/far-trans/starter.py"),
            "Our Starter differs from pinned upstream sibling Starter")
    # Import the pinned adapter only; neither runtime nor a model is imported.
    sys.path.insert(0, str(PACKAGE))
    try:
        import data_adapter
        parser = data_adapter.arguments("Inspection only")
        args = parser.parse_args([
            "--starter-dir", str(teacher.parent), "--data-dir", str(ROOT / "data"),
            "--output-dir", str(OUTPUT), "--max-users", "3", "--candidate-count", "50",
            "--model", "Qwen/Qwen3-1.7B", "--revision", MODEL_REVISION])
        bundle = data_adapter.load(args)
    finally:
        sys.path.pop(0)
    contexts, manifest = bundle[4], bundle[8]
    expected_users = protocol["users"][:3]
    require(manifest["users"] == expected_users, "Three-user cohort differs from frozen prefix")
    require(manifest["data_sha256"] == protocol["source_sha256"], "Adapter source hashes differ")
    require(manifest["cutoff"] == protocol["cutoff"]
            and manifest["end_exclusive"] == protocol["end_exclusive"], "Adapter time boundaries differ")
    users, rebuilt, _, assets, _ = generate(ROOT / "data", protocol["cutoff"])
    require(users == protocol["users"], "Historical-only 100-user regeneration differs")
    saved = [json.loads(line) for line in
             (BASELINE / "contexts.jsonl").read_text(encoding="utf-8").splitlines()]
    require([row["user_id"] for row in saved] == users, "Saved context user order differs")
    records = [json.loads(line) for line in
               (OUTPUT / "ranker_prompts.jsonl").read_text(encoding="utf-8").splitlines()]
    require([row["user_id"] for row in records] == expected_users, "Prepared prompt user order differs")
    require({p.name for p in OUTPUT.iterdir()} == {"ranker_prompts.jsonl"},
            "Prepare-only directory unexpectedly contains results or generations")
    comparisons = []
    for index, (uid, record) in enumerate(zip(expected_users, records)):
        require(record["stage"] == "prepare_only_no_inference", "Not a prepare-only artifact")
        context = contexts[uid]
        require(context == saved[index] == rebuilt[uid], "Adapter historical contexts differ")
        require(context["eligible_asset_ids"] == protocol["eligible_assets"] == sorted(assets),
                "Eligible asset IDs/order differ")
        candidate_ids = [a["id"] for a in context["candidate_assets"]]
        prompt_payload = json.loads(record["prompt"].split("\n", 1)[1])
        require(set(prompt_payload) == {
            "cutoff_exclusive", "profile_as_of_cutoff", "buy_history_counts",
            "recent_buy_events_oldest_to_newest", "most_recent_buy", "chronology_note",
            "candidate_assets", "repeat_purchases_allowed"}, "Unexpected upstream payload schema")
        require([a["ISIN"] for a in prompt_payload["candidate_assets"]] == candidate_ids,
                "Prompt presentation differs from frozen CBF order")
        require(len(candidate_ids) == len(set(candidate_ids)) == 50, "Invalid top-50 pool")
        require("eligible_asset_ids" not in prompt_payload and "truth" not in prompt_payload,
                "Evaluation-only information in prompt")
        for event in prompt_payload["recent_buy_events_oldest_to_newest"]:
            require(event["date"][:10] < protocol["cutoff"], "Future event in prompt")
        for asset in prompt_payload["candidate_assets"] + prompt_payload["buy_history_counts"]:
            require(asset["timestamp"] == "unknown" or asset["timestamp"][:10] < protocol["cutoff"],
                    "Future metadata in prompt")
        comparisons.append({"user_id": uid, "frozen_index_zero_based": index,
                            "eligible_asset_ids": context["eligible_asset_ids"],
                            "candidate_ids_in_order": candidate_ids,
                            "eligible_count": len(context["eligible_asset_ids"]),
                            "candidate_count": len(candidate_ids),
                            "cohort_order_matches": True, "full_context_matches": True,
                            "eligible_ids_and_order_match": True, "candidate_order_matches": True,
                            "prompt_payload_fields": list(prompt_payload)})
    require("torch" not in sys.modules and "transformers" not in sys.modules,
            "Unexpected inference dependency import in inspection process")
    (CHECK / "three-user-comparison.json").write_text(
        json.dumps({"protocol_hash": digest, "comparisons": comparisons}, indent=2) + "\n", encoding="utf-8")
    return {"reference_revision": REVISION, "protocol_hash": digest,
            "users_checked": 3, "frozen_positions_zero_based": [0, 1, 2],
            "eligible_assets_per_user": len(assets), "candidates_per_user": 50,
            "mismatches": [], "model_calls": 0, "model_loaded": False,
            "prepared_artifact_only": True, "reference_starter_matches_ours": True,
            "prepared_payload_fields": sorted(prompt_payload)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("all", "check"), default="all", nargs="?")
    args = parser.parse_args()
    before = {name: sha256(HERE / name) for name in PROTECTED}
    teacher_hash = sha256(ROOT / "third_party/teacher_far_trans/starter.py")
    CHECK.mkdir(parents=True, exist_ok=True)
    prepare_reference()
    if args.phase == "all":
        capture("tests", [sys.executable, "-m", "unittest", "discover", "-s", ".",
                          "-p", "test_*.py", "-v"], PACKAGE)
        require(not OUTPUT.exists(), "Prepared output already exists; use phase check to inspect it")
        command = [sys.executable, str(PACKAGE / "ranker.py"),
                   "--starter-dir", str(ROOT / "third_party/teacher_far_trans"),
                   "--data-dir", str(ROOT / "data"), "--output-dir", str(OUTPUT),
                   "--max-users", "3", "--candidate-count", "50",
                   "--model", "Qwen/Qwen3-1.7B", "--revision", MODEL_REVISION, "--prepare-only"]
        capture("prepare", command, ROOT)
    summary = verify_outputs()
    require(before == {name: sha256(HERE / name) for name in PROTECTED},
            "Existing aggregate results changed")
    require(teacher_hash == sha256(ROOT / "third_party/teacher_far_trans/starter.py"),
            "Instructor Starter changed")
    require(not git("status", "--porcelain", "--untracked-files=all"), "Pinned source changed")
    summary["existing_aggregate_results_unchanged"] = True
    summary["tests"] = json.loads((CHECK / "tests.execution.json").read_text(encoding="utf-8"))
    summary["prepare"] = json.loads((CHECK / "prepare.execution.json").read_text(encoding="utf-8"))
    # Commands include local paths but no customer-level records.
    (HERE / "instructor-prepare-summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
