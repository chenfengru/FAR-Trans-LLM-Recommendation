"""Validate saved runs and evaluate fixed predictions; never tune or run a model."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import time
from collections import Counter
from itertools import combinations
from pathlib import Path

from audit_coverage import HERE, ROOT, calculate_ndcg, future_truth, generate, require

BASELINES = ("popularity", "cbf", "latest_buy", "latest_buy_or_sell")
NAMES = {"popularity": "Popularity", "cbf": "CBF", "latest_buy": "Latest buy",
         "latest_buy_or_sell": "Latest buy or sell"}
SOURCE_FILES = ("transactions.csv", "asset_information.csv", "customer_information.csv", "close_prices.csv")
PAIR_TIE_TOLERANCE = 1e-12
PARSING_OPERATIONS = {"markdown_fence_extraction", "json_array_extraction"}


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


def validate_scores(rows, metrics, users, methods, truth, predictions, per_user_sink=None):
    require(set(r["method"] for r in rows) == set(methods), "Per-user methods differ")
    require(set(metrics["methods"]) == set(methods), "Aggregate methods differ")
    computed = {}
    for method in methods:
        selected = [r for r in rows if r["method"] == method]
        require([r["user_id"] for r in selected] == users, "Per-user rows/order/empty users differ")
        values, nonempty = [], []
        user_scores = {}
        for row, uid in zip(selected, users):
            require(int(row["relevant_count"]) == len(truth[uid]), "Wrong eligible truth count")
            value = calculate_ndcg(predictions[(uid, method)], truth[uid])["ndcg"]
            close(float(row["ndcg_at_10"]), value, "per-user nDCG")
            values.append(value)
            user_scores[uid] = value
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
        if per_user_sink is not None:
            per_user_sink[method] = user_scores
    return computed


def validate_events(events, users, digest, starter_failures, schema_version=1):
    require(type(schema_version) is int and schema_version in (1, 2), "Unsupported event schema version")
    require([e["user_id"] for e in events] == users, "Failure log must retain every user in order")
    starter_ids = [f["user_id"] for f in starter_failures]
    require(len(starter_ids) == len(set(starter_ids)) and set(starter_ids) <= set(users),
            "Invalid Starter failure records")
    counts = {"failed_cases": 0, "fallback_cases": 0, "repaired_cases": 0,
              "starter_cbf_fallback_cases": len(starter_ids),
              "cbf_fallback_cases": 0, "deterministic_control_fallback_cases": 0}
    raw_valid = parsed_valid = operation_cases = operation_total = 0
    operations = Counter()
    for event in events:
        require(event["protocol_hash"] == digest, "Failure log protocol_hash differs")
        require(type(event["failed"]) is bool and type(event["repaired"]) is bool,
                "Failure/repair flags must be explicit booleans")
        fallback = event["fallback"]
        require(fallback in (None, "cbf", "deterministic_control"), "Unknown fallback target")
        if schema_version == 1:
            require(not (fallback or event["repaired"]) or event["failed"],
                    "Fallback/repair must be recorded as a failed original attempt")
        else:
            require(type(event.get("raw_output_valid")) is bool and type(event.get("parsed_output_valid")) is bool,
                    "v2 requires explicit raw_output_valid and parsed_output_valid")
            performed = event.get("parsing_operations")
            require(type(performed) is list and all(type(op) is str and op in PARSING_OPERATIONS for op in performed)
                    and len(performed) == len(set(performed)), "Unknown/duplicate parsing operation")
            require(event["repaired"] == bool(performed), "repaired must identify logged parsing extractions")
            require(not event["raw_output_valid"] or (event["parsed_output_valid"] and not performed),
                    "Native-valid output cannot need extraction or become parsed-invalid")
            require(not (event["parsed_output_valid"] and not event["raw_output_valid"]) or bool(performed),
                    "Parsed-only validity requires an explicit operation")
            require(event["failed"] == (not event["parsed_output_valid"]),
                    "v2 failed records unusable output after allowed parsing, not fence extraction alone")
            require((fallback is not None) == event["failed"],
                    "Scored v2 failures require explicit fallback; valid LLM output cannot be fallback")
            raw_valid += event["raw_output_valid"]
            parsed_valid += event["parsed_output_valid"]
            operation_cases += bool(performed)
            operation_total += len(performed)
            operations.update(performed)
        if event["user_id"] in starter_ids:
            require(event["failed"] and fallback == "cbf", "Unreported Starter CBF fallback")
        counts["failed_cases"] += event["failed"]
        counts["repaired_cases"] += event["repaired"]
        counts["fallback_cases"] += fallback is not None
        if fallback:
            counts[f"{fallback}_fallback_cases"] += 1
    counts.update(event_schema_version=schema_version,
                  originally_valid_llm_outputs=raw_valid if schema_version == 2 else None,
                  valid_after_allowed_parsing=parsed_valid if schema_version == 2 else None,
                  parsing_operation_cases=operation_cases if schema_version == 2 else None,
                  parsing_operations_total=operation_total if schema_version == 2 else None,
                  parsing_operations=dict(operations) if schema_version == 2 else None,
                  original_output_accounting="explicit_v2" if schema_version == 2 else "unknown_in_legacy_events")
    return counts


def elapsed(value):
    require(type(value) in (int, float) and math.isfinite(value) and value >= 0,
            "Elapsed seconds must be a finite nonnegative number")
    return value


def inspect_run(directory, reference, contexts, custom=False, control_predictions=None,
                reference_predictions=None, run_kind=None, manifest_sha256=None):
    """Validate the complete documented artifact/log contract before reading labels."""
    directory = Path(directory)
    names = ["protocol.json", "contexts.jsonl", "predictions.csv", "metrics.json", "per_user.csv"]
    if custom:
        names += ["evaluation-run.json", "evaluation-events.jsonl"]
    for name in names:
        require((directory / name).is_file(), f"Missing required Starter artifact: {name}")
    original_hashes = {name: hashlib.sha256((directory / name).read_bytes()).hexdigest() for name in names}
    protocol = read_json(directory / "protocol.json")
    digest = validate_protocol(protocol, reference)
    users = protocol["users"]
    validate_contexts(read_jsonl(directory / "contexts.jsonl"), users, contexts)
    methods = BASELINES + (("custom",) if custom else ())
    predictions = validate_predictions(read_csv(directory / "predictions.csv"), users, contexts, methods)
    if reference_predictions is not None:
        require(all(predictions[(uid, method)] == reference_predictions[(uid, method)]
                    for uid in users for method in BASELINES), "Supplied baselines changed across runs")
    metadata = read_json(directory / "evaluation-run.json") if custom else {}
    if custom:
        require(metadata["protocol_hash"] == digest, "Run metadata protocol_hash differs")
        if manifest_sha256 is not None:
            require(metadata.get("manifest_sha256") == manifest_sha256, "Run does not bind the same feature manifest")
        if run_kind == "llm":
            require(metadata.get("event_schema_version") == 2,
                    "LLM accounting requires documented event_schema_version=2, not guessed native journal fields")
    metrics = read_json(directory / "metrics.json")
    require(metrics["protocol_hash"] == digest, "metrics.json full protocol_hash differs")
    per_user_rows = read_csv(directory / "per_user.csv")
    failures = metrics["custom_failures"]
    require(isinstance(failures, list), "custom_failures must be an explicit list")
    if custom:
        events = read_jsonl(directory / "evaluation-events.jsonl")
        counts = validate_events(events, users, digest, failures, metadata.get("event_schema_version", 1))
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
    return {"directory": directory, "methods": methods, "metrics": metrics,
            "per_user_rows": per_user_rows, "counts": counts, "metadata": metadata,
            "predictions": predictions, "artifact_sha256": original_hashes}


def score_inspected_run(bundle, users, truth, per_user_sink=None):
    return validate_scores(bundle["per_user_rows"], bundle["metrics"], users, bundle["methods"],
                           truth, bundle["predictions"], per_user_sink)


def validate_run(directory, reference, contexts, truth, custom=False, control_predictions=None,
                 reference_predictions=None, per_user_sink=None, run_kind=None, manifest_sha256=None):
    """Backward-compatible single-run API; the CLI preflights all runs before any scoring."""
    bundle = inspect_run(directory, reference, contexts, custom, control_predictions,
                         reference_predictions, run_kind, manifest_sha256)
    computed = score_inspected_run(bundle, reference["users"], truth, per_user_sink)
    return computed, bundle["counts"], bundle["metadata"], bundle["predictions"]


def paired_comparisons(users, truth, scores_by_method):
    """All available unordered pairs; later method minus earlier comparator. No user filtering."""
    require(len(users) == len(set(users)) and set(truth) == set(users), "Paired cohort/truth differs")
    for method, scores in scores_by_method.items():
        require(list(scores) == users, "Paired score user order/retention differs")
        for uid, value in scores.items():
            require(type(value) in (int, float) and math.isfinite(value) and 0 <= value <= 1,
                    "Invalid paired nDCG value")
            require(bool(truth[uid]) or value == 0, "Empty-truth paired scores must be zero")
    aggregates, private = [], []
    for comparator, method in combinations(scores_by_method, 2):
        records = []
        for uid in users:
            difference = scores_by_method[method][uid] - scores_by_method[comparator][uid]
            classification = "win" if difference > PAIR_TIE_TOLERANCE else (
                "loss" if difference < -PAIR_TIE_TOLERANCE else "tie")
            record = {"user_id": uid, "method": method, "comparator": comparator,
                      "nonempty_truth": bool(truth[uid]), "method_ndcg": scores_by_method[method][uid],
                      "comparator_ndcg": scores_by_method[comparator][uid],
                      "difference": difference, "classification": classification}
            records.append(record)
            private.append(record)
        groups = {}
        for name, selected in (("all_users", records),
                               ("nonempty_truth_users", [r for r in records if r["nonempty_truth"]])):
            groups[name] = {"users": len(selected),
                           "mean_difference": sum(r["difference"] for r in selected) / len(selected) if selected else None,
                           "wins": sum(r["classification"] == "win" for r in selected),
                           "ties": sum(r["classification"] == "tie" for r in selected),
                           "losses": sum(r["classification"] == "loss" for r in selected)}
        aggregates.append({"method": method, "comparator": comparator, "direction": "method minus comparator",
                           "tie_absolute_tolerance": PAIR_TIE_TOLERANCE, **groups})
    return aggregates, private


def json_pointer(document, pointer):
    require(type(pointer) is str and (pointer == "" or pointer.startswith("/")), "Invalid timing JSON pointer")
    value = document
    for token in pointer.split("/")[1:] if pointer else []:
        token = token.replace("~1", "/").replace("~0", "~")
        try:
            if type(value) is list:
                require(re.fullmatch(r"0|[1-9][0-9]*", token) is not None, "Timing array pointer must be an index")
                value = value[int(token)]
            else:
                value = value[token]
        except (KeyError, IndexError, TypeError):
            raise ValueError("Timing evidence JSON pointer does not exist") from None
    return value


def phase_timings(metadata, method, run_dir):
    """Only explicit, evidence-linked v2 fields identify inference vs scoring."""
    missing = {"seconds": None, "scope": "not measured"}
    result = {"inference": dict(missing), "scoring": dict(missing), "legacy_unclassified": timing(metadata, method)}
    version = metadata.get("timing_schema_version", 1)
    require(type(version) is int and version in (1, 2), "Unsupported timing schema version")
    if version == 1:
        require("timings" not in metadata, "Phase timing fields require timing_schema_version=2")
        return result
    require(type(metadata.get("timings")) is dict and set(metadata["timings"]) <= {"inference", "scoring"},
            "v2 timing phases must be explicit inference/scoring")
    for phase, measurement in metadata["timings"].items():
        require(type(measurement) is dict, "Timing phase must be a documented object")
        seconds = elapsed(measurement["seconds"])
        scope = measurement["scope"]
        require(scope in ("whole_run", "method_specific"), "Unknown timing scope")
        if scope == "method_specific":
            require(measurement.get("method") in (*BASELINES, "custom"), "Method-specific timing requires method")
        relative = Path(measurement["evidence_file"])
        root = Path(run_dir).resolve()
        evidence = (root / relative).resolve()
        require(not relative.is_absolute() and evidence.is_relative_to(root), "Timing evidence must stay inside its run")
        expected_hash = measurement["evidence_sha256"]
        require(type(expected_hash) is str and re.fullmatch(r"[0-9a-f]{64}", expected_hash) is not None,
                "Timing evidence requires a full SHA-256")
        require(evidence.is_file() and hashlib.sha256(evidence.read_bytes()).hexdigest() == expected_hash,
                "Timing evidence file/hash differs")
        close(json_pointer(read_json(evidence), measurement["seconds_json_pointer"]), seconds, "timing evidence value")
        require(type(measurement.get("measurement_description")) is str and measurement["measurement_description"].strip(),
                "Timing measurement description required")
        if scope == "method_specific" and measurement["method"] != method:
            continue
        result[phase] = {"seconds": seconds, "scope": scope.replace("_", "-"),
                         "evidence_file": relative.as_posix(), "evidence_sha256": expected_hash,
                         "measurement_description": measurement["measurement_description"]}
    return result


def timing(metadata, method):
    method_times = metadata.get("method_elapsed_seconds", {})
    if method in method_times:
        return {"seconds": elapsed(method_times[method]), "scope": "method-specific"}
    value = metadata.get("whole_run_elapsed_seconds")
    return {"seconds": elapsed(value) if value is not None else None,
            "scope": "whole run" if value is not None else "not measured"}


def markdown(summary):
    lines = ["# Validated saved-run evaluation", "",
             "| Method | Status | Users | Future purchases | Empty truth | nDCG@10 all | nDCG@10 nonempty | Legacy/unclassified runtime | Failed | Fallback | Repaired |",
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
              "Legacy timing has no verified inference/scoring phase and is never relabeled as model runtime.",
              "Failures, fallbacks and repairs may overlap. No failed user is omitted; invalid final rankings reject the run.",
              "Custom rows remain not run unless actual run artifacts and explicit event logs validate.",
              "", "Full protocol SHA-256:", "", f"`{summary['protocol_hash']}`", "",
              f"Evaluation-only validation elapsed: {summary['evaluation_elapsed_seconds']:.6f} s (not recommendation runtime).",
              "", "All scores are independently recomputed from frozen predictions and eligible future purchases.",
              "Future labels are used for evaluation only; candidate generation is neither tuned nor changed.",
              "AI-executed validation does not replace Xia Yuqi's personal verification.", ""]
    if "paired_comparisons" in summary:
        lines += ["## Phase-specific timing", "", "| Method | Inference | Scoring |",
                  "| --- | --- | --- |"]
        for row in summary["rows"]:
            if row["status"] == "not run":
                continue
            displays = []
            for phase in ("inference", "scoring"):
                measurement = row["phase_timings"][phase]
                displays.append(f"{measurement['seconds']:.6f} s ({measurement['scope']})"
                                if measurement["seconds"] is not None else "not measured")
            lines.append(f"| {row['method']} | {displays[0]} | {displays[1]} |")
        lines += ["", "## Paired comparisons", "",
                  "Direction: method minus comparator. Mean deltas use full precision; the 1e-12 tolerance only classifies ties.",
                  "", "| Method - comparator | Cohort | Users | Mean delta | Wins | Ties | Losses |",
                  "| --- | --- | ---: | ---: | ---: | ---: | ---: |"]
        for pair in summary["paired_comparisons"]:
            for cohort in ("all_users", "nonempty_truth_users"):
                group = pair[cohort]
                mean = f"{group['mean_difference']:.4f}" if group["mean_difference"] is not None else "n/a"
                lines.append(f"| {pair['method']} - {pair['comparator']} | {cohort} | {group['users']} | "
                             f"{mean} | {group['wins']} | {group['ties']} | {group['losses']} |")
        lines += ["", "## LLM original-output accounting", ""]
        llm = next((row for row in summary["rows"] if row.get("role") == "llm" and row["status"] != "not run"), None)
        if llm is None:
            lines.append("LLM not run; original-output validity and parsing counts are not fabricated.")
        else:
            for key in ("originally_valid_llm_outputs", "valid_after_allowed_parsing", "parsing_operation_cases",
                        "parsing_operations_total", "failed_cases", "deterministic_control_fallback_cases",
                        "cbf_fallback_cases"):
                value = llm.get(key)
                lines.append(f"- {key}: {value if value is not None else 'unknown'}")
        lines += ["", "Per-user scores/differences stay in the private output directory. No user IDs appear in this report.", ""]
    return "\n".join(lines)


def validate_feature_binding(manifest_path, expected_sha256, reference, contexts):
    from feature_interface_v2 import comparison_digests
    require(manifest_path is not None and expected_sha256 is not None,
            "Custom runs require --feature-manifest and its explicit recorded SHA-256")
    require(type(expected_sha256) is str and re.fullmatch(r"[0-9a-f]{64}", expected_sha256), "Invalid manifest SHA-256")
    content = Path(manifest_path).read_bytes()
    require(hashlib.sha256(content).hexdigest() == expected_sha256, "Feature manifest byte hash differs")
    document = json.loads(content)
    require(document["protocol_hash"] == reference["protocol_hash"] and document["cutoff_exclusive"] == reference["cutoff"],
            "Feature manifest protocol differs")
    require([entry["user_id"] for entry in document["users"]] == reference["users"], "Feature manifest user order differs")
    require(all(entry["candidate_ids"] == [asset["id"] for asset in contexts[entry["user_id"]]["candidate_assets"]]
                for entry in document["users"]), "Feature manifest ordered pools differ")
    report, _ = comparison_digests(document)  # validates exact schema and six-decimal values, no feature generation.
    return {key: report[key] for key in ("specification", "ordered_users_sha256", "ordered_candidates_sha256",
                                         "ordered_six_decimal_features_sha256")}


def baseline_timing_metadata(path, baseline_run, digest):
    if path is None:
        return {}
    source = read_json(Path(path))
    if "baseline" not in source:
        require(source["protocol_hash"] == digest, "Baseline timing protocol differs")
        return source
    recorded = source["baseline"]
    require(recorded["protocol_hash"] == digest and recorded["returncode"] == 0, "Baseline timing record is incompatible")
    recorded_path = Path(recorded["output_directory"])
    if not recorded_path.is_absolute():
        recorded_path = ROOT / recorded_path
    require(recorded_path.resolve() == Path(baseline_run).resolve(), "Timing record belongs to another run")
    return {"whole_run_elapsed_seconds": elapsed(recorded["elapsed_seconds"])}


def public_phase_timings(metadata, method, run_dir):
    checked = phase_timings(metadata, method, run_dir)
    # Do not publish arbitrary private evidence paths/descriptions/JSON pointers.
    return {phase: {key: value for key, value in checked[phase].items()
                    if key in ("seconds", "scope", "evidence_sha256")}
            for phase in ("inference", "scoring")}


def evaluate_artifacts(data_dir, baseline_run, control_run=None, llm_run=None,
                       baseline_timing=None, feature_manifest=None, feature_manifest_sha256=None):
    """Explicit-path saved-artifact evaluation. Called only when handoff is complete."""
    require(os.environ.get("PYTHONHASHSEED") == "0", "Launch a fresh evaluator process with PYTHONHASHSEED=0")
    before = time.perf_counter()
    data_dir, baseline_run = Path(data_dir).resolve(), Path(baseline_run).resolve()
    reference = read_json(baseline_run / "protocol.json")
    digest = validate_protocol(reference)
    require(set(reference["source_sha256"]) == set(SOURCE_FILES), "Require exactly the four documented source CSV hashes")
    for name, expected in reference["source_sha256"].items():
        require(type(expected) is str and re.fullmatch(r"[0-9a-f]{64}", expected), "Invalid source SHA-256")
        require(hashlib.sha256((data_dir / name).read_bytes()).hexdigest() == expected,
                "Source CSV hash differs")
    # Freeze/verify all history-only candidates before scanning evaluation labels.
    users, contexts, _, assets, _ = generate(data_dir, reference["cutoff"])
    require(users == reference["users"] and sorted(assets) == reference["eligible_assets"],
            "Reference cohort or eligibility differs from historical generation")
    feature_content = None
    if (control_run is not None or llm_run is not None or feature_manifest is not None
            or feature_manifest_sha256 is not None):
        feature_content = validate_feature_binding(feature_manifest, feature_manifest_sha256, reference, contexts)
    baseline_bundle = inspect_run(baseline_run, reference, contexts)
    reference_predictions = baseline_bundle["predictions"]
    baseline_metadata = baseline_timing_metadata(baseline_timing, baseline_run, digest)
    baseline_timing_hash = hashlib.sha256(Path(baseline_timing).read_bytes()).hexdigest() if baseline_timing is not None else None
    phase_records = {method: public_phase_timings(baseline_metadata, method, baseline_run) for method in BASELINES}
    custom_bundles = {}
    for role, directory in (("control", control_run), ("llm", llm_run)):
        if directory is None:
            continue
        bundle = inspect_run(Path(directory), reference, contexts, custom=True,
            control_predictions=custom_bundles["control"]["predictions"] if "control" in custom_bundles else None,
            reference_predictions=reference_predictions, run_kind=role, manifest_sha256=feature_manifest_sha256)
        custom_bundles[role] = bundle
        phase_records[role] = public_phase_timings(bundle["metadata"], "custom", directory)
    # Labels enter only after every supplied run, prediction, feature binding, event log and timer passes preflight.
    truth, _ = future_truth(data_dir, users, set(assets), reference["cutoff"], reference["end_exclusive"])
    truth = {uid: truth.get(uid, set()) for uid in users}
    rows, scores = [], {}
    computed = score_inspected_run(baseline_bundle, users, truth, scores)
    counts = baseline_bundle["counts"]
    for method in BASELINES:
        rows.append({"method": NAMES[method], "role": "baseline", "status": "measured", **computed[method],
                     **counts, "runtime": timing(baseline_metadata, method),
                     "phase_timings": phase_records[method]})
    paired_scores = {NAMES[method]: scores[method] for method in BASELINES}
    for name, role, directory in (("Deterministic control", "control", control_run), ("LLM", "llm", llm_run)):
        if directory is None:
            rows.append({"method": name, "role": role, "status": "not run"})
            continue
        user_scores = {}
        bundle = custom_bundles[role]
        results = score_inspected_run(bundle, users, truth, user_scores)
        events, metadata = bundle["counts"], bundle["metadata"]
        rows.append({"method": name, "role": role, "status": "measured", **results["custom"],
                     **events, "runtime": timing(metadata, "custom"),
                     "phase_timings": phase_records[role]})
        paired_scores[name] = user_scores["custom"]
    paired, private = paired_comparisons(users, truth, paired_scores)
    all_bundles = {"baseline": baseline_bundle, **custom_bundles}
    require(all(hashlib.sha256((bundle["directory"] / name).read_bytes()).hexdigest() == expected
                for bundle in all_bundles.values() for name, expected in bundle["artifact_sha256"].items()),
            "Run artifacts changed during evaluation")
    require(all(hashlib.sha256((data_dir / name).read_bytes()).hexdigest() == expected
                for name, expected in reference["source_sha256"].items()), "Source files changed during evaluation")
    if feature_manifest is not None:
        require(hashlib.sha256(Path(feature_manifest).read_bytes()).hexdigest() == feature_manifest_sha256,
                "Feature manifest changed during evaluation")
    if baseline_timing is not None:
        require(hashlib.sha256(Path(baseline_timing).read_bytes()).hexdigest() == baseline_timing_hash,
                "Baseline timing metadata changed during evaluation")
    require(all(public_phase_timings(baseline_metadata, method, baseline_run) == phase_records[method]
                for method in BASELINES), "Baseline timing evidence changed during evaluation")
    require(all(public_phase_timings(bundle["metadata"], "custom", bundle["directory"]) == phase_records[role]
                for role, bundle in custom_bundles.items()), "Timing evidence changed during evaluation")
    summary = {"evaluation_schema_version": 2, "protocol_hash": digest, "source_sha256": reference["source_sha256"],
               "feature_manifest_sha256": feature_manifest_sha256, "feature_content_digests": feature_content,
               "pythonhashseed": os.environ["PYTHONHASHSEED"],
               "validation": "passed: genuine byte hashes/protocols, ordered cohort/pools, unchanged supplied baselines, predictions, scores and explicit logs",
               "sealed_native_journal_validation": "not implemented without documented native schema",
               "llm_raw_stream_validation": "v2 event classifications checked for consistency; native raw streams are not replayed",
               "timing_evidence_validation": "hash and explicit numeric JSON-pointer value checked; measurement-window semantics remain source claims",
               "run_artifact_sha256": {role: bundle["artifact_sha256"] for role, bundle in all_bundles.items()},
               "rows": rows, "paired_comparisons": paired,
               "pairs_available": len(paired), "pairs_when_all_six_methods_present": 15,
               "not_run_methods": [row["method"] for row in rows if row["status"] == "not run"],
               "evaluation_elapsed_seconds": time.perf_counter() - before}
    return summary, private


def validate_private_output(destination):
    destination = Path(destination).resolve()
    require(not destination.exists(), "Evaluation output exists; do not overwrite previous results")
    if destination.is_relative_to(ROOT.resolve()):
        result = subprocess.run(["git", "-c", f"safe.directory={ROOT.as_posix()}", "check-ignore", "-q",
                                 str(destination / "privacy-check.txt")], cwd=ROOT, capture_output=True)
        require(result.returncode == 0, "Per-user output directory must be Git-ignored")
    return destination


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--baseline-run", type=Path, required=True)
    parser.add_argument("--control-run", type=Path)
    parser.add_argument("--llm-run", type=Path)
    parser.add_argument("--feature-manifest", type=Path)
    parser.add_argument("--feature-manifest-sha256")
    parser.add_argument("--baseline-timing", type=Path)
    parser.add_argument("--output-dir", type=Path, default=HERE / "local/evaluation-v2")
    args = parser.parse_args()
    destination = validate_private_output(args.output_dir)
    summary, private = evaluate_artifacts(args.data_dir, args.baseline_run, args.control_run, args.llm_run,
        args.baseline_timing, args.feature_manifest, args.feature_manifest_sha256)
    destination.mkdir(parents=True, exist_ok=False)
    (destination / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    report = markdown(summary)
    (destination / "SUMMARY.md").write_text(report, encoding="utf-8")
    (destination / "paired-per-user.jsonl").write_text("".join(json.dumps(row) + "\n" for row in private), encoding="utf-8")
    (destination / "execution-private.json").write_text(json.dumps({"command": [sys.executable, *sys.argv],
        "data_dir": str(args.data_dir.resolve()), "baseline_run": str(args.baseline_run.resolve())}, indent=2) + "\n", encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
