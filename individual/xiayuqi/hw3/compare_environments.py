"""Strict cross-runtime/cross-platform comparison of saved historical inputs.

Refuses mixed data, source, window or selected-list pins. Does not repair, reorder
or replace any artifact/hash. First differences and per-user hashes remain private.
Exit 1 means measured parity failed; exit 2 means inputs could not be compared.
"""
import argparse
import json
from pathlib import Path

import independent_builder as own


def compare_runs(left, right, left_pin, right_pin):
    own.require(own.sha((left / "summary.json").read_bytes()) == left_pin, "Left summary checksum mismatch")
    own.require(own.sha((right / "summary.json").read_bytes()) == right_pin, "Right summary checksum mismatch")
    a = json.loads((left / "summary.json").read_bytes())
    b = json.loads((right / "summary.json").read_bytes())
    for key in ("pins", "selected_list_file_sha256", "source_code_sha256"):
        own.require(a[key] == b[key], f"Run pin mismatch: {key}")
    summary = {"environments": [a["environment"], b["environment"]], "windows": {}, "exact_parity": True}
    private = {}
    for window in ("march", "april"):
        x = json.loads((left / f"independent-{window}.json").read_bytes())
        y = json.loads((right / f"independent-{window}.json").read_bytes())
        # Verify summaries/fingerprints against actual artifacts, never trust saved hashes alone.
        for run, bundle, meta in ((left, x, a), (right, y, b)):
            own.require(own.sha((run / f"independent-{window}.json").read_bytes()) ==
                        meta["windows"][window]["independent_bundle_sha256"], "Independent bundle checksum mismatch")
            hashes = own.fingerprints(bundle)
            own.require(hashes == json.loads((run / f"fingerprints-{window}.json").read_bytes()),
                        "Saved per-user/cohort fingerprint mismatch")
            own.require(hashes["cohort"] == meta["windows"][window]["cohort_hashes"], "Summary hash mismatch")
            reference = {"protocol": json.loads((run / f"reference-{window}/protocol.json").read_bytes()),
                         "manifest": json.loads((run / f"reference-{window}/manifest.json").read_bytes())}
            provenance = json.loads((run / f"reference-{window}/provenance.json").read_bytes())
            own.require(set(provenance["file_sha256"]) == {"protocol.json", "manifest.json", "contexts.jsonl"},
                        "Incomplete reference seal")
            for filename, checksum in provenance["file_sha256"].items():
                own.require(filename in ("protocol.json", "manifest.json", "contexts.jsonl"), "Unknown sealed file")
                own.require(own.sha((run / f"reference-{window}" / filename).read_bytes()) == checksum,
                            "Reference sealed-file checksum mismatch")
            contract = reference["protocol"]
            protocol_hash = own.sha(json.dumps({k: v for k, v in contract.items() if k != "protocol_hash"},
                                               sort_keys=True).encode("utf-8"))
            own.require(protocol_hash == contract["protocol_hash"] == provenance["protocol_hash"]
                        == reference["manifest"]["protocol_hash"], "Reference protocol hash mismatch")
            intra, _ = own.compare(bundle, reference)
            own.require(intra["same_order"] == intra["users"] == intra["same_serialized_features"],
                        "Reference/independent parity is not complete")
        result, details = own.compare(x, y)
        retrieval_counts = {"users_with_binary64_retrieval_differences": 0, "asset_values_differing": 0}
        for u in x["protocol"]["users"]:
            nx, ny = x["retrieval_hex"][u], y["retrieval_hex"][u]
            own.require(set(nx) == set(ny), "Retrieval universe mismatch")
            changed = sum(nx[i] != ny[i] for i in nx)
            retrieval_counts["users_with_binary64_retrieval_differences"] += bool(changed)
            retrieval_counts["asset_values_differing"] += changed
        private[window] = {"first_differences": details,
                           "left_fingerprints": own.fingerprints(x), "right_fingerprints": own.fingerprints(y)}
        summary["windows"][window] = {**result, **retrieval_counts,
                                      "cohort_hashes": [own.fingerprints(x)["cohort"], own.fingerprints(y)["cohort"]]}
        exact = (result["user_order_equal"] and result["eligible_assets_equal"] and
                 result["same_order"] == result["users"] == result["same_serialized_features"])
        summary["exact_parity"] &= exact
    return summary, private


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--left-run", type=Path, required=True)
    p.add_argument("--right-run", type=Path, required=True)
    p.add_argument("--left-summary-sha256", required=True)
    p.add_argument("--right-summary-sha256", required=True)
    p.add_argument("--output-dir", type=Path, required=True)
    p.add_argument("--aggregate-json", type=Path)
    args = p.parse_args()
    try:
        output = own.private_directory(args.output_dir)
        if args.aggregate_json:
            own.require(not args.aggregate_json.exists() and args.aggregate_json.parent.is_dir(),
                        "Aggregate output must be new with an existing parent")
        summary, private = compare_runs(args.left_run, args.right_run, args.left_summary_sha256, args.right_summary_sha256)
        output.mkdir(parents=True, exist_ok=False)
        own.save(output / "comparison.json", private)
        own.save(output / "summary.json", summary)
        if args.aggregate_json:
            own.save(args.aggregate_json, summary)
        print(json.dumps(summary, indent=2, sort_keys=True))
        return 0 if summary["exact_parity"] else 1
    except (ValueError, KeyError, FileNotFoundError) as exc:
        print(f"Comparison refused: {exc}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
