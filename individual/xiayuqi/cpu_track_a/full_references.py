"""Versioned full50 export and fusion bridge; original v1 stays unchanged."""
from pathlib import Path
from . import input_bridge as b
from . import cpu_references as refs
from .item_cf import Purchase, fit
from .fusion import fuse, changes


def prepare_full_references(bundle, data, receipts, category_rows, **validation):
    old = refs.prepare_references(bundle, data, receipts, category_rows, **validation)
    snap = b.snapshot_inputs(data, cutoff=bundle["manifest"]["cutoff"])
    model = fit((Purchase(u, a, snap["last"][u][a]) for u in sorted(snap["history"])
                 for a in sorted(snap["history"][u])), snap["eligible"], cutoff=snap["cutoff"])
    from hw2.ranking.scoring import score_candidate_rows
    records = []
    for source, previous in zip(bundle["records"], old["payload"]["records"]):
        uid = source["payload"]["user_id"]
        pool = source["payload"]["ordered_candidates"]
        scores = score_candidate_rows(pool, previous["control_feature_rows"])
        order = sorted(range(50), key=lambda i: (-scores[i][1], i))
        full = {"restricted_latest_buy": list(pool),
                "item_cf": [r.asset_id for r in model.rank(uid, pool, k=50)],
                "three_feature_control": [scores[i][0] for i in order]}
        for name, ranking in full.items():
            b.require(len(ranking) == len(set(ranking)) == 50 and set(ranking) == set(pool),
                      "incomplete full50 export")
            b.require(ranking[:10] == previous["rankings"][name], "v1 Top10 changed")
        record = {"user_id": uid, "ordered_candidates": list(pool),
                  "ordered_pool_sha256": source["ordered_pool_sha256"],
                  "full_rankings": full, "top10": previous["rankings"]}
        records.append({"record": record, "sha256": b.sha(b.canonical(record))})
    payload = {"schema": "track-a-cpu-full50-v1", "status": "synthetic_only_protocol_pending",
               "reference_v1_sha256": old["sha256"],
               "input_manifest_sha256": old["payload"]["input_manifest_sha256"],
               "implementation_sha256": b.sha(Path(__file__).read_bytes()), "records": records}
    return {"payload": payload, "sha256": b.sha(b.canonical(payload))}


def fuse_full_record(record, llm_top10, *, cpu_method, expected_record_sha256,
                     expected_pool_sha256):
    b.require(b.sha(b.canonical(record)) == expected_record_sha256, "full50 external seal mismatch")
    pool = record["ordered_candidates"]
    b.require(b.sha(b.canonical(pool)) == record["ordered_pool_sha256"] ==
              expected_pool_sha256, "LLM/CPU pool mismatch")
    b.require(cpu_method in record["full_rankings"], "unknown declared CPU reference")
    cpu = record["full_rankings"][cpu_method]
    b.require(len(cpu) == 50 and len(set(cpu)) == 50 and set(cpu) == set(pool),
              "full50 pool differs")
    b.require(cpu[:10] == record["top10"][cpu_method], "Top10 prefix mismatch")
    rankings = {v: fuse(cpu, llm_top10, variant=v) for v in ("H1", "H2", "H3")}
    return {"user_id": record["user_id"], "cpu_method": cpu_method,
            "ordered_pool_sha256": expected_pool_sha256, "rankings": rankings,
            "changes": {v: changes(cpu[:10], rank) for v, rank in rankings.items()}}
