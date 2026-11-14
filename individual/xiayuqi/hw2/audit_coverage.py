"""Audit frozen CBF candidates; labels enter diagnostics only, after generation."""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import math
import sys
import tempfile
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LOCAL = HERE / "local"
BASELINE = LOCAL / "baseline"
SPEC = importlib.util.spec_from_file_location(
    "teacher_coverage_starter", ROOT / "third_party/teacher_far_trans/starter.py")
teacher = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(teacher)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def historical_inputs(data_dir, cutoff):
    """No truth argument/return: only strict pre-cutoff records affect these inputs."""
    assets = teacher.latest_before(data_dir / "asset_information.csv", "ISIN", cutoff)
    profiles = teacher.latest_before(data_dir / "customer_information.csv", "customerID", cutoff)
    priced = {row["ISIN"] for row in teacher.rows(data_dir / "close_prices.csv")
              if row["timestamp"][:10] < cutoff and float(row["closePrice"]) > 0}
    assets = {isin: row for isin, row in assets.items() if isin in priced}
    history, seen = defaultdict(Counter), set()
    for row in teacher.rows(data_dir / "transactions.csv"):
        if row["timestamp"][:10] >= cutoff:
            continue
        key = tuple(sorted(row.items()))
        if key in seen:
            continue
        seen.add(key)
        if (int(row["transactionID"]) >= 0 and row["transactionType"] == "Buy"
                and row["ISIN"] in assets):
            history[row["customerID"]][row["ISIN"]] += 1
    return assets, profiles, history


def generate(data_dir, cutoff, users=None, candidate_count=50):
    """Uses unchanged instructor scoring/order; future labels are never supplied."""
    assets, profiles, history = historical_inputs(data_dir, cutoff)
    if users is None:
        users = teacher.select_users(profiles, history, "warm", 100, None)
    features = {isin: teacher.tokens(row) for isin, row in assets.items()}
    popularity = teacher.popularity_scores(history, assets)
    contexts, rankings = teacher.contexts_for(
        users, assets, profiles, history, features, popularity, cutoff, candidate_count, False)
    return users, contexts, rankings, assets, profiles


def verify_with_future_physically_absent(data_dir, cutoff, expected):
    """A real-data invariance check; temporary raw CSVs stay beneath ignored local/."""
    with tempfile.TemporaryDirectory(prefix="history-only-", dir=LOCAL) as directory:
        historical_dir = Path(directory)
        for name in ("transactions.csv", "asset_information.csv",
                     "customer_information.csv", "close_prices.csv"):
            with (data_dir / name).open(encoding="utf-8-sig", newline="") as source:
                reader = csv.DictReader(source)
                with (historical_dir / name).open("w", encoding="utf-8", newline="") as target:
                    writer = csv.DictWriter(target, fieldnames=reader.fieldnames)
                    writer.writeheader()
                    writer.writerows(row for row in reader if row["timestamp"][:10] < cutoff)
        require(generate(historical_dir, cutoff) == expected,
                "Candidate/cohort/metadata behavior changes with future rows absent")


def future_truth(data_dir, users, eligible, cutoff, end):
    """Evaluation-only scan, matching Starter full-row dedup and negative-ID rules."""
    truth, evidence, seen = defaultdict(set), defaultdict(list), set()
    users = set(users)
    for line, row in enumerate(teacher.rows(data_dir / "transactions.csv"), start=2):
        key = tuple(sorted(row.items()))
        if key in seen:
            continue
        seen.add(key)
        if (row["customerID"] in users and int(row["transactionID"]) >= 0
                and row["transactionType"] == "Buy" and row["ISIN"] in eligible
                and cutoff <= row["timestamp"][:10] < end):
            truth[row["customerID"]].add(row["ISIN"])
            evidence[row["customerID"]].append({
                "source": "data/transactions.csv", "csv_record_number_including_header": line,
                "transactionID": row["transactionID"], "ISIN": row["ISIN"],
                "timestamp": row["timestamp"], "transactionType": row["transactionType"],
            })
    return truth, evidence


def dcg_hits(count):
    return sum(1 / math.log2(rank + 1) for rank in range(1, min(10, count) + 1))


def coverage_record(candidates, truth):
    require(len(candidates) == len(set(candidates)), "Duplicate candidates")
    covered = set(candidates) & truth
    ideal = dcg_hits(len(truth))
    return {
        "truth_count": len(truth), "covered_count": len(covered),
        "candidate_recall": len(covered) / len(truth) if truth else None,
        "oracle_hits_at_10": min(10, len(covered)),
        "oracle_recall_at_10": min(10, len(covered)) / len(truth) if truth else None,
        "oracle_ndcg_at_10": dcg_hits(len(covered)) / ideal if ideal else 0.0,
    }


def calculate_ndcg(ranking, truth):
    terms = [{"rank": rank, "ISIN": isin, "relevant": isin in truth,
              "gain": 1 / math.log2(rank + 1) if isin in truth else 0.0}
             for rank, isin in enumerate(ranking[:10], start=1)]
    dcg = sum(term["gain"] for term in terms)
    ideal = dcg_hits(len(truth))
    return {"terms": terms, "dcg": dcg, "idcg": ideal,
            "ndcg": dcg / ideal if ideal else 0.0}


def main():
    before = time.perf_counter()
    started = datetime.now(timezone.utc).isoformat()
    protocol = json.loads((BASELINE / "protocol.json").read_text(encoding="utf-8"))
    digest_payload = {key: value for key, value in protocol.items() if key != "protocol_hash"}
    digest = hashlib.sha256(json.dumps(digest_payload, sort_keys=True).encode()).hexdigest()
    require(digest == protocol["protocol_hash"], "Saved protocol hash mismatch")
    require(protocol["cutoff"] == "2021-06-01" and protocol["end_exclusive"] == "2021-07-01"
            and protocol["candidate_count"] == 50 and not protocol["exclude_seen"]
            and protocol["cohort_selection"] == "warm" and len(protocol["users"]) == 100,
            "Expected unchanged 100-user teaching defaults")
    data = ROOT / "data"
    for name, expected in protocol["source_sha256"].items():
        require(hashlib.sha256((data / name).read_bytes()).hexdigest() == expected,
                f"Source file hash mismatch: {name}")
    # Generate candidates BEFORE loading any evaluation labels or label artifacts.
    users, contexts, rankings, assets, profiles = generate(data, protocol["cutoff"])
    verify_with_future_physically_absent(data, protocol["cutoff"],
                                        (users, contexts, rankings, assets, profiles))
    require(users == protocol["users"], "Regenerated deterministic cohort differs")
    require(sorted(assets) == protocol["eligible_assets"], "Eligible universe differs")
    saved_context_rows = [json.loads(line) for line in
                          (BASELINE / "contexts.jsonl").read_text(encoding="utf-8").splitlines()]
    require(len(saved_context_rows) == len(users), "Saved context row count differs")
    saved_contexts = {row["user_id"]: row for row in saved_context_rows}
    require(contexts == saved_contexts, "History-only contexts differ from saved baseline")
    for context in contexts.values():
        require(context["profile"]["timestamp"][:10] < protocol["cutoff"], "Future profile")
        require(len(context["candidate_assets"]) == 50, "Expected 50 candidates")
        for item in context["candidate_assets"] + context["history"]:
            require(item["metadata_timestamp"][:10] < protocol["cutoff"], "Future metadata")
    # Labels are introduced only here, for coverage, ceilings, and scorer checks.
    truth, evidence = future_truth(data, users, set(assets), protocol["cutoff"],
                                   protocol["end_exclusive"])
    with (BASELINE / "per_user.csv").open(encoding="utf-8", newline="") as stream:
        saved_scores = {row["user_id"]: row for row in csv.DictReader(stream)
                        if row["method"] == "cbf"}
    with (BASELINE / "predictions.csv").open(encoding="utf-8", newline="") as stream:
        saved_predictions = defaultdict(list)
        for row in csv.DictReader(stream):
            if row["method"] == "cbf":
                saved_predictions[row["user_id"]].append((int(row["rank"]), row["ISIN"]))
    records = []
    for uid in users:
        candidates = [item["id"] for item in contexts[uid]["candidate_assets"]]
        labels = truth[uid]
        coverage = coverage_record(candidates, labels)
        cbf = rankings[uid]["cbf"]
        calculation = calculate_ndcg(cbf, labels)
        require(cbf == [isin for _, isin in sorted(saved_predictions[uid])],
                "CBF predictions differ")
        require(int(saved_scores[uid]["relevant_count"]) == len(labels), "Truth count differs")
        require(math.isclose(calculation["ndcg"], float(saved_scores[uid]["ndcg_at_10"]),
                             rel_tol=0, abs_tol=1e-14), "Independent nDCG differs")
        oracle = sorted(labels & set(candidates))[:10]
        oracle += [isin for isin in candidates if isin not in oracle][:10 - len(oracle)]
        require(math.isclose(teacher.ndcg10(oracle, labels), coverage["oracle_ndcg_at_10"],
                             rel_tol=0, abs_tol=1e-14), "Constructed oracle misses ceiling")
        require(calculation["ndcg"] <= coverage["oracle_ndcg_at_10"] + 1e-14,
                "CBF exceeds candidate ceiling")
        records.append({"user_id": uid, "candidate_ids_in_order": candidates,
                        "eligible_future_purchases": sorted(labels),
                        "covered_future_purchases": sorted(labels & set(candidates)),
                        "cbf_top10": cbf, "cbf_calculation": calculation,
                        "oracle_top10_evaluation_only": oracle, **coverage})
    nonempty = [row for row in records if row["truth_count"]]
    positives = sum(row["truth_count"] for row in records)
    covered = sum(row["covered_count"] for row in records)
    summary = {
        "protocol_hash": digest, "started_utc": started, "python_version": sys.version,
        "command": [sys.executable, "individual/xiayuqi/hw2/audit_coverage.py"],
        "users": len(users), "nonempty_truth_users": len(nonempty),
        "empty_truth_users": len(users) - len(nonempty), "eligible_assets": len(assets),
        "candidate_count_per_user": 50,
        "eligible_user_asset_positive_pairs": positives, "covered_positive_pairs": covered,
        "micro_candidate_recall": covered / positives if positives else None,
        "macro_candidate_recall_nonempty": sum(r["candidate_recall"] for r in nonempty) / len(nonempty),
        "nonempty_users_with_any_covered_positive": sum(r["covered_count"] > 0 for r in nonempty),
        "nonempty_users_with_all_positives_covered": sum(r["covered_count"] == r["truth_count"] for r in nonempty),
        "oracle_ndcg_at_10_all": sum(r["oracle_ndcg_at_10"] for r in records) / len(records),
        "oracle_ndcg_at_10_nonempty": sum(r["oracle_ndcg_at_10"] for r in nonempty) / len(nonempty),
        "macro_oracle_recall_at_10_nonempty": sum(r["oracle_recall_at_10"] for r in nonempty) / len(nonempty),
        "oracle_total_hits_at_10": sum(r["oracle_hits_at_10"] for r in records),
        "cbf_ndcg_at_10_all_recomputed": sum(r["cbf_calculation"]["ndcg"] for r in records) / len(records),
        "cbf_ndcg_at_10_nonempty_recomputed": sum(r["cbf_calculation"]["ndcg"] for r in nonempty) / len(nonempty),
        "verification": {
            "source_hashes_match": True, "protocol_hash_matches": True,
            "history_only_cohort_and_contexts_match_saved": True,
            "real_data_future_rows_physically_absent_gives_identical_inputs_and_candidates": True,
            "all_candidate_and_history_metadata_strictly_before_cutoff": True,
            "all_100_cbf_predictions_truth_counts_and_ndcg_match_saved": True,
            "constructed_oracle_attains_formula_for_all_users": True,
            "latest_eligible_asset_snapshot": max(row["timestamp"] for row in assets.values()),
            "latest_selected_user_snapshot": max(profiles[uid]["timestamp"] for uid in users),
            "eligible_assets_without_category_token": sum(
                not any(token.startswith("assetCategory=") for token in teacher.tokens(row))
                for row in assets.values()),
        },
        "definitions": {
            "truth": "Distinct eligible Buy assets in [2021-06-01, 2021-07-01), after exact-row dedup and initial-position exclusion",
            "micro_recall": "sum_u |C_u intersect T_u| / sum_u |T_u|; user-asset pairs, not globally distinct assets",
            "macro_recall": "Mean |C_u intersect T_u| / |T_u| over the 11 nonempty-truth users only",
            "oracle_ndcg": "D(min(10, |C_u intersect T_u|)) / D(min(10, |T_u|)); D(m)=sum_{r=1}^m 1/log2(r+1); empty truth=0",
            "oracle": "Evaluation-only attainable upper bound for ten unique candidates; no missed positive is inserted into C_u",
        },
    }
    (LOCAL / "coverage-per-user.jsonl").write_text(
        "".join(json.dumps(row) + "\n" for row in records), encoding="utf-8")
    # Prefer an informative real case with both retrieved and missed positives.
    example = max(nonempty, key=lambda row: (
        0 < row["covered_count"] < row["truth_count"],
        0 < row["cbf_calculation"]["ndcg"] < 1,
        row["truth_count"], row["covered_count"], row["user_id"]))
    example = {"protocol_hash": digest, **example,
               "future_purchase_source_records": evidence[example["user_id"]],
               "oracle_calculation": calculate_ndcg(example["oracle_top10_evaluation_only"],
                                                     set(example["eligible_future_purchases"]))}
    (LOCAL / "verification-example.json").write_text(json.dumps(example, indent=2) + "\n", encoding="utf-8")
    summary["elapsed_seconds"] = time.perf_counter() - before
    (HERE / "coverage-summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print("User-level records: individual/xiayuqi/hw2/local/coverage-per-user.jsonl")
    print("Personal verification: individual/xiayuqi/hw2/local/verification-example.json")


if __name__ == "__main__":
    main()
