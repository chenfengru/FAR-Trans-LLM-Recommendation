"""Run pinned PR #16, PR #15 audit, and independent builder in one fresh process.

Example: PYTHONHASHSEED=0 python -B individual/xiayuqi/hw3/validate_builders.py
  --reference-root ... --audit-root ... --data-dir ...
  --selected-lists ... --selected-lists-sha256 ... --output-dir outputs/new-run
No output may overwrite a prior run. Raw artifacts and per-user hashes stay private.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import platform
import subprocess
import sys

import independent_builder as own

PINS = {"reference": "ef63dd5e9a5d11fba93cc163f8a7cde9ebbde03e",
        "audit": "dbc45b0e1fac22927114b8aee1d98ba265c21772"}


def revision(root):
    cmd = ["git", "-c", f"safe.directory={root.as_posix()}", "-C", str(root)]
    subprocess.run(cmd + ["diff", "--exit-code", "HEAD", "--"], check=True, capture_output=True)
    return subprocess.check_output(cmd + ["rev-parse", "HEAD"], text=True).strip()


def run(args):
    own.require(os.environ.get("PYTHONHASHSEED") == "0", "Launch fresh PYTHONHASHSEED=0 interpreter")
    output = own.private_directory(args.output_dir)
    roots = {"reference": args.reference_root.resolve(), "audit": args.audit_root.resolve()}
    for key, root in roots.items():
        own.require(revision(root) == PINS[key], f"Unpinned {key} checkout")
    content = args.selected_lists.read_bytes()
    own.require(own.sha(content) == args.selected_lists_sha256, "Pinned user-list checksum differs")
    selected = json.loads(content)
    teacher = own.load_module(own.ROOT / "third_party/teacher_far_trans/starter.py", "independent_teacher")
    audit = own.load_module(roots["audit"] / "shared/data_processing/audit_session3_expansion.py", "pinned_pr15")
    sys.path.insert(0, str(roots["reference"]))
    from hw3.manifest import build as reference
    own.require(Path(reference.__file__).resolve() == roots["reference"] / "hw3/manifest/build.py", "Wrong builder import")
    source_files = [roots["reference"] / "hw3/manifest/build.py",
                    roots["audit"] / "shared/data_processing/audit_session3_expansion.py",
                    own.ROOT / "third_party/teacher_far_trans/starter.py"]
    source_files += [roots["reference"] / "hw2/_yuqi_interfaces.py"]
    source_files += [roots["reference"] / "individual/xiayuqi/hw2" / n for n in (
        "audit_coverage.py", "feature_manifest.py", "feature_prompt.py", "feature_interface_v2.py")]
    source_files += [own.ROOT / "individual/xiayuqi/hw3" / n for n in (
        "independent_builder.py", "validate_builders.py", "compare_environments.py", "diagnose_summation.py")]
    source_hashes = {("reference/" + str(p.relative_to(roots["reference"])).replace("\\", "/"))
                     if p.is_relative_to(roots["reference"]) else
                     ("audit/" + str(p.relative_to(roots["audit"])).replace("\\", "/"))
                     if p.is_relative_to(roots["audit"]) else p.relative_to(own.ROOT).as_posix():
                     own.sha(p.read_bytes()) for p in source_files}
    own.require(own.sha(Path(teacher.__file__).read_bytes()) ==
                own.sha((roots["reference"] / "third_party/teacher_far_trans/starter.py").read_bytes()),
                "Teacher source bytes differ")
    output.mkdir(parents=True, exist_ok=False)
    summary = {"environment": {"python": platform.python_version(), "sys_version": sys.version,
                               "implementation": platform.python_implementation(), "platform": platform.platform(),
                               "machine": platform.machine(), "pythonhashseed": os.environ["PYTHONHASHSEED"],
                               "hash_algorithm": sys.hash_info.algorithm,
                               "sum_cancellation_probe": sum([1e16, 1.0, -1e16])},
               "pins": PINS, "selected_list_file_sha256": own.sha(content),
               "source_code_sha256": source_hashes, "windows": {}}
    excluded = set()
    for name, cutoff, end, n, selection_name in (
            ("march", "2021-03-01", "2021-04-01", 100, "march_dev100"),
            ("april", "2021-04-01", "2021-05-01", 300, "april_holdout300")):
        users = selected[selection_name]["users"]
        bundle = own.build(args.data_dir, cutoff, end, n, teacher, excluded=excluded, expected_users=users)
        baseline = reference.build_window(args.data_dir, cutoff, end, n, excluded=excluded)
        own.require(baseline["protocol"]["users"] == users, "PR16 differs from pinned selected list")
        reference.save_window(baseline, output / f"reference-{name}")
        state = audit.historical(args.data_dir, cutoff)
        assets, profiles, buys, _ = own.history(args.data_dir, cutoff)
        own.require(assets == state["assets"] and profiles == state["profiles"] and buys == state["history"],
                    "Historical eligibility/data disagree with PR15")
        audit_users = audit.select(state["eligible"], n, excluded=excluded)
        own.require(audit_users == users, "PR15 selection differs")
        _, pools = audit.describe(state, users)
        own.require(pools == {r["user_id"]: r["candidate_ids"] for r in bundle["manifest"]["users"]},
                    "PR15 ordered pools differ within the same runtime")
        parity, differences = own.compare(bundle, baseline)
        own.save(output / f"independent-{name}.json", bundle)
        own.save(output / f"fingerprints-{name}.json", own.fingerprints(bundle))
        own.save(output / f"reference-fingerprints-{name}.json", own.fingerprints(baseline))
        own.save(output / f"differences-{name}.json", differences)
        own.require(parity["same_order"] == n and parity["same_serialized_features"] == n,
                    "Independent/PR16 mismatch; see private differences in output directory")
        summary["windows"][name] = {"parity": parity, "cohort_hashes": own.fingerprints(bundle)["cohort"],
                                    "independent_bundle_sha256": own.sha((output / f"independent-{name}.json").read_bytes()),
                                    "source_sha256": bundle["protocol"]["source_sha256"],
                                    "pr15_historical_selection_and_pools_equal": True,
                                    "pr16_feature_payload_digests": baseline["payload_digests"]}
        if name == "march":
            excluded = set(users)
    own.save(output / "summary.json", summary)
    print(json.dumps(summary, indent=2, sort_keys=True))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("reference-root", "audit-root", "data-dir", "selected-lists", "output-dir"):
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument("--selected-lists-sha256", required=True)
    run(p.parse_args())


if __name__ == "__main__":
    main()
