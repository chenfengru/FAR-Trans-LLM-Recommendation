"""Synthetic-only source compatibility probe; reads pinned .py files, not data."""
import ast
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal
from fractions import Fraction
import math
from pathlib import Path
import random
from types import SimpleNamespace

from . import input_bridge as b
from . import cpu_references as refs
from .test_input_bridge import CUTOFF, prepared, source_bytes

PINS = {
    "final/development/g0/audit.py":
        "d08a07faf3314df49df559096c86b76162fa8f2c4325e951abde3919e175cc8c",
    "final/development/g1/audit.py":
        "348cc8154f6480f9024f1c55ca1df676110246189a508d9b8d4ffbb765e56c85",
    "third_party/teacher_far_trans/starter.py":
        "c19b21adeb824737d09835fb5b8818e2d310fee83e5af909eaf8897ea1705b24",
    "hw2/ranking/scoring.py":
        "bd530100271e4f7f3f46f8646b0e2f2fe068fff6c895b278a5d02e00700fde0b",
}


def functions(source, names, environment):
    """Compile only named, pin-verified pure functions; never legacy snapshot()."""
    tree = ast.parse(source)
    nodes = [node for node in tree.body
             if isinstance(node, ast.FunctionDef) and node.name in names]
    b.require({node.name for node in nodes} == set(names), "legacy function missing")
    exec(compile(ast.Module(body=nodes, type_ignores=[]),
                 "<pinned-synthetic-functions>", "exec"), environment)
    return SimpleNamespace(**{name: environment[name] for name in names})


def run(snapshot_dir):
    root, sources = Path(snapshot_dir), {}
    for name, pin in PINS.items():
        path = root / name
        b.require(path.is_file() and not path.is_symlink(), "legacy source missing")
        raw = path.read_bytes()
        b.require(b.sha(raw) == pin, "legacy raw source pin mismatch")
        sources[name] = raw.decode("utf-8")
    starter = functions(sources["third_party/teacher_far_trans/starter.py"],
                        ["content_scores", "popularity_scores", "order"],
                        {"math": math, "defaultdict": defaultdict, "Counter": Counter})
    g0 = functions(sources["final/development/g0/audit.py"],
                   ["unique_prefix", "balanced_union", "candidates_for"],
                   {"starter": starter, "date": date})
    g0.require, g0.starter = b.require, starter
    g1 = functions(sources["final/development/g1/audit.py"],
                   ["categories_asof", "ratio", "feature_rows", "latest_rank"],
                   {"g0": g0, "Counter": Counter, "Fraction": Fraction, "date": date})
    scorer = functions(sources["hw2/ranking/scoring.py"],
                       ["_six_decimal_units", "score_candidate_rows", "rank_top10"],
                       {"SCALE": 1_000_000,
                        "FIELDS": ("candidate_id", "prior_asset_buys",
                                   "category_affinity", "normalized_popularity"),
                        "Decimal": Decimal, "isfinite": math.isfinite})
    current_rank, _ = refs.control_scorer()
    checks = users = 0
    def check(value, label):
        nonlocal checks
        b.require(value, label)
        checks += 1
    for seed in range(12):
        rng = random.Random(seed)
        extra = {"customer_information.csv": [], "transactions.csv": []}
        tid = 100
        for i in range(5):
            uid = f"synthetic-{i}"
            extra["customer_information.csv"].append(
                {"customerID": uid, "timestamp": "2021-01-01"})
            for _ in range(rng.randint(1, 25)):
                extra["transactions.csv"].append({
                    "transactionID": str(tid), "customerID": uid,
                    "ISIN": f"S{rng.randrange(60):02}",
                    "transactionType": "Buy",
                    "timestamp": f"2021-04-{rng.randint(1, 30):02}"})
                tid += 1
        bundle, data, _ = prepared(source_bytes(extra))
        snap = b.snapshot_inputs(data, cutoff=CUTOFF)
        cats = [{"ISIN": f"S{i:02}", "timestamp": "2021-01-01",
                 "assetCategory": rng.choice(["Bond", "Equity", "", "Not_Available"])}
                for i in range(60)]
        # Same-time metadata conflict and unknown category are explicit.
        cats += [{"ISIN": "S00", "timestamp": "2021-02-01", "assetCategory": "Bond"},
                 {"ISIN": "S00", "timestamp": "2021-02-01", "assetCategory": "Equity"}]
        categories = refs.categories_asof(cats, CUTOFF)
        check(categories == g1.categories_asof(cats, CUTOFF), "category mismatch")
        popularity = starter.popularity_scores(snap["history"], snap["eligible"])
        check(popularity == dict(snap["popularity"]), "popularity mismatch")
        for record in bundle["records"]:
            uid = record["payload"]["user_id"]
            pool = record["payload"]["ordered_candidates"]
            legacy, _, _, _ = g0.candidates_for(
                snap["history"][uid], snap["last"][uid],
                {asset: [] for asset in snap["eligible"]}, popularity)
            check(pool == legacy["recent_buy50"], "ordered Recent-Buy50 mismatch")
            check(b.restricted_latest_buy(pool, snap["last"][uid], popularity) ==
                  g1.latest_rank(pool, snap["last"][uid], popularity),
                  "restricted Latest Buy mismatch")
            rows = refs.control_features(pool, snap["history"][uid], categories, popularity)
            old_rows = g1.feature_rows(pool, snap["history"][uid], categories, popularity)
            check(b.canonical(rows) == b.canonical(old_rows), "Control feature bytes differ")
            check(current_rank(pool, rows) == scorer.rank_top10(pool, old_rows),
                  "Control Top10 mismatch")
            users += 1
    return {"schema": "track-a-synthetic-source-compatibility-v1",
            "source_pins": PINS, "cases": 12, "synthetic_user_pool_pairs": users,
            "checks_passed": checks, "real_data_read": False, "labels_read": False,
            "legacy_snapshot_called": False,
            "scope": "pure function compatibility, not real-May or historical result replay"}
