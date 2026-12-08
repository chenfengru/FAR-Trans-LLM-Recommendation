"""Ranking-level matched checks + nDCG math; synthetic-only until joint freeze.

No raw-data, truth-file, model, alias-decoding, or native-attempt reader.
Call only AFTER the separately versioned native-output/evidence acceptance.
"""
from math import log2
from pathlib import Path

from . import input_bridge as b


def binary_ndcg10(ranking, relevant):
    """Binary gain; full eligible truth in IDCG, including out-of-pool assets."""
    if not relevant:
        return 0.0
    gain = sum(1 / log2(i + 2) for i, asset in enumerate(ranking[:10])
               if asset in relevant)
    ideal = sum(1 / log2(i + 2) for i in range(min(10, len(relevant))))
    return gain / ideal


def compare_rankings(*, users, eligible_assets, ordered_pools, method_records,
                     truth, primary_method, reference_method):
    """Validate all exact same users/pools, then aggregate already accepted ranks.

    Each method record has exactly pool_sha256 and ranking. No operational
    failure is silently removed or assigned zero. Incomplete inputs fail.
    Truth must explicitly contain EVERY selected user, including empty sets.
    This API does not establish truth/source authenticity or native acceptance.
    """
    b.require(type(users) is list and users, "explicit nonempty ordered users required")
    for user in users:
        b.identifier(user)
    b.require(len(users) == len(set(users)), "duplicate users")
    user_set = set(users)
    assets = list(eligible_assets)
    for asset in assets:
        b.identifier(asset)
    b.require(len(assets) == len(set(assets)) and len(assets) >= 50, "eligible universe")
    eligible = set(assets)
    b.require(type(ordered_pools) is dict and set(ordered_pools) == user_set,
              "pool cohort mismatch")
    b.require(type(truth) is dict and set(truth) == user_set,
              "truth must explicitly include every selected user")
    truth_sets, pool_pins = {}, {}
    for user in users:
        pool = ordered_pools[user]
        b.require(type(pool) is list and len(pool) == len(set(pool)) == 50,
                  "expected 50 unique ordered candidates")
        for asset in pool:
            b.identifier(asset)
        b.require(set(pool) <= eligible, "ineligible pool member")
        values = truth[user]
        b.require(type(values) in (list, tuple, set, frozenset), "truth collection")
        for asset in values:
            b.identifier(asset)
        b.require(len(values) == len(set(values)) and set(values) <= eligible,
                  "truth must be distinct and full-universe eligible")
        truth_sets[user] = set(values)
        pool_pins[user] = b.sha(b.canonical(pool))
    b.require(type(method_records) is dict and len(method_records) >= 2,
              "at least two declared methods required")
    for method in method_records:
        b.identifier(method)
    b.require(primary_method != reference_method and
              primary_method in method_records and reference_method in method_records,
              "declare distinct primary and reference methods")
    metrics = {}
    nonempty = sum(bool(truth_sets[user]) for user in users)
    for method, records in method_records.items():
        b.require(type(records) is dict and set(records) == user_set,
                  "method cohort mismatch; do not silently drop unserved users")
        values = []
        nonempty_values = []
        for user in users:
            record = records[user]
            b.require(type(record) is dict and
                      set(record) == {"pool_sha256", "ranking"}, "method record schema")
            b.require(record["pool_sha256"] == pool_pins[user], "method pool seal mismatch")
            ranking = record["ranking"]
            b.require(type(ranking) is list and len(ranking) == len(set(ranking)) == 10,
                      "expected ten distinct ranked assets")
            for asset in ranking:
                b.identifier(asset)
            b.require(set(ranking) <= set(ordered_pools[user]), "out-of-pool recommendation")
            value = binary_ndcg10(ranking, truth_sets[user])
            values.append(value)
            if truth_sets[user]:
                nonempty_values.append(value)
        metrics[method] = {
            "users": len(users), "nonempty_truth_users": nonempty,
            "empty_truth_users": len(users) - nonempty,
            "ndcg_at_10": sum(values) / len(users),
            "ndcg_at_10_nonempty": (sum(nonempty_values) / nonempty if nonempty else None),
        }
    first, ref = metrics[primary_method], metrics[reference_method]
    return {
        "schema": "track-a-matched-ranking-metrics-v1",
        "status": "synthetic_only_protocol_pending",
        "acceptance_scope": "complete same-user original-asset rankings and pool seals only",
        "native_evidence_acceptance": "required_separately_not_established_here",
        "source_sha256": b.sha(Path(__file__).read_bytes()),
        "cohort_sha256": b.sha(b.canonical(users)),
        "eligible_universe_sha256": b.sha(b.canonical(sorted(eligible))),
        "ordered_pools_sha256": b.sha(b.canonical(ordered_pools)),
        "method_records_sha256": b.sha(b.canonical(method_records)),
        "truth_sha256": b.sha(b.canonical({u: sorted(truth_sets[u]) for u in users})),
        "metrics": metrics,
        "primary_comparison": {
            "method": primary_method, "reference": reference_method,
            "delta_ndcg_at_10": first["ndcg_at_10"] - ref["ndcg_at_10"],
            "delta_ndcg_at_10_nonempty": (
                first["ndcg_at_10_nonempty"] - ref["ndcg_at_10_nonempty"]
                if nonempty else None),
        },
    }
