"""Independent historical HW3 inputs and strict ordered-payload comparison.

No labels, metrics, Control ranking, or inference. Teacher CBF retrieval is reused
unchanged; eligibility, selection, categories and Decimal features are independent.
All real artifacts/fingerprints/first differences must stay Git-ignored.
"""
from __future__ import annotations

import csv
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal, ROUND_HALF_EVEN, localcontext
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[3]
SOURCES = ("transactions.csv", "asset_information.csv", "customer_information.csv", "close_prices.csv")
UNKNOWN = {"", "not_available", "nan", "null", "none", "n/a"}


def canonical(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
                       separators=(",", ":")) + "\n").encode("utf-8")


def sha(content):
    return hashlib.sha256(content).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def records(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        yield from csv.DictReader(stream)


def iso(value):
    require(type(value) is str and str(date.fromisoformat(value)) == value, "Require exact ISO date")
    return value


def latest(path, key, cutoff):
    result = {}
    for row in records(path):
        if row["timestamp"][:10] >= cutoff:
            continue
        require(bool(row[key]), "Empty historical identifier")
        if row[key] not in result or row["timestamp"] > result[row[key]]["timestamp"]:
            result[row[key]] = row
    return result


def select(eligible, size, excluded=(), seed=42):
    require(type(size) is int and size > 0 and type(seed) is int and seed >= 0, "Invalid selection")
    users = sorted(set(eligible) - set(excluded),
                   key=lambda u: (sha(f"{seed}:{u}".encode("utf-8")), u))
    require(len(users) >= size, "Insufficient eligible users")
    return users[:size]


def history(data, cutoff):
    iso(cutoff)
    assets = latest(data / "asset_information.csv", "ISIN", cutoff)
    profiles = latest(data / "customer_information.csv", "customerID", cutoff)
    priced = set()
    for r in records(data / "close_prices.csv"):
        if r["timestamp"][:10] < cutoff:
            price = float(r["closePrice"])
            require(math.isfinite(price), "Nonfinite historical close")
            if price > 0:
                priced.add(r["ISIN"])
    assets = {i: r for i, r in assets.items() if i in priced}
    categories = defaultdict(set)
    for r in records(data / "asset_information.csv"):
        i = r["ISIN"]
        if i in assets and r["timestamp"] == assets[i]["timestamp"]:
            value = r.get("assetCategory", "").strip().casefold()
            categories[i].add(None if value in UNKNOWN else value)
    categories = {i: next(iter(v)) if len(v) == 1 else None for i, v in categories.items()}
    buys, seen = defaultdict(Counter), set()
    for r in records(data / "transactions.csv"):
        if r["timestamp"][:10] >= cutoff:
            continue  # no future transaction fields are interpreted
        key = tuple(sorted(r.items()))
        if key in seen:
            continue
        seen.add(key)
        if int(r["transactionID"]) >= 0 and r["transactionType"] == "Buy" and r["ISIN"] in assets:
            require(bool(r["customerID"]), "Empty historical user")
            buys[r["customerID"]][r["ISIN"]] += 1
    return assets, profiles, buys, categories


def ratio(numerator, denominator):
    require(type(numerator) is int and type(denominator) is int and 0 <= numerator <= denominator,
            "Invalid historical ratio")
    if denominator == 0:
        return 0.0
    with localcontext() as ctx:
        ctx.prec = 80
        return float((Decimal(numerator) / Decimal(denominator)).quantize(
            Decimal("0.000001"), rounding=ROUND_HALF_EVEN))


def feature_entries(users, pools, buys, categories):
    buyers = Counter(i for counts in buys.values() for i in counts)
    entries = []
    for user in users:
        ids = pools[user]
        require(len(ids) == len(set(ids)) == 50, "Require 50 unique unchanged candidates")
        counts = buys[user]
        total = sum(counts.values())
        mix = Counter()
        for i, n in counts.items():
            if categories.get(i) is not None:
                mix[categories[i]] += n
        maximum = max(buyers[i] for i in ids)
        rows = [{"candidate_id": i, "prior_asset_buys": counts.get(i, 0),
                 "category_affinity": ratio(mix.get(categories[i], 0), total) if categories.get(i) is not None else 0.0,
                 "normalized_popularity": ratio(buyers[i], maximum)} for i in ids]
        entries.append({"user_id": user, "candidate_ids": list(ids), "feature_rows": rows})
    return entries


def build(data, cutoff, end, size, teacher, *, excluded=(), expected_users=None):
    require(os.environ.get("PYTHONHASHSEED") == "0", "Launch a fresh seed-0 interpreter")
    iso(cutoff)
    iso(end)
    require(end > cutoff, "End must follow cutoff")
    assets, profiles, buys, categories = history(data, cutoff)
    require(len(assets) >= 50, "Insufficient eligible assets")
    users = select(set(profiles) & set(buys), size, excluded)
    if expected_users is not None:
        require(users == expected_users, "Selected users/order differ from pinned list")
    tokens = {i: teacher.tokens(r) for i, r in assets.items()}
    popularity = Counter(i for counts in buys.values() for i in counts)
    pools = {}
    retrieval = {}
    for u in users:
        values = teacher.content_scores(buys[u], tokens)
        pools[u] = teacher.order(values if any(values.values()) else {i: popularity[i] for i in assets})[:50]
        # Private diagnosis only: hex captures all binary64 retrieval intermediates.
        retrieval[u] = {i: v.hex() for i, v in values.items()}
    entries = feature_entries(users, pools, buys, categories)
    return {"protocol": {"cutoff": cutoff, "end_exclusive": end, "users": users,
                         "eligible_assets": sorted(assets), "source_sha256": {
                             n: sha((data / n).read_bytes()) for n in SOURCES}},
            "manifest": {"cutoff_exclusive": cutoff, "users": entries},
            "retrieval_hex": retrieval,
            "token_iteration": {i: list(set(values)) for i, values in tokens.items()}}


def fingerprints(bundle):
    p, rows = bundle["protocol"], bundle["manifest"]["users"]
    require(len(p["users"]) == len(set(p["users"])) and bool(p["users"]), "Duplicate/empty users")
    require(p["eligible_assets"] == sorted(set(p["eligible_assets"])), "Invalid eligible universe")
    require([r["user_id"] for r in rows] == p["users"], "Manifest user order differs")
    for r in rows:
        require(len(r["candidate_ids"]) == len(set(r["candidate_ids"])) == 50, "Invalid pool")
        require([v["candidate_id"] for v in r["feature_rows"]] == r["candidate_ids"], "Feature order differs")
        require(set(r["candidate_ids"]) <= set(p["eligible_assets"]), "Ineligible candidate")
        for value in r["feature_rows"]:
            require(set(value) == {"candidate_id", "prior_asset_buys", "category_affinity", "normalized_popularity"},
                    "Unexpected feature schema")
            require(type(value["prior_asset_buys"]) is int and value["prior_asset_buys"] >= 0,
                    "Invalid prior count")
            for key in ("category_affinity", "normalized_popularity"):
                v = value[key]
                require(type(v) in (int, float) and math.isfinite(v) and 0 <= v <= 1, "Invalid feature ratio")
                scaled = Decimal(str(v)) * 1_000_000
                require(scaled == scaled.to_integral_value(), "Unquantized feature ratio")
    pools = [{"user_id": r["user_id"], "candidate_ids": r["candidate_ids"]} for r in rows]
    return {"cohort": {"ordered_users": sha(canonical(p["users"])),
                       "eligible_assets": sha(canonical(p["eligible_assets"])),
                       "ordered_pools": sha(canonical(pools)), "serialized_features": sha(canonical(rows))},
            "per_user": [{"user_id": r["user_id"], "ordered_pool": sha(canonical(r["candidate_ids"])),
                          "pool_membership": sha(canonical(sorted(r["candidate_ids"]))),
                          "serialized_features": sha(canonical(r["feature_rows"]))} for r in rows]}


def compare(left, right):
    """Never reorder an input; asset-keyed views are additional diagnostics only."""
    a, b = left["protocol"], right["protocol"]
    for key in ("source_sha256", "cutoff", "end_exclusive"):
        require(a[key] == b[key], f"Comparison input pin mismatch: {key}")
    fingerprints(left)
    fingerprints(right)
    results = Counter(users=len(a["users"]), same_membership=0, same_order=0,
                      same_serialized_features=0, same_asset_keyed_features=0,
                      feature_value_differences=0, membership_only_mismatches=0,
                      ordering_only_mismatches=0)
    details = []
    left_rows = {r["user_id"]: r for r in left["manifest"]["users"]}
    right_rows = {r["user_id"]: r for r in right["manifest"]["users"]}
    require(set(left_rows) == set(right_rows), "User membership mismatch; compare cohorts before rows")
    for u in a["users"]:
        x, y = left_rows[u], right_rows[u]
        same_set = set(x["candidate_ids"]) == set(y["candidate_ids"])
        same_order = x["candidate_ids"] == y["candidate_ids"]
        xf = {r["candidate_id"]: r for r in x["feature_rows"]}
        yf = {r["candidate_id"]: r for r in y["feature_rows"]}
        common = set(xf) & set(yf)
        value_differences = sum(canonical(xf[i]) != canonical(yf[i]) for i in common)
        results["same_membership"] += same_set
        results["same_order"] += same_order
        results["same_serialized_features"] += canonical(x["feature_rows"]) == canonical(y["feature_rows"])
        results["same_asset_keyed_features"] += same_set and not value_differences
        results["feature_value_differences"] += value_differences
        results["membership_only_mismatches"] += not same_set
        results["ordering_only_mismatches"] += same_set and not same_order
        if not same_order or value_differences:
            first = next((i for i, (l, r) in enumerate(zip(x["candidate_ids"], y["candidate_ids"])) if l != r), None)
            details.append({"user_id": u, "first_position_zero_based": first,
                            "left": x, "right": y, "common_asset_feature_value_differences": value_differences})
    return {"user_membership_equal": set(a["users"]) == set(b["users"]),
            "user_order_equal": a["users"] == b["users"],
            "eligible_assets_equal": a["eligible_assets"] == b["eligible_assets"], **results}, details


def private_directory(directory):
    target = Path(directory).absolute()
    require(target.resolve().is_relative_to(ROOT), "Private output must stay inside this worktree")
    git = ["git", "-c", f"safe.directory={ROOT.as_posix()}", "-C", str(ROOT)]
    probe = target.resolve() / "bundle.json"
    relative = probe.relative_to(ROOT).as_posix()
    tracked = subprocess.check_output(git + ["ls-files", "-z"]).decode("utf-8").split("\0")
    require(not any(name and (name == relative or relative.startswith(name + "/")) for name in tracked),
            "Private path is tracked")
    require(subprocess.run(git + ["check-ignore", "--no-index", "-q", "--", relative]).returncode == 0,
            "Private output must be Git-ignored")
    require(not target.exists(), "Refusing existing output directory")
    return target


def save(path, value):
    with Path(path).open("xb") as stream:
        stream.write(canonical(value))
