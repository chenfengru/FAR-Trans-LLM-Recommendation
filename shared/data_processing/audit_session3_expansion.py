"""Pre-outcome feasibility audit; no labels, inference, or recommendation metrics.

Run with PYTHONHASHSEED=0. stdout is aggregate-only. Private selections/pools
are written exclusively to an untracked, Git-ignored output directory.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import statistics
import subprocess

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("expansion_starter", ROOT / "third_party/teacher_far_trans/starter.py")
starter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(starter)
SOURCES = ("transactions.csv", "asset_information.csv", "customer_information.csv", "close_prices.csv")
MISSING = {"", "not_available", "nan", "null", "none", "n/a", "nat"}


def select(eligible, size, seed=42, excluded=()):
    users = sorted(set(eligible) - set(excluded), key=lambda u: (hashlib.sha256(f"{seed}:{u}".encode()).hexdigest(), u))
    if len(users) < size:
        raise ValueError("Insufficient eligible users; do not silently shrink sample")
    return users[:size]


def historical(data, cutoff):
    assets = starter.latest_before(data / "asset_information.csv", "ISIN", cutoff)
    profiles = starter.latest_before(data / "customer_information.csv", "customerID", cutoff)
    priced = set()
    price_dates = []
    for row in starter.rows(data / "close_prices.csv"):
        if row["timestamp"][:10] < cutoff and float(row["closePrice"]) > 0:
            priced.add(row["ISIN"])
            price_dates.append(row["timestamp"][:10])
    assets = {i: r for i, r in assets.items() if i in priced}
    categories = defaultdict(set)
    for row in starter.rows(data / "asset_information.csv"):
        i = row["ISIN"]
        if i in assets and row["timestamp"] == assets[i]["timestamp"]:
            value = row["assetCategory"].strip().casefold()
            categories[i].add(None if value in MISSING else value)
    category = {i: next(iter(v)) if len(v) == 1 else None for i, v in categories.items()}
    history, events, seen = defaultdict(Counter), Counter(), set()
    exclusions = Counter()
    dates = []
    for row in starter.rows(data / "transactions.csv"):
        # Reject future rows before deduplication, eligibility, or activity logic.
        if row["timestamp"][:10] >= cutoff:
            continue
        key = tuple(sorted(row.items()))
        if key in seen:
            exclusions["exact_duplicate_rows"] += 1
            continue
        seen.add(key)
        if int(row["transactionID"]) < 0:
            exclusions["initial_position_rows"] += 1
            continue
        if row["ISIN"] not in assets:
            continue
        dates.append(row["timestamp"][:10])
        events[row["customerID"]] += 1
        if row["transactionType"] == "Buy":
            history[row["customerID"]][row["ISIN"]] += 1
    eligible = set(profiles) & set(history)
    return dict(assets=assets, profiles=profiles, history=history, events=events,
                category=category, eligible=eligible, exclusions=dict(exclusions),
                transaction_dates=[min(dates), max(dates)] if dates else [],
                price_dates=[min(price_dates), max(price_dates)] if price_dates else [])


def distribution(values):
    values = sorted(values)
    return {"min": min(values), "median": statistics.median(values), "max": max(values),
            "total": sum(values), "users_1_to_3": sum(1 <= v <= 3 for v in values)}


def describe(state, users):
    assets, history = state["assets"], state["history"]
    features = {i: starter.tokens(r) for i, r in assets.items()}
    pop = starter.popularity_scores(history, assets)
    pools = {}
    counts = Counter(candidate_rows=0, missing_category_rows=0, unknown_history_buy_rows=0,
                     users_unknown_history_category=0, zero_pool_popularity_users=0,
                     cbf_cold_users=0)
    for u in users:
        similarities = starter.content_scores(history[u], features)
        cold = not any(similarities.values())
        pool = starter.order(pop if cold else similarities)[:50]
        if len(pool) != len(set(pool)) or len(pool) != 50:
            raise ValueError("Require exactly 50 distinct candidates")
        pools[u] = pool
        counts["candidate_rows"] += len(pool)
        counts["missing_category_rows"] += sum(state["category"].get(i) is None for i in pool)
        unknown = sum(n for i, n in history[u].items() if state["category"].get(i) is None)
        counts["unknown_history_buy_rows"] += unknown
        counts["users_unknown_history_category"] += bool(unknown)
        counts["zero_pool_popularity_users"] += not any(pop[i] for i in pool)
        counts["cbf_cold_users"] += cold
    missing_fields = {f: sum(r.get(f, "").strip().casefold() in MISSING for r in assets.values())
                      for f in ("assetCategory", "assetSubCategory", "sector", "industry", "marketID")}
    return {"users": len(users), "eligible_users": len(state["eligible"]),
            "asof_profiles": len(state["profiles"]), "eligible_assets": len(assets),
            "top50_available_for_all_eligible": len(assets) >= 50,
            "eligible_missing_or_ambiguous_category": sum(state["category"].get(i) is None for i in assets),
            "asset_missing_fields": missing_fields,
            "eligible_buy_activity": distribution(sum(history[u].values()) for u in state["eligible"]),
            "sample_buy_activity": distribution(sum(history[u].values()) for u in users),
            "sample_buy_sell_activity": distribution(state["events"][u] for u in users),
            "historical_transaction_date_range": state["transaction_dates"],
            "historical_positive_price_date_range": state["price_dates"],
            "historical_exclusions": state["exclusions"], **counts}, pools


def audit(data):
    states = {t: historical(data, t) for t in ("2021-03-01", "2021-04-01", "2021-06-01")}
    march, april, june = (states[t] for t in states)
    old = select(june["eligible"], 100)
    dev = select(march["eligible"], 100)
    hold = select(april["eligible"], 300, excluded=dev)
    selections = {"march_dev100": (march, dev), "april_holdout300": (april, hold)}
    for size in (300, 500):
        selections[f"june{size}"] = (june, select(june["eligible"], size))
    public, private = {}, {}
    for name, (state, users) in selections.items():
        summary, pools = describe(state, users)
        summary["overlap_hw2_reconstructed100"] = len(set(users) & set(old))
        public[name] = summary
        private[name] = {"users": users, "ordered_pools": pools}
    public["overlap"] = {
        "march_april_eligible_users": len(march["eligible"] & april["eligible"]),
        "march_april_eligible_assets": len(set(march["assets"]) & set(april["assets"])),
        "march_april_selected_users": len(set(dev) & set(hold)),
        "april_holdout_users_eligible_in_march": len(set(hold) & march["eligible"]),
        "march_dev_users_eligible_in_june": len(set(dev) & june["eligible"]),
        "april_holdout_users_eligible_in_june": len(set(hold) & june["eligible"]),
        "march_april_selected_pool_asset_union_intersection": len(
            {i for p in private["march_dev100"]["ordered_pools"].values() for i in p} &
            {i for p in private["april_holdout300"]["ordered_pools"].values() for i in p}),
    }
    public["provenance"] = {"python": platform.python_version(), "pythonhashseed": os.environ.get("PYTHONHASHSEED"),
                            "selection_seed": 42, "source_sha256": {
                                n: hashlib.sha256((data / n).read_bytes()).hexdigest() for n in SOURCES},
                            "starter_sha256": hashlib.sha256(Path(starter.__file__).read_bytes()).hexdigest(),
                            "label_access": False, "candidate_count": 50}
    return public, private


def private_target(directory):
    target = directory.resolve() / "selections.json"
    if not target.is_relative_to(ROOT):
        raise ValueError("Use a Git-ignored directory inside this worktree")
    relative = target.relative_to(ROOT).as_posix()
    git = ["git", "-c", f"safe.directory={ROOT.as_posix()}", "-C", str(ROOT)]
    tracked = subprocess.check_output(git + ["ls-files", "--", relative])
    if tracked or subprocess.run(git + ["check-ignore", "--no-index", "-q", "--", relative]).returncode:
        raise ValueError("Private target must be untracked and Git-ignored")
    if target.exists():
        raise ValueError("Refusing to overwrite existing selection")
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--private-dir", type=Path, required=True)
    parser.add_argument("--aggregate-json", type=Path, help="Optional sanitized aggregate output; must not exist")
    args = parser.parse_args()
    if os.environ.get("PYTHONHASHSEED") != "0":
        parser.error("Launch with PYTHONHASHSEED=0 to stabilize instructor CBF accumulation")
    target = private_target(args.private_dir)
    if args.aggregate_json:
        aggregate = args.aggregate_json.resolve()
        if aggregate == target or aggregate.exists() or not aggregate.parent.is_dir():
            parser.error("Aggregate target must be new, have an existing parent, and differ from private target")
    public, private = audit(args.data_dir)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("x", encoding="utf-8") as out:
        json.dump(private, out, sort_keys=True)
    if args.aggregate_json:
        with args.aggregate_json.open("x", encoding="utf-8") as out:
            json.dump(public, out, indent=2, sort_keys=True)
            out.write("\n")
    print(json.dumps(public, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
