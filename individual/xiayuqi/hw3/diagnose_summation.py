"""Counterfactual numerical diagnosis only; never writes replacement manifests.

On 3.13, substitute sequential float addition and/or saved token iteration in a
private copy of the teacher retrieval function. Compare sealed 3.10 binary64
intermediates. The real
teacher module, order rule, saved pools and hashes remain untouched.
"""
import argparse
import json
from pathlib import Path
import platform
import types

import independent_builder as own


def sequential_sum(values, start=0):
    total = start
    for value in values:
        total += value
    return total


def legacy_function(teacher, overrides=None):
    original = teacher.content_scores
    return types.FunctionType(original.__code__, {**original.__globals__, **(overrides or {"sum": sequential_sum})},
                              original.__name__, original.__defaults__, original.__closure__)


def diagnose(left, right, data):
    own.require(platform.python_version() == "3.13.14", "Run diagnosis on pinned Python 3.13.14")
    teacher = own.load_module(own.ROOT / "third_party/teacher_far_trans/starter.py", "diagnostic_teacher")
    summary = {"python": platform.python_version(), "diagnostic_only_no_replacement": True, "windows": {}}
    for window in ("march", "april"):
        old = json.loads((left / f"independent-{window}.json").read_bytes())
        new = json.loads((right / f"independent-{window}.json").read_bytes())
        for n in own.SOURCES:
            own.require(own.sha((data / n).read_bytes()) == old["protocol"]["source_sha256"][n]
                        == new["protocol"]["source_sha256"][n], "Source CSV checksum mismatch")
        own.require(old["protocol"] == new["protocol"], "Input protocol mismatch")
        assets, _, buys, _ = own.history(data, old["protocol"]["cutoff"])
        tokens = {i: teacher.tokens(r) for i, r in assets.items()}
        saved_orders = {tuple(sorted(v)): v for v in old["token_iteration"].values()}
        def previous_set(values):
            return saved_orders[tuple(sorted(values))]
        variants = {"sequential_sum_only": legacy_function(teacher),
                    "previous_token_order_only": legacy_function(teacher, {"set": previous_set}),
                    "sequential_sum_and_previous_token_order": legacy_function(
                        teacher, {"sum": sequential_sum, "set": previous_set})}
        counts = {key: {"all_binary64_values_equal_users": 0, "ordered_pools_equal_users": 0} for key in variants}
        normal_equal = 0
        old_rows = {r["user_id"]: r for r in old["manifest"]["users"]}
        for user in old["protocol"]["users"]:
            actual = teacher.content_scores(buys[user], tokens)
            normal_equal += {i: v.hex() for i, v in actual.items()} == new["retrieval_hex"][user]
            for key, function in variants.items():
                diagnostic = function(buys[user], tokens)
                counts[key]["all_binary64_values_equal_users"] += (
                    {i: v.hex() for i, v in diagnostic.items()} == old["retrieval_hex"][user])
                counts[key]["ordered_pools_equal_users"] += teacher.order(diagnostic)[:50] == old_rows[user]["candidate_ids"]
        n = len(old["protocol"]["users"])
        own.require(normal_equal == n, "Unchanged 3.13 retrieval no longer matches its saved artifact")
        summary["windows"][window] = {"users": n, "diagnostic_variants": counts,
                                      "assets_with_token_iteration_difference": sum(
                                          old["token_iteration"][i] != new["token_iteration"][i] for i in tokens),
                                      "unchanged_313_matches_saved_313_values": normal_equal}
    return summary


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--left-run", type=Path, required=True)
    p.add_argument("--right-run", type=Path, required=True)
    p.add_argument("--data-dir", type=Path, required=True)
    p.add_argument("--aggregate-json", type=Path, required=True)
    args = p.parse_args()
    summary = diagnose(args.left_run, args.right_run, args.data_dir)
    own.save(args.aggregate_json, summary)
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
