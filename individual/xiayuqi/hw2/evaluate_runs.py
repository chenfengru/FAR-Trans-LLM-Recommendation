"""Validate saved runs and evaluate fixed predictions; never tune or run a model."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import sys
import time
from pathlib import Path

from audit_coverage import HERE, ROOT, calculate_ndcg, future_truth, generate, require

BASELINES = ("popularity", "cbf", "latest_buy", "latest_buy_or_sell")
NAMES = {"popularity": "Popularity", "cbf": "CBF", "latest_buy": "Latest buy",
         "latest_buy_or_sell": "Latest buy or sell"}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()]


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def validate_protocol(protocol, reference=None):
    payload = {k: v for k, v in protocol.items() if k != "protocol_hash"}
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    require(protocol.get("protocol_hash") == digest, "Full protocol_hash is invalid")
    users = protocol["users"]
    require(len(users) == 100 and len(set(users)) == 100, "Require 100 unique users")
    require(protocol["cutoff"] == "2021-06-01" and protocol["end_exclusive"] == "2021-07-01"
            and protocol["candidate_count"] == 50 and protocol["k"] == 10
            and protocol["cohort_selection"] == "warm" and protocol["exclude_seen"] is False
            and protocol["empty_truth_policy"] == "zero in primary mean; nonempty mean also reported",
            "Require unchanged teaching settings and empty-truth policy")
    if reference is not None:
        require(users == reference["users"], "Different users or user order")
        require(protocol == reference, "Full protocol differs from reference")
    return digest


def validate_contexts(rows, users, expected):
    require([r["user_id"] for r in rows] == users, "Context user order/retention differs")
    for row in rows:
        candidates = [asset["id"] for asset in row["candidate_assets"]]
        require(len(candidates) == 50 and len(set(candidates)) == 50, "Invalid top-50 pool")
        require(row == expected[row["user_id"]],
                "Fixed ordered CBF pools or historical contexts differ")


def validate_predictions(rows, users, contexts, methods):
    require(set(r["method"] for r in rows) == set(methods), "Prediction methods differ")
    predictions = {}
    for method in methods:
        selected = [r for r in rows if r["method"] == method]
        require(len(selected) == len(users) * 10, "Missing/extra Top-10 prediction rows")
        for index, uid in enumerate(users):
            block = selected[index * 10:(index + 1) * 10]
            require([r["user_id"] for r in block] == [uid] * 10,
                    "Prediction users/order differ, including empty-truth users")
            require([int(r["rank"]) for r in block] == list(range(1, 11)), "Invalid rank sequence")
            ids = [r["ISIN"] for r in block]
            require(all(isinstance(i, str) and i for i in ids) and len(set(ids)) == 10,
                    "Top-10 IDs must be unique and nonempty")
            require(set(ids) <= set(contexts[uid]["eligible_asset_ids"]), "Ineligible prediction ID")
            if method in ("custom", "cbf"):
                candidates = [a["id"] for a in contexts[uid]["candidate_assets"]]
                require(set(ids) <= set(candidates), "Ranker output outside fixed CBF top-50 pool")
                if method == "cbf":
                    require(ids == candidates[:10], "CBF predictions disagree with fixed candidate order")
            predictions[(uid, method)] = ids
    return predictions


def close(actual, expected, label):
    require(isinstance(actual, (int, float)) and not isinstance(actual, bool)
            and math.isfinite(actual) and math.isclose(actual, expected, rel_tol=0, abs_tol=1e-12),
            f"Incorrect {label}")


def validate_scores(rows, metrics, users, methods, truth, predictions):
    require(set(r["method"] for r in rows) == set(methods), "Per-user methods differ")
    require(set(metrics["methods"]) == set(methods), "Aggregate methods differ")
    computed = {}
    for method in methods:
        selected = [r for r in rows if r["method"] == method]
        require([r["user_id"] for r in selected] == users, "Per-user rows/order/empty users differ")
        values, nonempty = [], []
        for row, uid in zip(selected, users):
            require(int(row["relevant_count"]) == len(truth[uid]), "Wrong eligible truth count")
            value = calculate_ndcg(predictions[(uid, method)], truth[uid])["ndcg"]
            close(float(row["ndcg_at_10"]), value, "per-user nDCG")
            values.append(value)
            if truth[uid]:
                nonempty.append(value)
        computed[method] = {
            "users": len(users), "nonempty_truth_users": len(nonempty),
            "empty_truth_users": len(users) - len(nonempty),
            "ndcg_at_10": sum(values) / len(values),
            "ndcg_at_10_nonempty": sum(nonempty) / len(nonempty) if nonempty else None,
        }
        for key, expected in computed[method].items():
            actual = metrics["methods"][method][key]
            if expected is None:
                require(actual is None, f"Incorrect {key}")
            elif key.endswith("users"):
                require(type(actual) is int and actual == expected, f"Incorrect {key}")
            else:
                close(actual, expected, key)
    return computed


def validate_events(events, users, digest, starter_failures):
    require([e["user_id"] for e in events] == users, "Failure log must retain every user in order")
    starter_ids = [f["user_id"] for f in starter_failures]
    require(len(starter_ids) == len(set(starter_ids)) and set(starter_ids) <= set(users),
            "Invalid Starter failure records")
    counts = {"failed_cases": 0, "fallback_cases": 0, "repaired_cases": 0,
              "starter_cbf_fallback_cases": len(starter_ids),
              "cbf_fallback_cases": 0, "deterministic_control_fallback_cases": 0}
    for event in events:
        require(event["protocol_hash"] == digest, "Failure log protocol_hash differs")
        require(type(event["failed"]) is bool and type(event["repaired"]) is bool,
                "Failure/repair flags must be explicit booleans")
        fallback = event["fallback"]
        require(fallback in (None, "cbf", "deterministic_control"), "Unknown fallback target")
        require(not (fallback or event["repaired"]) or event["failed"],
                "Fallback/repair must be recorded as a failed original attempt")
        if event["user_id"] in starter_ids:
            require(event["failed"] and fallback == "cbf", "Unreported Starter CBF fallback")
        counts["failed_cases"] += event["failed"]
        counts["repaired_cases"] += event["repaired"]
        counts["fallback_cases"] += fallback is not None
        if fallback:
            counts[f"{fallback}_fallback_cases"] += 1
    return counts


def elapsed(value):
    require(type(value) in (int, float) and math.isfinite(value) and value >= 0,
            "Elapsed seconds must be a finite nonnegative number")
    return value


def validate_run(directory, reference, contexts, truth, custom=False, control_predictions=None):
    protocol = read_json(directory / "protocol.json")
    digest = validate_protocol(protocol, reference)
    users = protocol["users"]
    validate_contexts(read_jsonl(directory / "contexts.jsonl"), users, contexts)
    methods = BASELINES + (("custom",) if custom else ())
    predictions = validate_predictions(read_csv(directory / "predictions.csv"), users, contexts, methods)
    metrics = read_json(directory / "metrics.json")
    require(metrics["protocol_hash"] == digest, "metrics.json full protocol_hash differs")
    computed = validate_scores(read_csv(directory / "per_user.csv"), metrics, users, methods,
                               truth, predictions)
    failures = metrics["custom_failures"]
    require(isinstance(failures, list), "custom_failures must be an explicit list")
    if custom:
        metadata = read_json(directory / "evaluation-run.json")
        require(metadata["protocol_hash"] == digest, "Run metadata protocol_hash differs")
        events = read_jsonl(directory / "evaluation-events.jsonl")
        counts = validate_events(events, users, digest, failures)
        for event in events:
            uid = event["user_id"]
            if event["fallback"] == "cbf":
                require(predictions[(uid, "custom")] == predictions[(uid, "cbf")],
                        "Claimed CBF fallback does not match actual output")
            elif event["fallback"] == "deterministic_control":
                require(control_predictions is not None, "Provide control run to verify deterministic fallback")
                require(predictions[(uid, "custom")] == control_predictions[(uid, "custom")],
                        "Claimed deterministic fallback does not match actual output")
    else:
        require(failures == [], "Baseline-only run contains custom failures")
        metadata, counts = {}, {"failed_cases": 0, "fallback_cases": 0, "repaired_cases": 0}
    return computed, counts, metadata, predictions


def timing(metadata, method):
    method_times = metadata.get("method_elapsed_seconds", {})
    if method in method_times:
        return {"seconds": elapsed(method_times[method]), "scope": "method-specific"}
    value = metadata.get("whole_run_elapsed_seconds")
    return {"seconds": elapsed(value) if value is not None else None,
            "scope": "whole run" if value is not None else "not measured"}


def markdown(summary):
    lines = ["# Validated saved-run evaluation", "",
             "| Method | Status | Users | Future purchases | Empty truth | nDCG@10 all | nDCG@10 nonempty | Runtime | Failed | Fallback | Repaired |",
             "| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: |"]
    for row in summary["rows"]:
        if row["status"] == "not run":
            lines.append(f"| {row['method']} | not run | — | — | — | — | — | — | — | — | — |")
            continue
        runtime = row["runtime"]
        text = (f"{runtime['seconds']:.6f} s ({runtime['scope']})"
                if runtime["seconds"] is not None else "not measured")
        nonempty = row["ndcg_at_10_nonempty"]
        display_nonempty = f"{nonempty:.4f}" if nonempty is not None else "n/a"
        lines.append(f"| {row['method']} | measured | {row['users']} | {row['nonempty_truth_users']} | "
                     f"{row['empty_truth_users']} | {row['ndcg_at_10']:.4f} | {display_nonempty} | "
                     f"{text} | {row['failed_cases']} | {row['fallback_cases']} | {row['repaired_cases']} |")
    lines += ["", "Whole-run times refer to their source runs, not four independently timed methods; do not sum repeated values.",
              "Failures, fallbacks and repairs may overlap. No failed user is omitted; invalid final rankings reject the run.",
              "Custom rows remain not run unless actual run artifacts and explicit event logs validate.",
              "", "Full protocol SHA-256:", "", f"`{summary['protocol_hash']}`", "",
              f"Evaluation-only validation elapsed: {summary['evaluation_elapsed_seconds']:.6f} s (not recommendation runtime).",
              "", "All scores are independently recomputed from frozen predictions and eligible future purchases.",
              "Future labels are used for evaluation only; candidate generation is neither tuned nor changed.",
              "AI-executed validation does not replace Xia Yuqi's personal verification.", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-run", type=Path, default=HERE / "local/baseline")
    parser.add_argument("--control-run", type=Path)
    parser.add_argument("--llm-run", type=Path)
    parser.add_argument("--baseline-timing", type=Path, default=HERE / "run-summary.json")
    args = parser.parse_args()
    before = time.perf_counter()
    reference = read_json(args.baseline_run / "protocol.json")
    digest = validate_protocol(reference)
    for name, expected in reference["source_sha256"].items():
        require(hashlib.sha256((ROOT / "data" / name).read_bytes()).hexdigest() == expected,
                "Source CSV hash differs")
    # Freeze/verify all history-only candidates before scanning evaluation labels.
    users, contexts, _, assets, _ = generate(ROOT / "data", reference["cutoff"])
    require(users == reference["users"] and sorted(assets) == reference["eligible_assets"],
            "Reference cohort or eligibility differs from historical generation")
    truth, _ = future_truth(ROOT / "data", users, set(assets), reference["cutoff"], reference["end_exclusive"])
    rows = []
    computed, counts, _, _ = validate_run(args.baseline_run, reference, contexts, truth)
    baseline_metadata = {}
    if args.baseline_timing.exists():
        recorded = read_json(args.baseline_timing)["baseline"]
        require(recorded["protocol_hash"] == digest and recorded["returncode"] == 0,
                "Baseline timing record is incompatible")
        recorded_path = Path(recorded["output_directory"])
        if not recorded_path.is_absolute():
            recorded_path = ROOT / recorded_path
        require(recorded_path.resolve() == args.baseline_run.resolve(), "Timing record belongs to another run")
        baseline_metadata = {"whole_run_elapsed_seconds": recorded["elapsed_seconds"]}
    for method in BASELINES:
        rows.append({"method": NAMES[method], "status": "measured", **computed[method],
                     **counts, "runtime": timing(baseline_metadata, method)})
    control_predictions = None
    for name, directory in (("Deterministic control", args.control_run), ("LLM", args.llm_run)):
        if directory is None:
            rows.append({"method": name, "status": "not run"})
            continue
        results, events, metadata, predictions = validate_run(
            directory, reference, contexts, truth, custom=True, control_predictions=control_predictions)
        if name == "Deterministic control":
            control_predictions = predictions
        rows.append({"method": name, "status": "measured", **results["custom"],
                     **events, "runtime": timing(metadata, "custom")})
    summary = {"protocol_hash": digest, "command": [sys.executable, *sys.argv],
               "validation": "passed: full hashes, 100 ordered users, fixed ordered candidates, unique eligible Top-10, empty users, scores, event counts",
               "rows": rows, "evaluation_elapsed_seconds": time.perf_counter() - before}
    (HERE / "evaluation-summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    report = markdown(summary)
    (HERE / "EVALUATION_RESULTS.md").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
