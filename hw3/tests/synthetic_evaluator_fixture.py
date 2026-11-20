"""Fabricated four-user evaluator example; no FAR-Trans readers or real IDs.

Generate only synthetic normalized documents into a fresh ignored directory:
python -B -m hw3.tests.synthetic_evaluator_fixture --output-dir outputs/eval-fixture
"""
import argparse
import copy
import json

from hw3.evaluation import checks as c
from hw3.evaluation.independent_eval import private_destination


def bind_synthetic(inputs, attempts, truth):
    """Test-fixture binding only. Never use this to retag real saved artifacts."""
    for document in (attempts, truth):
        document["inputs_sha256"] = c.sha(c.canonical(inputs))
        document["protocol_hash"] = inputs["protocol"]["protocol_hash"]


def arm_input(candidates, rows, aliases):
    # Independently fabricated structure compatible with PR #14's Rows: layout.
    values = [[a, *[r[k] for k in c.FEATURES[1:]]] for a, r in zip(aliases, rows)]
    payload = "SYNTHETIC instructions; column order is ID, count, affinity, popularity.\nRows:\n" + json.dumps(values)
    return {"candidate_ids": list(candidates), "aliases_by_position": list(aliases),
            "mapping_sha256": c.mapping_hash(candidates, aliases), "settings_sha256": "b" * 64,
            "feature_payload": payload, "prompt": payload + "\nSYNTHETIC format-only suffix."}


def raw_for_assets(frozen, arm_name, assets):
    arm = frozen["arms"][arm_name]
    mapping = dict(zip(arm["candidate_ids"], arm["aliases_by_position"]))
    return json.dumps([mapping[a] for a in assets])


def make_example():
    candidates = [f"SYN-ASSET-{i:02d}" for i in range(50)]
    users = [f"SYN-USER-{i}" for i in range(1, 5)]
    protocol = {"protocol_hash": "f" * 64, "cutoff": "2021-03-01", "end_exclusive": "2021-04-01",
                "users": users, "eligible_assets": sorted(candidates + ["SYN-OUTSIDE-POOL"]),
                "candidate_count": 50, "k": 10, "exclude_seen": False}
    inputs = {"schema": c.INPUT_SCHEMA, "protocol": protocol, "users": []}
    for user in users:
        rows = [{"candidate_id": a, "prior_asset_buys": i % 5,
                 "category_affinity": 0.25, "normalized_popularity": 0.5} for i, a in enumerate(candidates)]
        inputs["users"].append({"user_id": user, "candidate_ids": list(candidates), "feature_rows": rows,
                                "control_asset_ids": candidates[10:20], "arms": {
                                    "A0": arm_input(candidates, rows, c.ALIASES),
                                    "A1": arm_input(candidates, rows, c.ALIASES[1:] + c.ALIASES[:1])}})
    attempts = {"schema": c.ATTEMPT_SCHEMA, "protocol_hash": "", "inputs_sha256": "", "records": []}
    for index, frozen in enumerate(inputs["users"]):
        for name in c.ARMS:
            assets = candidates[:10]
            if index == 0 and name == "A1":
                assets = [candidates[10], *candidates[:5], *candidates[11:15]]
            valid = (index, name) not in ((1, "A1"), (2, "A0"), (3, "A0"), (3, "A1"))
            arm = frozen["arms"][name]
            attempts["records"].append({"user_id": frozen["user_id"], "arm": name,
                                         "mapping_sha256": arm["mapping_sha256"], "settings_sha256": arm["settings_sha256"],
                                         "status": "returned", "raw_text": raw_for_assets(frozen, name, assets) if valid else "not JSON"})
    truth = {"schema": c.TRUTH_SCHEMA, "protocol_hash": "", "inputs_sha256": "",
             "users": [{"user_id": u, "relevant_asset_ids": [candidates[0]] if i < 3 else []}
                       for i, u in enumerate(users)]}
    bind_synthetic(inputs, attempts, truth)
    return copy.deepcopy((inputs, attempts, truth))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output-dir", required=True)
    args = p.parse_args()
    target = private_destination(args.output_dir)
    documents = dict(zip(("inputs", "attempts", "truth"), make_example()))
    target.mkdir(parents=True, exist_ok=False)
    digests = {}
    for name, value in documents.items():
        content = c.canonical(value)
        with (target / (name + ".json")).open("xb") as stream:
            stream.write(content)
        digests[name + "_sha256"] = c.sha(content)
    print(json.dumps(digests, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
