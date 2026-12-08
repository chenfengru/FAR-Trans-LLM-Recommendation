"""Post-sealing development comparison. No raw-data/model/truth-file reader.

Caller independently accepts native evidence before supplying outcomes. This
module validates ranking/seal consistency, not authentic historical execution.
"""
import random
from . import input_bridge as b
from .matched_scoring import compare_rankings, binary_ndcg10
from .full_references import fuse_full_record

CPU_ORDER = ("restricted_latest_buy", "three_feature_control", "item_cf")


def percentile(values, p):
    values = sorted(values)
    position = (len(values)-1)*p
    low = int(position)
    high = min(low+1, len(values)-1)
    return values[low]+(values[high]-values[low])*(position-low)


def compare_development(full, outcomes, truth, eligible_assets, *,
                        expected_full_sha256, expected_outcomes_sha256):
    b.require(b.sha(b.canonical(full)) == expected_full_sha256, "external full-envelope pin mismatch")
    b.require(full["sha256"] == b.sha(b.canonical(full["payload"])), "full payload seal mismatch")
    b.require(b.sha(b.canonical(outcomes)) == expected_outcomes_sha256, "external outcomes pin mismatch")
    entries = full["payload"]["records"]
    users = [x["record"]["user_id"] for x in entries]
    b.require(users and len(users) == len(set(users)), "full export cohort")
    pools, cpu_records, originals = {}, {m: {} for m in CPU_ORDER}, {}
    for entry in entries:
        r = entry["record"];u = r["user_id"];originals[u] = entry
        b.require(entry["sha256"] == b.sha(b.canonical(r)), "record seal mismatch")
        pool = r["ordered_candidates"];pools[u] = pool
        b.require(b.sha(b.canonical(pool)) == r["ordered_pool_sha256"], "pool seal mismatch")
        b.require(set(r["full_rankings"]) == set(CPU_ORDER), "declared three CPU methods required")
        for m in CPU_ORDER:
            order = r["full_rankings"][m]
            b.require(len(order) == len(set(order)) == 50 and set(order) == set(pool), "full50 drift")
            b.require(order[:10] == r["top10"][m], "Top10 drift")
            cpu_records[m][u] = dict(pool_sha256=r["ordered_pool_sha256"], ranking=order[:10])
    checked = compare_rankings(users=users, eligible_assets=eligible_assets,
        ordered_pools=pools, method_records=cpu_records, truth=truth,
        primary_method="item_cf", reference_method="restricted_latest_buy")
    b.require(type(outcomes) is list, "normalized native outcome array required")
    constrained = [o for o in outcomes if o.get("arm") == "constrained"]
    b.require(len(constrained) == len(users) and
              len({o["user_id"] for o in constrained}) == len(users) and
              {o["user_id"] for o in constrained} == set(users), "complete constrained cohort required")
    chosen = CPU_ORDER[0]
    for m in CPU_ORDER[1:]:
        if checked["metrics"][m]["ndcg_at_10"] > checked["metrics"][chosen]["ndcg_at_10"]+1e-12:
            chosen = m
    native = {o["user_id"]: o for o in constrained}
    llm_records = {}
    for u in users:
        o = native[u]
        b.require(type(o["accepted"]) is bool and o["pool_sha256"] ==
                  originals[u]["record"]["ordered_pool_sha256"], "native acceptance/pool mismatch")
        if o["accepted"]:
            llm_records[u] = dict(pool_sha256=o["pool_sha256"], ranking=o["ranking"])
        else:
            b.require(o["ranking"] is None and type(o.get("reason")) is str and o["reason"],
                      "unserved must have no fabricated ranking and explicit reason")
    served = [u for u in users if native[u]["accepted"]]
    if served:
        compare_rankings(users=served, eligible_assets=eligible_assets,
            ordered_pools={u:pools[u] for u in served},
            method_records={"cpu":{u:cpu_records[chosen][u] for u in served}, "llm":llm_records},
            truth={u:truth[u] for u in served},primary_method="llm",reference_method="cpu")
    scores = {m:[binary_ndcg10(cpu_records[m][u]["ranking"],set(truth[u])) for u in users]
              for m in CPU_ORDER}
    scores.update({m:[] for m in ("constrained","H1","H2","H3")})
    changed = {m:0 for m in ("constrained","H1","H2","H3")}
    rows = []
    for u in users:
        baseline = originals[u]["record"]["top10"][chosen]
        if native[u]["accepted"]:
            item = originals[u]
            fused = fuse_full_record(item["record"], native[u]["ranking"], cpu_method=chosen,
                expected_record_sha256=item["sha256"],
                expected_pool_sha256=native[u]["pool_sha256"])
            rankings = {"constrained":native[u]["ranking"], **fused["rankings"]}
            for m, ranking in rankings.items():
                scores[m].append(binary_ndcg10(ranking,set(truth[u])))
                changed[m] += ranking != baseline
                for rank, asset in enumerate(ranking,1):
                    rows.append(dict(method=m,user_id=u,rank=rank,ISIN=asset))
        else:
            for m in changed:scores[m].append(0.0)
    nonempty = [i for i,u in enumerate(users) if truth[u]]
    metrics = {m:dict(users=len(users),nonempty_truth_users=len(nonempty),
        all_user_mean=sum(values)/len(users),
        nonempty_mean=(sum(values[i] for i in nonempty)/len(nonempty) if nonempty else None))
        for m,values in scores.items()}
    contrasts = {"fixed_primary_constrained_minus_latest_buy":("constrained","restricted_latest_buy")}
    contrasts.update({m+"_minus_selected_cpu":(m,chosen) for m in changed})
    rng = random.Random(20261209)
    paired = {name:[scores[a][i]-scores[c][i] for i in range(len(users))]
              for name,(a,c) in contrasts.items()}
    draws = {name:[] for name in contrasts}
    for _ in range(10000):
        indices = [rng.randrange(len(users)) for _ in users]
        for name,values in paired.items():
            draws[name].append(sum(values[i] for i in indices)/len(users))
    summary = {
        "schema":"fixed-development-system-utility-comparison-v1",
        "scope":"exposed May development selection; not official FKN evaluation",
        "estimand":"all_fixed_users_zero_utility_invalid_or_unserved",
        "cpu_base":chosen, "cpu_tie_order":CPU_ORDER,"tie_tolerance":1e-12,
        "metrics":metrics,"served":len(served),"unserved":len(users)-len(served),
        "llm_induced_order_or_membership_changes":changed,
        "paired":{name:dict(mean=sum(v)/len(v),ci95=[percentile(draws[name],.025),
                                                  percentile(draws[name],.975)])
                  for name,v in paired.items()},
        "bootstrap":{"draws":10000,"seed":20261209,"unit":"paired fixed user"},
        "selection_uncertainty":"hybrid/CPU selection uses this exposed development; CIs do not correct selection",
        "native_execution_authenticity":"must be independently established upstream",
        "automatic_final_submission":False}
    candidates = [m for m in ("constrained","H1","H2","H3") if changed[m]>0 and served]
    winner = None
    for m in candidates:
        if winner is None or metrics[m]["all_user_mean"]>metrics[winner]["all_user_mean"]+1e-12:
            winner=m
    summary["development_candidate"] = winner
    summary["candidate_rule"] = "positive observed LLM ranking change required; tied order constrained,H1,H2,H3"
    return {"shareable_summary":summary,"private_accepted_rows":rows,
            "private_paired_differences":paired}
