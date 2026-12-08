"""Check independent metric arithmetic against pinned supplied pure functions."""
import random
from pathlib import Path
import math

from . import input_bridge as b
from .matched_scoring import binary_ndcg10, compare_rankings
from .synthetic_compatibility import functions

STARTER_SHA256 = "c19b21adeb824737d09835fb5b8818e2d310fee83e5af909eaf8897ea1705b24"


def run(starter_source):
    path = Path(starter_source)
    b.require(path.is_file() and not path.is_symlink() and path.suffix == ".py",
              "expected pinned starter source")
    raw = path.read_bytes()
    b.require(b.sha(raw) == STARTER_SHA256, "supplied starter byte hash mismatch")
    teacher = functions(raw.decode("utf-8"), ["ndcg10", "aggregate"], {"math": math})
    assets = [f"INVENTED-{i:02}" for i in range(60)]
    users = ["invented-one", "invented-two", "invented-empty"]
    checks = 0
    for seed in range(200):
        rng = random.Random(seed)
        pools = {u: rng.sample(assets, 50) for u in users}
        truth = {u: rng.sample(assets, rng.randrange(61)) for u in users[:2]}
        truth[users[-1]] = []
        methods = {
            name: {u: {"pool_sha256": b.sha(b.canonical(pools[u])),
                       "ranking": rng.sample(pools[u], 10)} for u in users}
            for name in ("llm", "latest")}
        result = compare_rankings(users=users, eligible_assets=assets, ordered_pools=pools,
                                  method_records=methods, truth=truth,
                                  primary_method="llm", reference_method="latest")
        for method, records in methods.items():
            teacher_rows = []
            for u in users:
                ranking, relevant = records[u]["ranking"], set(truth[u])
                expected = teacher.ndcg10(ranking, relevant)
                b.require(binary_ndcg10(ranking, relevant) == expected, "nDCG mismatch")
                checks += 1
                teacher_rows.append({"ndcg_at_10": expected, "relevant_count": len(relevant)})
            expected = teacher.aggregate(teacher_rows)
            for key in ("ndcg_at_10", "ndcg_at_10_nonempty"):
                b.require(result["metrics"][method][key] == expected[key], "mean mismatch")
                checks += 1
    return {"schema": "track-a-synthetic-metric-crosscheck-v1", "cases": 200,
            "checks_passed": checks, "comparison": "exact floating-point equality",
            "supplied_starter_sha256": STARTER_SHA256,
            "compiled_functions": ["ndcg10", "aggregate"],
            "real_truth_read": False, "official_evaluator_main_calls": 0}
