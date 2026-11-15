"""PROPOSED feature rules, pending team approval. No labels, rankings, or model calls."""
from __future__ import annotations

import csv
import hashlib
import json
import tempfile
import time
from collections import Counter
from fractions import Fraction
from pathlib import Path

from audit_coverage import HERE, ROOT, generate, historical_inputs, require, teacher
from feature_prompt import build_feature_prompt, validate_feature_rows

STATUS = "proposed_pending_team_agreement"
DECIMAL_PLACES = 6  # Proposed precision, pending Chen Fengru/team review.
RULES = {
    "status": STATUS,
    "category_snapshot": "latest strictly pre-cutoff snapshot; strip/casefold categories; conflicting latest categories are unknown",
    "unknown_category": "blank/not_available/nan/null/none/n/a or absent snapshot; no future backfill; affinity zero for unknown candidate",
    "affinity_denominator": "all retained eligible historical Buy rows for user, including unknown categories and repeated buys",
    "popularity": "distinct buying customers across all retained historical users, not just selected 100; divide by max within this user's fixed 50",
    "zero_denominators": "zero affinity or popularity if corresponding denominator is zero",
    "precision": "prior count exact integer; rational affinity/popularity rounded once to six decimal places, round half even; JSON numbers",
}
LOCAL = HERE / "local"
BASELINE = LOCAL / "baseline"
DESTINATION = LOCAL / "proposed-feature-manifest" / "manifest.json"


def canonical_bytes(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
                       separators=(",", ":")) + "\n").encode("utf-8")


def normalize_category(value):
    normalized = value.strip().casefold() if value is not None else ""
    return None if normalized in ("", "not_available", "nan", "null", "none", "n/a") else normalized


def category_lookup(path, cutoff):
    """No older/future backfill when the latest category is missing or ambiguous."""
    latest = {}
    for row in teacher.rows(path):
        if row["timestamp"][:10] >= cutoff:
            continue
        isin, timestamp = row["ISIN"], row["timestamp"]
        category = normalize_category(row.get("assetCategory"))
        if isin not in latest or timestamp > latest[isin][0]:
            latest[isin] = (timestamp, {category})
        elif timestamp == latest[isin][0]:
            latest[isin][1].add(category)
    categories, states = {}, {}
    for isin, (_, values) in latest.items():
        if len(values) != 1:
            categories[isin], states[isin] = None, "ambiguous"
        else:
            categories[isin] = next(iter(values))
            states[isin] = "known" if categories[isin] is not None else "missing"
    return categories, states


def quantize_ratio(numerator, denominator):
    """Exact rational half-even quantization; no binary-float rounding decisions."""
    if type(numerator) is not int or type(denominator) is not int or not 0 <= numerator <= denominator:
        raise ValueError("Require integer ratio with 0 <= numerator <= denominator")
    if denominator == 0:
        return 0.0, False
    scale = 10 ** DECIMAL_PLACES
    quotient, remainder = divmod(numerator * scale, denominator)
    if 2 * remainder > denominator or (2 * remainder == denominator and quotient % 2):
        quotient += 1
    exact_rounded = Fraction(quotient, scale)
    return float(exact_rounded), exact_rounded != Fraction(numerator, denominator)


def construct_document(protocol, pools, eligible, history, categories, category_states):
    """Feature mathematics only, with no truth argument or future-data access."""
    users = protocol["users"]
    require(list(pools) == users, "Pool user order differs from frozen protocol")
    require(sorted(eligible) == protocol["eligible_assets"], "Historical eligibility differs")
    buyers = Counter(isin for counts in history.values() for isin in counts)
    global_max = max((buyers[isin] for isin in eligible), default=0)
    diagnostics = Counter()
    per_user = []
    entries = []
    for uid in users:
        ids = pools[uid]
        counts = history.get(uid, Counter())
        require(set(counts) <= set(eligible), "History includes ineligible assets")
        total = sum(counts.values())
        categorized = Counter()
        for isin, count in counts.items():
            category = categories.get(isin)
            if category is not None:
                categorized[category] += count
        known_total = sum(categorized.values())
        unknown_buys = total - known_total
        pool_max = max((buyers[isin] for isin in ids), default=0)
        counters = Counter()
        rows = []
        for isin in ids:
            require(isin in eligible, "Candidate outside frozen eligible universe")
            category = categories.get(isin)
            numerator = categorized.get(category, 0) if category is not None else 0
            affinity, affinity_rounded = quantize_ratio(numerator, total)
            popularity, popularity_rounded = quantize_ratio(buyers[isin], pool_max)
            rows.append({"candidate_id": isin, "prior_asset_buys": counts.get(isin, 0),
                         "category_affinity": affinity, "normalized_popularity": popularity})
            counters["candidate_rows"] += 1
            counters["candidate_rows_missing_category"] += category is None
            counters["candidate_rows_ambiguous_category"] += category_states.get(isin) == "ambiguous"
            counters["candidate_rows_prior_buys_nonzero"] += counts.get(isin, 0) > 0
            counters["candidate_rows_prior_buys_above_three"] += counts.get(isin, 0) > 3
            counters["candidate_rows_positive_affinity"] += numerator > 0
            counters["candidate_rows_zero_affinity_no_history"] += total == 0
            # Historical diagnostic only: difference from excluding unknown buys.
            counters["candidate_rows_affinity_differs_known_only_denominator"] += (
                numerator > 0 and known_total != total)
            counters["candidate_rows_popularity_zero_pool_max"] += pool_max == 0
            counters["candidate_rows_popularity_differs_global_max"] += (
                buyers[isin] > 0 and pool_max != global_max)
            counters["candidate_rows_popularity_differs_global_max_after_rounding"] += (
                popularity != quantize_ratio(buyers[isin], global_max)[0])
            counters["candidate_rows_affinity_quantized"] += affinity_rounded
            counters["candidate_rows_popularity_quantized"] += popularity_rounded
            counters["candidate_rows_any_quantized"] += affinity_rounded or popularity_rounded
        validate_feature_rows(ids, rows)
        diagnostics.update(counters)
        diagnostics["users"] += 1
        diagnostics["retained_selected_user_buy_rows"] += total
        diagnostics["selected_user_unknown_category_buy_rows"] += unknown_buys
        diagnostics["users_with_unknown_category_history"] += unknown_buys > 0
        diagnostics["users_with_no_categorized_history"] += known_total == 0
        diagnostics["users_with_no_retained_buys"] += total == 0
        diagnostics["users_with_repeated_buys"] += total > len(counts)
        diagnostics["users_with_history_buys_outside_pool"] += any(isin not in ids for isin in counts)
        diagnostics["users_pool_max_differs_global_max"] += pool_max != global_max
        for row_key, user_key in (
                ("candidate_rows_missing_category", "users_with_missing_candidate_category"),
                ("candidate_rows_affinity_differs_known_only_denominator", "users_affinity_denominator_changes_value"),
                ("candidate_rows_popularity_zero_pool_max", "users_zero_pool_popularity_max"),
                ("candidate_rows_popularity_differs_global_max", "users_popularity_differs_global_max"),
                ("candidate_rows_popularity_differs_global_max_after_rounding", "users_popularity_differs_global_max_after_rounding"),
                ("candidate_rows_affinity_quantized", "users_affinity_quantized"),
                ("candidate_rows_popularity_quantized", "users_popularity_quantized"),
                ("candidate_rows_any_quantized", "users_any_quantized")):
            diagnostics[user_key] += counters[row_key] > 0
        entries.append({"user_id": uid, "candidate_ids": list(ids), "feature_rows": rows})
        per_user.append({"user_id": uid, "all_buy_denominator": total,
                         "known_category_buy_rows": known_total, "unknown_category_buy_rows": unknown_buys,
                         "pool_max_distinct_buyers": pool_max, **dict(counters)})
    diagnostics["eligible_assets_missing_or_ambiguous_category"] = sum(
        categories.get(isin) is None for isin in eligible)
    diagnostics["global_max_distinct_buyers"] = global_max
    diagnostics["historical_buying_customers_for_popularity"] = len(history)
    return ({"schema_version": 1, "status": STATUS, "protocol_hash": protocol["protocol_hash"],
             "cutoff_exclusive": protocol["cutoff"], "rules": RULES, "users": entries},
            dict(diagnostics), per_user)


def build_document(data_dir, protocol, pools):
    # This function deliberately does not use Starter.load_data(), which also creates truth.
    assets, _, history = historical_inputs(data_dir, protocol["cutoff"])
    categories, states = category_lookup(data_dir / "asset_information.csv", protocol["cutoff"])
    return construct_document(protocol, pools, assets, history, categories, states)


def read_shared_manifest(path, expected_hash, protocol, pools):
    """Both future consumers must load this one file and require its recorded hash."""
    content = path.read_bytes()
    require(hashlib.sha256(content).hexdigest() == expected_hash, "Manifest hash mismatch")
    document = json.loads(content)
    require(canonical_bytes(document) == content, "Manifest is not canonical JSON")
    require(document["status"] == STATUS and document["rules"] == RULES, "Unexpected proposal rules")
    require(document["protocol_hash"] == protocol["protocol_hash"]
            and document["cutoff_exclusive"] == protocol["cutoff"], "Manifest protocol differs")
    require([entry["user_id"] for entry in document["users"]] == protocol["users"],
            "Manifest user order differs")
    for entry in document["users"]:
        require(entry["candidate_ids"] == pools[entry["user_id"]], "Manifest pool/order differs")
        validate_feature_rows(entry["candidate_ids"], entry["feature_rows"])
    return document


def shared_rows(document, user_id):
    """Common access for a future control; no dataset, category or popularity recomputation."""
    entry = next((entry for entry in document["users"] if entry["user_id"] == user_id), None)
    require(entry is not None, "User absent from shared manifest")
    return validate_feature_rows(entry["candidate_ids"], entry["feature_rows"])


def prompt_from_manifest(document, user_id):
    rows = shared_rows(document, user_id)
    return build_feature_prompt([row["candidate_id"] for row in rows], rows)


def verify_future_removal(data_dir, protocol, pools, expected):
    with tempfile.TemporaryDirectory(prefix="feature-history-only-", dir=LOCAL) as name:
        historical = Path(name)
        for filename in ("transactions.csv", "asset_information.csv", "customer_information.csv", "close_prices.csv"):
            with (data_dir / filename).open(encoding="utf-8-sig", newline="") as source:
                reader = csv.DictReader(source)
                with (historical / filename).open("w", encoding="utf-8", newline="") as target:
                    writer = csv.DictWriter(target, fieldnames=reader.fieldnames)
                    writer.writeheader()
                    writer.writerows(row for row in reader if row["timestamp"][:10] < protocol["cutoff"])
        actual, _, _ = build_document(historical, protocol, pools)
        require(canonical_bytes(actual) == expected, "Features change with future rows physically absent")
        users, contexts, _, assets, _ = generate(historical, protocol["cutoff"])
        require(users == protocol["users"] and sorted(assets) == protocol["eligible_assets"],
                "Historical-only cohort/eligibility changes after future-row removal")
        require({uid: [a["id"] for a in contexts[uid]["candidate_assets"]] for uid in users} == pools,
                "Pools change with future rows physically absent")


def main():
    started = time.perf_counter()
    protected = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in
                 [BASELINE / name for name in ("protocol.json", "contexts.jsonl", "predictions.csv", "per_user.csv", "metrics.json")]}
    protocol = json.loads((BASELINE / "protocol.json").read_text(encoding="utf-8"))
    payload = {k: v for k, v in protocol.items() if k != "protocol_hash"}
    require(hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest() == protocol["protocol_hash"],
            "Frozen protocol hash mismatch")
    require(protocol["cutoff"] == "2021-06-01" and len(protocol["users"]) == 100
            and protocol["candidate_count"] == 50 and not protocol["exclude_seen"],
            "Require frozen 100-user teaching settings")
    data_dir = ROOT / "data"
    # Full source hashes are provenance only. No future labels are constructed/read from outputs.
    for name, expected in protocol["source_sha256"].items():
        require(hashlib.sha256((data_dir / name).read_bytes()).hexdigest() == expected, "Source CSV differs")
    saved = [json.loads(line) for line in (BASELINE / "contexts.jsonl").read_text(encoding="utf-8").splitlines()]
    require([row["user_id"] for row in saved] == protocol["users"], "Saved user order differs")
    pools = {row["user_id"]: [a["id"] for a in row["candidate_assets"]] for row in saved}
    users, contexts, _, _, _ = generate(data_dir, protocol["cutoff"])
    require(users == protocol["users"] and list(contexts.values()) == saved, "Historical CBF contexts differ")
    document, counts, per_user = build_document(data_dir, protocol, pools)
    content = canonical_bytes(document)
    repeated, repeated_counts, _ = build_document(data_dir, protocol, pools)
    require(content == canonical_bytes(repeated) and counts == repeated_counts, "Repeated build differs")
    verify_future_removal(data_dir, protocol, pools, content)
    manifest_hash = hashlib.sha256(content).hexdigest()
    DESTINATION.parent.mkdir(parents=True, exist_ok=True)
    if DESTINATION.exists():
        require(DESTINATION.read_bytes() == content, "Existing proposal manifest differs; preserve it before changing rules")
    else:
        with DESTINATION.open("xb") as stream:
            stream.write(content)
    # Two independent consumers read the identical serialized file/hash. Neither has raw-data inputs.
    control_view = read_shared_manifest(DESTINATION, manifest_hash, protocol, pools)
    llm_view = read_shared_manifest(DESTINATION, manifest_hash, protocol, pools)
    for uid in users:
        rows = shared_rows(control_view, uid)
        prompt = prompt_from_manifest(llm_view, uid)
        transmitted = json.loads(prompt.split("Rows:\n", 1)[1])
        require(transmitted == [[row[key] for key in ("candidate_id", "prior_asset_buys", "category_affinity", "normalized_popularity")]
                                for row in rows], "Future consumers see different numerical values")
    (DESTINATION.parent / "per-user-audit.json").write_text(json.dumps(per_user, indent=2) + "\n", encoding="utf-8")
    require(all(hashlib.sha256(p.read_bytes()).hexdigest() == value for p, value in protected.items()),
            "Existing baseline artifacts changed")
    summary = {"status": STATUS, "protocol_hash": protocol["protocol_hash"], "manifest_sha256": manifest_hash,
               "manifest_path": DESTINATION.relative_to(ROOT).as_posix(), "rules": RULES,
               "counts": counts, "verification": {"all_100_ordered_pools_match": True,
                   "repeat_build_identical": True, "future_rows_physically_absent_identical": True,
                   "all_rows_feature_prompt_compatible": True, "two_serialized_consumers_identical": True,
                   "baseline_artifacts_unchanged": True, "future_labels_constructed_or_used": False},
               "elapsed_seconds": time.perf_counter() - started, "model_calls": 0,
               "verification_attribution": "AI-executed; not personal verification or team approval"}
    (HERE / "feature-manifest-summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
