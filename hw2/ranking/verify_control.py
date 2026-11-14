"""Independently verify a saved deterministic run; private details stay in outputs."""
import argparse
import csv
import hashlib
import importlib.util
import json
import math
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def verify(baseline, manifest, run):
    protocol = read_json(baseline / "protocol.json")
    assert read_json(run / "protocol.json") == protocol
    assert (baseline / "contexts.jsonl").read_bytes() == (run / "contexts.jsonl").read_bytes()
    contexts = [json.loads(line) for line in (baseline / "contexts.jsonl").read_text().splitlines()]
    document = read_json(manifest)
    assert document["protocol_hash"] == protocol["protocol_hash"]
    assert [e["user_id"] for e in document["users"]] == protocol["users"]
    predictions = read_csv(run / "predictions.csv")
    original = read_csv(baseline / "predictions.csv")
    assert [r for r in predictions if r["method"] != "custom"] == original
    baseline_metrics, metrics = read_json(baseline / "metrics.json"), read_json(run / "metrics.json")
    for method, values in baseline_metrics["methods"].items():
        assert metrics["methods"][method] == values
    assert metrics["custom_failures"] == []
    spec = importlib.util.spec_from_file_location("verification_teacher", ROOT / "third_party/teacher_far_trans/starter.py")
    teacher = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(teacher)
    # Truth is introduced only for post-run evaluation, never manifest construction.
    _, _, _, truth, _, _ = teacher.load_data(ROOT / "data", protocol["cutoff"], 30)
    per_user = {r["user_id"]: r for r in read_csv(run / "per_user.csv") if r["method"] == "custom"}
    values, nonempty, examples = [], [], []
    for entry, context in zip(document["users"], contexts):
        uid, ids, rows = entry["user_id"], entry["candidate_ids"], entry["feature_rows"]
        assert ids == [a["id"] for a in context["candidate_assets"]]
        # Independent exact rational implementation of S, without importing the scorer.
        scores = [Fraction(min(r["prior_asset_buys"], 3), 3)
                  + Fraction(str(r["category_affinity"]))
                  + Fraction(str(r["normalized_popularity"])) for r in rows]
        expected = [ids[i] for i in sorted(range(50), key=lambda i: (-scores[i], i))[:10]]
        ranked = sorted((int(r["rank"]), r["ISIN"]) for r in predictions
                        if r["method"] == "custom" and r["user_id"] == uid)
        assert [rank for rank, _ in ranked] == list(range(1, 11))
        assert [isin for _, isin in ranked] == expected
        relevant = truth.get(uid, set()) & set(protocol["eligible_assets"])
        terms = [1 / math.log2(rank + 1) if isin in relevant else 0.0
                 for rank, isin in ranked]
        ideal = sum(1 / math.log2(rank + 1) for rank in range(1, min(10, len(relevant)) + 1))
        value = sum(terms) / ideal if ideal else 0.0
        assert int(per_user[uid]["relevant_count"]) == len(relevant)
        assert math.isclose(value, float(per_user[uid]["ndcg_at_10"]), rel_tol=0, abs_tol=1e-14)
        values.append(value)
        if relevant:
            nonempty.append(value)
            examples.append(dict(user_id=uid, candidate_rows=rows, ranked_ids=expected,
                                 relevant_ids=sorted(relevant), dcg_terms=terms,
                                 dcg=sum(terms), idcg=ideal, ndcg_at_10=value))
    custom = metrics["methods"]["custom"]
    assert len(values) == custom["users"] == 100
    assert len(nonempty) == custom["nonempty_truth_users"] == 11
    assert math.isclose(sum(values)/100, custom["ndcg_at_10"], rel_tol=0, abs_tol=1e-14)
    assert math.isclose(sum(nonempty)/11, custom["ndcg_at_10_nonempty"], rel_tol=0, abs_tol=1e-14)
    events = [json.loads(line) for line in (run / "evaluation-events.jsonl").read_text().splitlines()]
    assert [e["user_id"] for e in events] == protocol["users"]
    assert all(not e["failed"] and not e["repaired"] and e["fallback"] is None for e in events)
    timing = read_json(run / "evaluation-run.json")
    digest = hashlib.sha256(manifest.read_bytes()).hexdigest()
    assert digest == timing["manifest_sha256"] and timing["pythonhashseed"] == "0"
    example = max(examples, key=lambda e: e["ndcg_at_10"])
    example["attribution"] = "AI-executed example for pending student personal verification"
    (run / "verification-example.json").write_text(json.dumps(example, indent=2) + "\n")
    summary = dict(protocol_hash=protocol["protocol_hash"], manifest_sha256=digest,
                   candidate_parity_users=100, independently_verified_rankings=100,
                   independently_verified_ndcg_users=100, official_baselines_exactly_match=True,
                   custom=custom, failures=0, repairs=0, fallbacks=0,
                   whole_run_elapsed_seconds=timing["whole_run_elapsed_seconds"],
                   attribution="AI-executed; no personal verification or LLM inference claimed")
    (run / "verification-summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--run", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(verify(args.baseline, args.manifest, args.run), indent=2))
