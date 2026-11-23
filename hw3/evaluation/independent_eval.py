"""Evaluate normalized saved A0/A1 outputs. No native log/CSV/model readers.

The adapter contract is evaluator-owned and provisional, not a claimed native
runner schema. Real scoring is for a later approved sealed handoff. Development
here is synthetic only. Both private outputs are written under a new ignored run.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
import math
import os
from pathlib import Path
import platform
import subprocess

from hw3.evaluation import checks as c
from hw3.evaluation import paired_statistics as stats

ROOT = Path(__file__).resolve().parents[2]
OUTPUTS = ("summary.json", "per_user.json")


def ndcg10(ranking, truth):
    """Binary purchase nDCG; ideal includes eligible truth outside the Top-50."""
    c.ids(ranking, 10)
    if not truth:
        return 0.0
    gain = math.fsum(1 / math.log2(i + 2) for i, asset in enumerate(ranking[:10]) if asset in truth)
    ideal = math.fsum(1 / math.log2(i + 2) for i in range(min(10, len(truth))))
    return gain / ideal


def mean(values):
    return math.fsum(values) / len(values) if values else None


def paired_description(differences):
    """User-paired descriptive statistics only; no inferential-method claim."""
    return {"n": len(differences), "mean_difference": mean(differences),
            "positive": sum(v > 0 for v in differences),
            "negative": sum(v < 0 for v in differences), "zero": sum(v == 0 for v in differences)}


def evaluate(inputs, attempts, truth_document, *, bootstrap_seed=stats.BOOTSTRAP_SEED,
             bootstrap_resamples=stats.BOOTSTRAP_RESAMPLES):
    stats.bootstrap_parameters(bootstrap_seed, bootstrap_resamples)
    c.validate_inputs(inputs)
    paired = c.validate_attempts(attempts, inputs)
    truth = c.validate_truth(truth_document, inputs)
    per_user = []
    transitions = Counter(valid_valid=0, valid_invalid=0, invalid_valid=0, invalid_invalid=0)
    for frozen in inputs["users"]:
        user = frozen["user_id"]
        entry = {"user_id": user, "truth_count": len(truth[user]), "arms": {}}
        for arm_name in c.ARMS:
            arm = frozen["arms"][arm_name]
            valid, reason, aliases = c.classify_raw(paired[user, arm_name], arm["aliases_by_position"])
            if valid:
                assets = c.inverse_valid(aliases, arm)
                source = "raw_valid_inverse_mapped"
            else:
                # Already in asset space, even if strings happen to look like aliases.
                assets = list(frozen["control_asset_ids"])
                source = "control_fallback_asset_ids"
            entry["arms"][arm_name] = {"raw_valid": valid, "invalid_category": reason,
                                       "normalized_status": paired[user, arm_name]["status"],
                                       "ranking_source": source, "asset_ids": assets,
                                       "ndcg_at_10": ndcg10(assets, truth[user])}
        a0, a1 = (entry["arms"][a] for a in c.ARMS)
        key = "_".join("valid" if arm["raw_valid"] else "invalid" for arm in (a0, a1))
        transitions[key] += 1
        both = a0["raw_valid"] and a1["raw_valid"]
        entry["overlap_at_10"] = len(set(a0["asset_ids"]) & set(a1["asset_ids"])) / 10 if both else None
        entry["exact_order_agreement"] = int(a0["asset_ids"] == a1["asset_ids"]) if both else None
        entry["invalidity_difference_a1_minus_a0"] = int(not a1["raw_valid"]) - int(not a0["raw_valid"])
        entry["ndcg_difference_a1_minus_a0"] = a1["ndcg_at_10"] - a0["ndcg_at_10"]
        per_user.append(entry)
    n = len(per_user)
    nonempty = [r for r in per_user if r["truth_count"]]
    both_valid = [r for r in per_user if r["overlap_at_10"] is not None]
    arm_metrics = {}
    for arm_name in c.ARMS:
        invalid = [r["arms"][arm_name] for r in per_user if not r["arms"][arm_name]["raw_valid"]]
        categories = Counter(r["invalid_category"] for r in invalid)
        arm_metrics[arm_name] = {
            "users": n, "raw_valid_count": n - len(invalid), "raw_invalid_count": len(invalid),
            "raw_invalid_rate": len(invalid) / n if n else None, "invalid_categories": dict(sorted(categories.items())),
            "control_fallback_count": len(invalid),
            "ndcg_at_10_all_users": mean([r["arms"][arm_name]["ndcg_at_10"] for r in per_user]),
            "nonempty_truth_users": len(nonempty), "empty_truth_users": n - len(nonempty),
            "ndcg_at_10_nonempty": mean([r["arms"][arm_name]["ndcg_at_10"] for r in nonempty])}
    summary = {
        "schema": "hw3-independent-evaluation-summary-v2", "users": n,
        "scope": "normalized_saved_outputs_not_native_log_attestation",
        "difference_direction": "A1-A0", "statistical_unit": "user",
        "arms": arm_metrics, "validity_transitions_a0_to_a1": dict(transitions),
        "both_raw_valid": {"users": len(both_valid), "fraction_of_all_users": len(both_valid) / n if n else None,
                           "mean_overlap_at_10": mean([r["overlap_at_10"] for r in both_valid]),
                           "exact_order_agreement_rate": mean([r["exact_order_agreement"] for r in both_valid])},
        "paired_descriptive": {
            "invalidity": paired_description([r["invalidity_difference_a1_minus_a0"] for r in per_user]),
            "ndcg_all_users": paired_description([r["ndcg_difference_a1_minus_a0"] for r in per_user]),
            "ndcg_nonempty": paired_description([r["ndcg_difference_a1_minus_a0"] for r in nonempty])},
        "inferential_statistics": {
            "status": "implemented_proposal_not_frozen", "plan_version": stats.PLAN_VERSION,
            "statistical_unit": "user", "difference_direction": "A1-A0",
            "window": {key: inputs["protocol"][key] for key in ("cutoff", "end_exclusive")},
            "methods": ["two_sided_exact_mcnemar", "paired_user_percentile_bootstrap"],
            "endpoint_roles_for_review": {"raw_invalidity": "proposed_research_primary",
                                          "ndcg_all_users": "course_primary_metric_secondary_exploratory_inference",
                                          "ndcg_nonempty": "exploratory_conditional_inference"},
            "multiplicity_adjustment": "not_implemented_additional_endpoint_tests_exploratory",
            "raw_invalidity": stats.exact_mcnemar(dict(transitions)),
            "ndcg_bootstrap": {label: stats.paired_bootstrap(
                [r["arms"]["A0"]["ndcg_at_10"] for r in population],
                [r["arms"]["A1"]["ndcg_at_10"] for r in population],
                seed=bootstrap_seed, resamples=bootstrap_resamples)
                for label, population in (("all_users", per_user), ("nonempty_truth", nonempty))}},
        "evaluator_runtime": {"python": platform.python_version(), "implementation": platform.python_implementation()},
        "evaluator_source_sha256": {"checks.py": c.sha(Path(c.__file__).read_bytes()),
                                     "paired_statistics.py": c.sha(Path(stats.__file__).read_bytes()),
                                     "independent_eval.py": c.sha(Path(__file__).read_bytes())},
        "input_digests": {"normalized_inputs_sha256": c.sha(c.canonical(inputs)),
                          "normalized_attempts_sha256": c.sha(c.canonical(attempts)),
                          "normalized_truth_sha256": c.sha(c.canonical(truth_document))}}
    return summary, per_user


def private_destination(directory, *, root=ROOT):
    """This evaluator requires ignored in-repository runs; external paths rejected.

    This is narrower than PR #16's intentional explicit-external allowance.
    Check every concrete output and tracked ancestors, including through links.
    """
    root = Path(root).resolve()
    selected = Path(directory).absolute()
    actual = selected.resolve()
    c.require(actual.is_relative_to(root), "Private output must be inside this worktree")
    c.require(not os.path.lexists(selected), "Refusing existing output directory")
    git = ["git", "-c", f"safe.directory={root.as_posix()}", "-C", str(root)]
    try:
        result = subprocess.run(git + ["ls-files", "--cached", "-z"], check=True, capture_output=True)
        tracked = result.stdout.decode("utf-8").split("\0")
        normalize = str.casefold if os.name == "nt" else (lambda x: x)
        tracked = {normalize(v) for v in tracked if v}
        for name in OUTPUTS:
            relative = (actual / name).relative_to(root).as_posix()
            parts = relative.split("/")
            c.require(not any(normalize("/".join(parts[:i])) in tracked for i in range(1, len(parts) + 1)),
                      "Private output target or ancestor is tracked")
            check = subprocess.run(git + ["check-ignore", "--no-index", "-q", "--", relative], capture_output=True)
            c.require(check.returncode == 0, "Private output is not verifiably Git-ignored")
    except (subprocess.CalledProcessError, OSError, UnicodeError):
        raise c.InputError("Cannot verify private output Git policy") from None
    return actual


def save_result(directory, summary, per_user, *, root=ROOT):
    target = private_destination(directory, root=root)
    # Serialize before creating a directory; never partially overwrite a prior run.
    payloads = {"summary.json": c.canonical(summary), "per_user.json": c.canonical(per_user)}
    target.mkdir(parents=True, exist_ok=False)
    for name, content in payloads.items():
        with (target / name).open("xb") as stream:
            stream.write(content)


def read_pinned(path, expected):
    c.checksum(expected)
    content = Path(path).read_bytes()
    c.require(c.sha(content) == expected, "Input file SHA-256 mismatch")
    try:
        return c.loads(content)
    except (ValueError, UnicodeError):
        raise c.InputError("Invalid normalized input JSON") from None


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("inputs", "attempts", "truth"):
        p.add_argument("--" + name, type=Path, required=True)
        p.add_argument("--" + name + "-sha256", required=True)
    p.add_argument("--output-dir", type=Path, required=True)
    p.add_argument("--bootstrap-seed", type=int, default=stats.BOOTSTRAP_SEED,
                   help="Proposed paired bootstrap seed (distinct from selection/alias/interpreter seeds)")
    p.add_argument("--bootstrap-resamples", type=int, default=stats.BOOTSTRAP_RESAMPLES,
                   help="Proposed resample count; record and agree before real outcome inspection")
    args = p.parse_args(argv)
    try:
        stats.bootstrap_parameters(args.bootstrap_seed, args.bootstrap_resamples)
        private_destination(args.output_dir)  # before any input is read
        inputs = read_pinned(args.inputs, args.inputs_sha256)
        attempts = read_pinned(args.attempts, args.attempts_sha256)
        truth = read_pinned(args.truth, args.truth_sha256)
        summary, per_user = evaluate(inputs, attempts, truth, bootstrap_seed=args.bootstrap_seed,
                                     bootstrap_resamples=args.bootstrap_resamples)
        summary["file_sha256"] = {name: getattr(args, name + "_sha256") for name in ("inputs", "attempts", "truth")}
        save_result(args.output_dir, summary, per_user)
        print(json.dumps(summary, indent=2, sort_keys=True, allow_nan=False))
    except (ValueError, OSError, RecursionError):
        # Do not echo paths, raw outputs, truth, IDs or parser excerpts to stdout.
        p.exit(2, "Evaluation refused: invalid/inconsistent inputs or private output destination.\n")


if __name__ == "__main__":
    main()
