"""Synthetic-only accuracy demo and read-only verification of sealed April predictions."""

import argparse
from collections import Counter
from contextlib import ExitStack
from dataclasses import dataclass
import fcntl
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

from hw3.evaluation import checks as c
from hw2.ranking.scoring import rank_top10
from hw3.evaluation import independent_eval as independent
from hw3.evaluation import paired_statistics as stats
from hw3.evaluation.audit_saved_native import audit_saved_native, inventory
from third_party.teacher_far_trans import starter

ROOT = Path(__file__).resolve().parents[2]
EVALUATOR = "b8482abff60492c0104164309efed70e91349e43"
NATIVE = "b268b8fa992795485dc4144a126ac2ca1587b350"
PROTOCOL_COMMIT = "2537e81d2939c26d49d4e39e110c228badd2dd0f"
AUTHORIZATION = "758c538b52aefdae125d3d763a675135a5582fea"
FROZEN_PROTOCOL = "e7fc91710a4fb889490847b9573927492a43ac274fa1b12f1b914a81f0bd132f"
FROZEN_PREDICTIONS = {
    "inputs": "7ba7cc6226998079cd6d7a37ea60f0122c6126c3daa0cd922036bb83f8961249",
    "normalized": "288473f446c8d03d41fab710e774b18da9b6fc886aa496d35ff1c5360604f760",
    "native": "cf32f78f0b48b1bb429ca3b3f473ca943c3ec5452c88f8358cdb937a577b15e1",
    "contract": "d3b69d43b7e2f85f847feb60659a4aa0e1e07000444d307add380069d92172dc",
}
SEALED_RECEIPT = "8b7f6f8ef730ebdaadf16d6d0fdda89c4058073785ff0e8bd4860e752535c144"
SEALED_MANIFEST = "7c39fc79117129bd453ec4b78a74d8910db7b44fe7b966412b1b660025cae6ef"
EVENT_INVENTORY = "cb4aad55331d96a66465e44c75a4d4e8ca3c0d59667f82068c307b51f6baabeb"
STARTER_SHA256 = "c19b21adeb824737d09835fb5b8818e2d310fee83e5af909eaf8897ea1705b24"
MODEL_IMPORTS = {"mlx", "mlx_lm", "torch", "transformers", "huggingface_hub"}
PAPER_LABELS = {
    "control": "Matched deterministic Control", "candidate_order": "Frozen Top50 order (first 10)",
    "llm_a0": "LLM A0 (fallback-inclusive)", "llm_a1": "LLM A1 (fallback-inclusive)",
    **{f"starter_{key}_{scope}": f"Starter {title} ({scope})"
       for key, title in (("popularity", "Popularity"), ("cbf", "CBF"), ("latest_buy", "Latest Buy"),
                          ("latest_buy_or_sell", "Latest Buy or Sell"))
       for scope in ("unrestricted", "top50")},
}


@dataclass(frozen=True)
class Predictions:
    inputs: dict
    normalized: dict
    native: dict
    pins: dict


def verify_predictions(inputs_bytes, normalized_bytes, native_bytes, *, pins):
    """Verify the complete original file boundaries before passing predictions to scoring."""
    bodies = {"inputs": inputs_bytes, "normalized": normalized_bytes, "native": native_bytes}
    c.fields(pins, (*bodies, "contract"), "prediction digest set")
    for pin in pins.values():
        c.checksum(pin)
    for name, content in bodies.items():
        c.require(c.sha(content) == pins[name], f"Prediction {name} checksum mismatch")
    inputs, normalized, native = (c.loads(bodies[name]) for name in bodies)
    c.validate_inputs(inputs)
    paired = c.validate_attempts(normalized, inputs)
    c.fields(native, ("schema", "contract_sha256", "records"), "native export")
    c.require(native["schema"] == "hw3-native-attempts-v1"
              and native["contract_sha256"] == pins["contract"], "Native export contract differs")
    routes = [(uid, arm) for uid in inputs["protocol"]["users"] for arm in c.ARMS]
    for records in (normalized["records"], native["records"]):
        c.require([(r["user_id"], r["arm"]) for r in records] == routes,
                  "Export does not contain exactly the frozen ordered user-arm pairs")
    c.require(len({r["identity"] for r in native["records"]}) == len(routes), "Duplicate attempt identity")
    for record, route in zip(native["records"], routes):
        result = record["result"]
        c.checksum(record["identity"])
        c.require(result["identity"] == record["identity"] and type(record["attempt_number"]) is int
                  and record["attempt_number"] == 1
                  and record["repaired"] is False, "Native attempt identity or reservation differs")
        normalized_record = paired[route]
        c.require(record["status"] == normalized_record["status"]
                  and record["mapping_sha256"] == normalized_record["mapping_sha256"]
                  and record["settings_sha256"] == normalized_record["settings_sha256"]
                  and result["raw_text"] == normalized_record["raw_text"], "Native projection differs")
        error = record["parent_error"] or result.get("error")
        finish, eos = result.get("finish_reason"), result.get("terminal_token_is_eos")
        status = ("error" if error else "returned" if finish == "stop" and eos is True
                  else "truncated" if finish == "length" or (finish == "stop" and eos is False)
                  else "error")
        c.require(record["status"] == status and record["native_complete"] is (status == "returned"),
                  "Native status disagrees with saved evidence")
    return Predictions(inputs, normalized, native, dict(pins))


def compare_scores(rows, first, second):
    """Describe first minus second once per frozen user."""
    def delta(row):
        return row["ndcg_at_10"][first] - row["ndcg_at_10"][second]

    def describe(population):
        differences = sorted(delta(row) for row in population)
        return {**independent.paired_description(differences),
                **{name: stats.linear_percentile(differences, q) if differences else None
                   for name, q in (("minimum", 0), ("q1", 0.25), ("median", 0.5),
                                   ("q3", 0.75), ("maximum", 1))}}

    return {"direction": f"{first} minus {second}", "all_users": describe(rows),
            "nonempty_truth": describe([row for row in rows if row["truth_count"]])}


def evaluate_accuracy(predictions, truth_document, baseline_rankings):
    """Score explicit inputs in memory. The caller owns authorization of any data read."""
    from hw3.analysis.april300_baselines import BASELINE_METHODS
    from hw3.analysis.april300_coverage import analyze_coverage

    inputs, native = predictions.inputs, predictions.native
    truth = c.validate_truth(truth_document, inputs)
    coverage, by_user_coverage = analyze_coverage(inputs, truth_document)
    evaluated, arms = independent.evaluate(inputs, predictions.normalized, truth_document,
                                           bootstrap_resamples=10_000, bootstrap_seed=20261121)
    c.fields(baseline_rankings, BASELINE_METHODS, "Starter ranking methods")
    users = inputs["protocol"]["users"]
    c.require(bool(users), "Frozen evaluation cohort is empty")
    for rankings in baseline_rankings.values():
        c.require(set(rankings) == set(users), "Starter ranking cohort differs")
    eligible = set(inputs["protocol"]["eligible_assets"])
    rows = []
    maximum_error = 0.0
    status_counts = {arm: Counter() for arm in c.ARMS}
    invalid_categories = {arm: Counter() for arm in c.ARMS}
    examples = {}
    case_counts = Counter()
    for index, (frozen, arm_scores) in enumerate(zip(inputs["users"], arms, strict=True)):
        uid = frozen["user_id"]
        pool = set(frozen["candidate_ids"])
        ranks = {"control": frozen["control_asset_ids"], "candidate_order": frozen["candidate_ids"][:10]}
        native_evidence = {}
        cases = set()
        for offset, arm in enumerate(c.ARMS):
            record = native["records"][2 * index + offset]
            outcome = arm_scores["arms"][arm]
            c.require(arm_scores["user_id"] == uid and record["raw_valid"] is outcome["raw_valid"]
                      and record["final_asset_ids"] == outcome["asset_ids"]
                      and record["fallback"] == (None if outcome["raw_valid"] else "deterministic_control"),
                      "Independent inverse mapping or Control differs from sealed native ranking")
            ranks[f"llm_{arm.lower()}"] = outcome["asset_ids"]
            native_evidence[arm] = {k: record[k] for k in ("status", "native_complete", "raw_valid", "fallback")}
            counts = status_counts[arm]
            counts["status_" + record["status"]] += 1
            counts["native_complete"] += record["native_complete"]
            counts["raw_valid"] += record["raw_valid"]
            counts["control_fallback"] += not record["raw_valid"]
            if record["status"] == "error":
                cases.add("operational_failure")
                if record["parent_error"] == "interrupted_completion_unknown_no_retry":
                    counts["interrupted_completion_unknown_no_retry"] += 1
                    cases.add("interrupted_reservation")
            elif not record["raw_valid"]:
                cases.add("invalid_model_output")
                invalid_categories[arm][outcome["invalid_category"]] += 1
            if record["fallback"]:
                cases.add("control_fallback")
        ranks.update({method: predictions_by_user[uid] for method, predictions_by_user in baseline_rankings.items()})
        scores = {}
        cov = by_user_coverage[uid]
        oracle = cov["oracle_top50_ndcg_at_10"]
        for method, rank in ranks.items():
            constrained = not method.endswith("_unrestricted")
            starter.validate_ranking(rank, pool if constrained else eligible)
            scores[method] = independent.ndcg10(rank, truth[uid])
            discrepancy = abs(scores[method] - starter.ndcg10(rank, truth[uid]))
            c.require(discrepancy <= 1e-12, "Independent and original Starter nDCG disagree")
            maximum_error = max(maximum_error, discrepancy)
            if constrained:
                c.require(scores[method] <= oracle + 1e-12, "Top50-constrained score exceeds oracle")
        for arm in c.ARMS:
            c.require(scores[f"llm_{arm.lower()}"] == arm_scores["arms"][arm]["ndcg_at_10"],
                      "Recomputed arm score differs from pinned evaluator")
        if not cov["truth_count"]:
            cases.add("empty_truth")
        if cov["out_of_pool_positive_count"]:
            cases.add("positives_outside_top50")
        if cov["truth_count"] and not cov["in_pool_positive_count"]:
            cases.add("retrieval_limited_zero_in_pool")
        if any(scores[f"llm_{arm.lower()}"] < oracle for arm in c.ARMS):
            cases.add("served_ranking_below_top50_oracle")
        if any(arm_scores["arms"][arm]["raw_valid"] and scores[f"llm_{arm.lower()}"] < oracle
               for arm in c.ARMS):
            cases.add("valid_model_ranking_below_top50_oracle")
        both_valid = all(arm_scores["arms"][arm]["raw_valid"] for arm in c.ARMS)
        if ranks["llm_a0"] == ranks["llm_a1"]:
            cases.add("same_served_ranking")
            if both_valid:
                cases.add("same_valid_model_ranking")
        elif scores["llm_a0"] == scores["llm_a1"]:
            cases.add("changed_ranking_same_ndcg")
        delta = scores["llm_a1"] - scores["llm_a0"]
        if delta:
            cases.add("a1_higher_ndcg" if delta > 0 else "a1_lower_ndcg")
        for case in sorted(cases):
            case_counts[case] += 1
            examples.setdefault(case, uid)
        rows.append({"user_id": uid, "truth_count": cov["truth_count"], "ndcg_at_10": scores,
                     "rankings": ranks, "native": native_evidence, "coverage": cov,
                     "both_raw_valid_overlap_at_10": arm_scores["overlap_at_10"],
                     "deltas": {"a0_minus_control": scores["llm_a0"] - scores["control"],
                                "a1_minus_a0": delta}, "case_categories": sorted(cases)})

    nonempty = [row for row in rows if row["truth_count"]]
    methods = {name: {"ndcg_at_10_all_users": independent.mean([r["ndcg_at_10"][name] for r in rows]),
                      "ndcg_at_10_nonempty": independent.mean([r["ndcg_at_10"][name] for r in nonempty])}
               for name in PAPER_LABELS}
    comparisons = [("llm_a0", "control"), ("llm_a1", "llm_a0"),
                   ("llm_a0", "candidate_order"), ("llm_a1", "candidate_order")]
    comparisons += [(name, name.removesuffix("_top50") + "_unrestricted")
                    for name in BASELINE_METHODS if name.endswith("_top50")]
    summary = {
        "users": len(rows), "nonempty_truth_users": len(nonempty), "methods": methods,
        "paired_differences": {f"{a}_minus_{b}":compare_scores(rows, a, b) for a, b in comparisons},
        "a1_minus_a0_paired_bootstrap": evaluated["inferential_statistics"]["ndcg_bootstrap"],
        "raw_validity": evaluated["inferential_statistics"]["raw_invalidity"],
        "both_raw_valid_rankings": evaluated["both_raw_valid"],
        "native_counts": {arm: {key: counter[key] for key in (
            "status_returned", "status_error", "status_truncated", "native_complete", "raw_valid",
            "control_fallback", "interrupted_completion_unknown_no_retry")}
            for arm, counter in status_counts.items()},
        "strict_invalid_output_categories": {arm: dict(counter) for arm, counter in invalid_categories.items()},
        "coverage": coverage, "case_counts": dict(sorted(case_counts.items())),
        "case_selection": "first user in frozen order for each category; overlaps allowed; no score-based exclusion",
        "maximum_starter_evaluator_score_difference": maximum_error,
        "truth_sha256": c.sha(c.canonical(truth_document)), "prediction_pins": predictions.pins,
        "window": {k: inputs["protocol"][k] for k in ("cutoff", "end_exclusive")},
        "generated_predictions": 0,
        "runtime_scope": "scoring only; use the sealed inference receipt for measured inference times",
    }
    return summary, {"users": rows, "case_examples": examples}


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args],
                                   env=dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_OPTIONAL_LOCKS="0"))


def source_pins():
    names = {
        "third_party/teacher_far_trans/starter.py": NATIVE,
        "hw2/ranking/scoring.py": NATIVE,
        "individual/xiayuqi/hw2/audit_coverage.py": NATIVE,
        **{f"hw3/evaluation/{name}": EVALUATOR for name in (
            "checks.py", "independent_eval.py", "paired_statistics.py", "audit_saved_native.py")},
    }
    result = {}
    for name, revision in names.items():
        raw = (ROOT / name).read_bytes()
        c.require(git("show", f"{revision}:{name}") == raw, "Pinned source differs")
        result[name] = c.sha(raw)
    c.require(result["third_party/teacher_far_trans/starter.py"] == STARTER_SHA256, "Starter digest differs")
    for directory in ("hw3/analysis", "hw3/tests"):
        for path in sorted((ROOT / directory).glob("*april300_*.py")):
            result[path.relative_to(ROOT).as_posix()] = c.sha(path.read_bytes())
    return result


def read_pin(path, checksum):
    c.require(path.is_file() and path.resolve() == path.absolute(), "Missing or linked sealed artifact")
    content = path.read_bytes()
    c.require(c.sha(content) == checksum, f"Sealed digest differs for {path.name}")
    return content


def verify_sealed():
    """Read only allowlisted, already sealed prediction artifacts, with no CSV reader."""
    entries = git("worktree", "list", "--porcelain", "-z").split(b"\0")
    worktrees = [Path(x.removeprefix(b"worktree ").decode()) for x in entries if x.startswith(b"worktree ")]
    def locate(directories, relative, digest):
        for directory in directories:
            path = directory/relative
            if path.is_file() and path.resolve() == path and c.sha(path.read_bytes()) == digest:
                return directory
        return None
    packets = (p for root in worktrees for p in sorted((root/"outputs").glob("april300-freeze-*")))
    packet = locate(packets, "normalized/inputs.json", FROZEN_PREDICTIONS["inputs"])
    sealed = locate((root/"outputs/april300-authorized" for root in worktrees),
                    "resumed-independent-receipt.json", SEALED_RECEIPT)
    c.require(packet is not None and sealed is not None, "Original prediction artifacts not found")
    protocol = c.loads(read_pin(packet.parents[1]/"docs/april300-protocol-freeze.json", FROZEN_PROTOCOL))
    c.require(protocol["revisions"]["native"] == NATIVE and protocol["revisions"]["evaluator"] == EVALUATOR
              and c.sha(git("show", f"{PROTOCOL_COMMIT}:docs/april300-protocol-freeze.json")) == FROZEN_PROTOCOL,
              "Protocol source revisions differ")
    for name, pin in protocol["private_preflight_artifacts_sha256"].items():
        read_pin(packet/name, pin)
    manifest_path = sealed/"RESUMED-SHA256SUMS"
    manifest = {}
    for line in read_pin(manifest_path, SEALED_MANIFEST).decode("ascii").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9._/-]+)", line)
        c.require(match is not None, "Bad sealed checksum entry")
        pin, name = match.groups()
        c.require(name not in manifest and all(part not in {"", ".", ".."} for part in name.split("/")),
                  "Unsafe or duplicate sealed path")
        manifest[name] = pin
    c.require(len(manifest) == 1825, "Sealed inventory size differs")
    run = sealed/"run"
    with ExitStack() as locks:
        for name in (".lock", ".producer.lock"):
            lock = locks.enter_context((run/name).open("rb"))
            fcntl.flock(lock, fcntl.LOCK_SH | fcntl.LOCK_NB)
        for name, pin in manifest.items():
            read_pin(sealed/name, pin)
        run_pins = {n.removeprefix("run/"): h for n, h in manifest.items() if n.startswith("run/")}
        receipt = c.loads(read_pin(sealed/"resumed-independent-receipt.json", SEALED_RECEIPT))
        prediction = verify_predictions(
            read_pin(packet/"normalized/inputs.json", FROZEN_PREDICTIONS["inputs"]),
            read_pin(run/"attempts-normalized.json", FROZEN_PREDICTIONS["normalized"]),
            read_pin(run/"attempts-native.json", FROZEN_PREDICTIONS["native"]), pins=FROZEN_PREDICTIONS)
        c.require(read_pin(run/"run.json", FROZEN_PREDICTIONS["contract"]) ==
                  read_pin(packet/"contract.json", FROZEN_PREDICTIONS["contract"]), "Preflight contract differs")
        c.require(receipt["authorization_commit"] == AUTHORIZATION and receipt["protocol_sha256"] == FROZEN_PROTOCOL
                  and receipt["paired_users"] == len(prediction.inputs["users"]) == 300
                  and len(prediction.inputs["protocol"]["eligible_assets"]) == 763
                  and prediction.inputs["protocol"]["cutoff"] == "2021-04-01"
                  and prediction.inputs["protocol"]["end_exclusive"] == "2021-05-01", "Frozen cohort or period differs")
        c.require(all(row["control_asset_ids"] == rank_top10(row["candidate_ids"], row["feature_rows"])
                      for row in prediction.inputs["users"]), "Deterministic Control differs")
        control_order_differences = sum(row["control_asset_ids"] != row["candidate_ids"][:10]
                                        for row in prediction.inputs["users"])
        audit = audit_saved_native(run, prediction.inputs, run_pins)
        events = {name: pin for name, pin in run_pins.items() if name.startswith("events/")}
        c.require(len(events) == 1201 and c.sha(c.canonical(events)) == EVENT_INVENTORY
                  and audit == receipt["independent_saved_native_audit"] and audit["paired_records"] == 600,
                  "Sealed Journal or independent receipt differs")
        recovered = prediction.native["records"][459]
        c.require(recovered["parent_error"] == "interrupted_completion_unknown_no_retry"
                  and recovered["arm"] == "A1" and recovered["fallback"] == "deterministic_control"
                  and recovered["spool"]["spool_sha256"] == run_pins["raw/000459.jsonl"]
                  and receipt["new_slots_dispatched_after_resume"] == 140, "Interrupted slot evidence differs")
        c.require(inventory(run) == run_pins, "Sealed run changed during verification")
    return {"scope": "sealed_prediction_integrity_only", "verified": True,
            "protocol_sha256": FROZEN_PROTOCOL, "original_manifest_sha256": SEALED_MANIFEST,
            "prediction_pins": FROZEN_PREDICTIONS, "event_inventory_sha256": EVENT_INVENTORY,
            "independent_audit": audit, "control_differs_from_initial_order_users": control_order_differences,
            "inference_runtime": {"initial": receipt["initial_execution"]["elapsed_seconds"],
                                  "resumed": receipt["resumed_execution"]["elapsed_seconds"],
                                  "active_seconds": receipt["active_elapsed_seconds"],
                                  "model_revision": receipt["model_revision"], "workers": 2,
                                  "slots_sealed": 600},
            "truth_accessed": False, "generated_predictions": 0}


def safety_hook(output, synthetic_data):
    """Restrict CSV access to the fresh invented fixture and all writes to this output."""
    def writable(path):
        c.require(Path(os.fsdecode(path)).resolve().is_relative_to(output),
                  "Write outside the fresh synthetic output")
    def hook(event, args):
        if event == "import" and args[0].split(".")[0] in MODEL_IMPORTS:
            raise PermissionError("Model imports are forbidden")
        if event.startswith("socket.") or event in {"os.system", "os.posix_spawn"}:
            raise PermissionError("Network and shell execution are forbidden")
        if event == "subprocess.Popen":
            program, command = args[:2]
            c.require(Path(os.fsdecode(program)).name == "git" and command[1] == "-C"
                      and (command[3] in {"show", "rev-parse", "check-ignore", "ls-files"}
                           or command[3:5] == ["worktree", "list"]), "Only local read-only Git is permitted")
        if event == "open" and isinstance(args[0], (str, bytes)):
            path = Path(os.fsdecode(args[0])).resolve()
            suffix = path.suffix.lower()
            if suffix in {".csv", ".tsv", ".parquet", ".npz"}:
                c.require(synthetic_data is not None and path.parent == synthetic_data
                          and path.name in {"transactions.csv", "asset_information.csv",
                                            "customer_information.csv", "close_prices.csv"},
                          "Only generated synthetic Starter CSVs can be read")
            c.require(suffix not in {".safetensors", ".gguf", ".pt", ".pth"}
                      and (path.name not in {"truth.json", "ground_truth.json", "labels.json"}
                           or path.is_relative_to(output)), "Model and outcome access forbidden")
            if args[2] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
                writable(args[0])
        if event in {"os.remove", "os.rmdir", "os.mkdir", "os.chmod", "os.chown", "os.utime"}:
            writable(args[0])
        if event in {"os.rename", "os.link", "os.symlink"}:
            writable(args[0])
            writable(args[1])
    return hook


def synthetic_evaluation(directory):
    from hw3.analysis.april300_baselines import build_baselines
    from hw3.analysis.april300_truth_adapter import build_truth
    from hw3.tests.april300_accuracy_fixture import make_case

    raw, pins = make_case(directory)
    predictions = verify_predictions(*raw, pins=pins)
    truth = build_truth(directory, predictions.inputs)
    baselines = build_baselines(directory, predictions.inputs)
    summary, private = evaluate_accuracy(predictions, truth, baselines)
    summary["scope"] = "invented_csv_demo_only"
    summary["synthetic_input_csv_sha256"] = {p.name: c.sha(p.read_bytes()) for p in sorted(directory.glob("*.csv"))}
    return summary, private, truth


def render_demo(summary):
    lines = ["# Synthetic April accuracy handoff", "", "All values below use invented data only.", "",
             f"{summary['users']} users, {summary['nonempty_truth_users']} with nonempty truth.", "",
             "| Method | All-user nDCG@10 | Nonempty nDCG@10 |", "| --- | ---: | ---: |"]
    for method, label in PAPER_LABELS.items():
        values = summary["methods"][method]
        all_users, nonempty = (values[key] for key in ("ndcg_at_10_all_users", "ndcg_at_10_nonempty"))
        lines.append(f"| {label} | {all_users:.4f} | {nonempty:.4f} |")
    return ("\n".join(lines) + "\n").encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--synthetic", action="store_true", help="Score an internally invented CSV fixture")
    modes.add_argument("--verify-sealed", action="store_true", help="Verify original predictions without scoring")
    args = parser.parse_args()
    c.require(not sys.flags.optimize and all(os.environ.get(k) == v for k, v in {
        "PYTHONHASHSEED": "0", "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1",
    }.items()), "Use fresh unoptimized, offline, hash-seed-0 Python")
    c.require(not MODEL_IMPORTS & sys.modules.keys(), "Do not load inference frameworks")
    old_umask = os.umask(0o077)
    try:
        target_root = ROOT/"outputs"
        c.require(target_root.resolve() == target_root, "Output root may not be linked")
        git("check-ignore", "--", "outputs/april300-accuracy-probe/summary.json")
        target_root.mkdir(exist_ok=True)
        output = Path(tempfile.mkdtemp(prefix="april300-accuracy-", dir=target_root))
        fixture = output/"invented-csv" if args.synthetic else None
        sys.addaudithook(safety_hook(output, fixture))
        pins = source_pins()
        started = time.perf_counter()
        if args.synthetic:
            fixture.mkdir()
            summary, private, truth = synthetic_evaluation(fixture)
            objects = {"per_user.json": c.canonical(private), "synthetic_truth.json": c.canonical(truth),
                       "REPORT.md": render_demo(summary)}
        else:
            summary = verify_sealed()
            objects = {}
        c.require(source_pins() == pins and not MODEL_IMPORTS & sys.modules.keys(), "Source or model state changed")
        summary.update(source_sha256=pins, analysis_revision=git("rev-parse", "HEAD").decode().strip(),
                       python=sys.version, real_truth_accessed=False, elapsed_seconds=time.perf_counter() - started)
        objects["summary.json"] = c.canonical(summary)
        if fixture:
            for path in sorted(fixture.glob("*.csv")):
                objects[path.relative_to(output).as_posix()] = path.read_bytes()
        for name, raw in sorted(objects.items()):
            git("check-ignore", "--", str(output/name))
            if name.startswith("invented-csv/"):
                continue
            with (output/name).open("xb") as stream:
                stream.write(raw)
        git("check-ignore", "--", str(output/"SHA256SUMS"))
        with (output/"SHA256SUMS").open("x", encoding="ascii") as stream:
            stream.writelines(f"{c.sha(raw)}  {name}\n" for name, raw in sorted(objects.items()))
    finally:
        os.umask(old_umask)
    print(f"Verified {summary['scope']}; local output {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
