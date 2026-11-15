"""Build PR #9's proposed features against an unchanged local baseline.

This is a provisional integration experiment, not team approval of the policy.
Supply feature_manifest.py and feature_prompt.py from PR head 71c4a59.
No model is called and no protocol hash is replaced.
"""
import argparse
import hashlib
import importlib
import json
import os
import time
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BUILDER_SHA = {
    "feature_manifest.py": "51dda0234a92dd1a4b881ed623924fb3a90138b29211b2b7d29e23f4aeceec79",
    "feature_prompt.py": "068edab61bdd6f9eb3bf10d926a8f690321bfdd8c1df043e06b04d2c8c19694b",
}


def main():
    started = time.perf_counter()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--builder-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    if os.environ.get("PYTHONHASHSEED") != "0":
        parser.error("Launch a fresh process with PYTHONHASHSEED=0")
    baseline, source, output = (p.resolve() for p in
                                (args.baseline, args.builder_dir, args.output_dir))
    if output.exists():
        parser.error("Output exists; preserve earlier artifacts")
    for name, expected in BUILDER_SHA.items():
        if hashlib.sha256((source / name).read_bytes()).hexdigest() != expected:
            parser.error(f"PR #9 source mismatch: {name}")
    protocol = json.loads((baseline / "protocol.json").read_text())
    body = {k: v for k, v in protocol.items() if k != "protocol_hash"}
    if hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest() != protocol["protocol_hash"]:
        parser.error("Invalid baseline protocol hash")
    for name, digest in protocol["source_sha256"].items():
        if hashlib.sha256((ROOT / "data" / name).read_bytes()).hexdigest() != digest:
            parser.error(f"Source differs from local baseline: {name}")
    saved = [json.loads(line) for line in
             (baseline / "contexts.jsonl").read_text().splitlines()]
    sys.path[:0] = [str(source), str(ROOT / "individual/xiayuqi/hw2")]
    builder = importlib.import_module("feature_manifest")
    users, contexts, _, _, _ = builder.generate(ROOT / "data", protocol["cutoff"])
    if users != protocol["users"] or list(contexts.values()) != saved:
        parser.error("History-only contexts differ from local baseline")
    pools = {c["user_id"]: [a["id"] for a in c["candidate_assets"]] for c in saved}
    document, counts, _ = builder.build_document(ROOT / "data", protocol, pools)
    content = builder.canonical_bytes(document)
    if content != builder.canonical_bytes(builder.build_document(ROOT / "data", protocol, pools)[0]):
        raise ValueError("Repeated build differs")
    output.mkdir(parents=True)
    builder.LOCAL = output  # Temporary historical-only CSVs remain ignored.
    builder.verify_future_removal(ROOT / "data", protocol, pools, content)
    manifest = output / "manifest.json"
    manifest.write_bytes(content)
    digest = hashlib.sha256(content).hexdigest()
    builder.read_shared_manifest(manifest, digest, protocol, pools)
    summary = {
        "preparation_elapsed_seconds": time.perf_counter() - started,
        "python_version": sys.version, "pythonhashseed": os.environ["PYTHONHASHSEED"],
        "baseline": str(baseline),
        "baseline_contexts_sha256": hashlib.sha256((baseline / "contexts.jsonl").read_bytes()).hexdigest(),
        "ordered_candidate_parity_users": len(users),
        "feature_rows_validated": sum(len(e["feature_rows"]) for e in document["users"]),
        "status": builder.STATUS, "protocol_hash": protocol["protocol_hash"],
        "manifest_sha256": digest, "builder_pr": 9,
        "builder_revision": "71c4a59b371293918a2119f50231166eb7bf5ebc",
        "builder_source_sha256": BUILDER_SHA, "counts": counts,
        "repeat_build_identical": True, "future_removal_identical": True,
        "history_only_contexts_match_baseline": True, "model_calls": 0,
        "attribution": "AI-executed; personal verification and team agreement pending",
    }
    (output / "preparation.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
