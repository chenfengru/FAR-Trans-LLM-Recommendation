"""Validate the reviewed April300 packet and live approval references before launch."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys


PROTOCOL_COMMIT = "2537e81d2939c26d49d4e39e110c228badd2dd0f"
PROTOCOL_SHA = "e7fc91710a4fb889490847b9573927492a43ac274fa1b12f1b914a81f0bd132f"
SCOPE = "historical_april300_only"
REPO = "chenfengru/FAR-Trans-LLM-Recommendation"
PR = f"https://github.com/{REPO}/pull/24"
ISSUE_API = f"https://api.github.com/repos/{REPO}/issues/24"
COMMENT_URL = re.compile(re.escape(PR) + r"#issuecomment-([1-9][0-9]{0,19})")
GUIDANCE = f"{PR}#issuecomment-7085925184"
CHEN_PROVENANCE = f"{PR}#issuecomment-7085956834"
PROVENANCE = "aggregate_only_limitation_explicitly_accepted"
AUTHORIZE = "APRIL300_600_CORE_CALLS_APPROVED"
AMENDMENT_FILES = {
    "docs/april300-authorization-amendment.md",
    "docs/april300-authorization-policy.json",
    "docs/april300-authorization-record.template.json",
    "hw3/authorization/april300.py",
    "hw3/authorization/launch-april300.sh",
    "hw3/tests/test_april300_authorization.py",
    "hw3/tests/test_april300_synthetic_truth.py",
}
AUTHOR_IDS = {"chenfengru": 232742402, "Uuu-7": 235731619}
ROLE_DECISIONS = {
    "team_scope_reference": (
        "chenfengru", "team-scope",
        "historical_scope_confirmed_no_course_approval_required_amendment_accepted",
    ),
    "yuqi_decision_reference": (
        "Uuu-7", "yuqi-review",
        "evaluator_semantics_accepted_aggregate_only_provenance_accepted",
    ),
    "execution_authorization_reference": ("chenfengru", "execution", AUTHORIZE),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha_file(path):
    checksum = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            checksum.update(chunk)
    return checksum.hexdigest()


def unique_object(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "Duplicate JSON key")
    return result


def read_json(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique_object)


def verify_policy(policy, root):
    require(policy["schema"] == "april300-authorization-policy-v1"
            and policy["scope"] == SCOPE and policy["protocol_commit"] == PROTOCOL_COMMIT
            and policy["protocol_spec_sha256"] == PROTOCOL_SHA
            and policy["planned_calls"] == 600 and policy["provenance_decision"] == PROVENANCE
            and policy["guidance"]["reference"] == GUIDANCE
            and policy["guidance"]["basis"] == "user_reported_instructor_guidance"
            and policy["chen_provenance"]["reference"] == CHEN_PROVENANCE
            and policy["strict_windows_comparator_passed"] is False,
            "Policy scope or original pins differ")
    for path in ("hw3/authorization/april300.py", "hw3/authorization/launch-april300.sh"):
        require(sha_file(root / path) == policy["amendment_files_sha256"][path],
                "Amendment code differs from reviewed policy")


def get_comment(comment_id):
    # This is the only network use. The subsequent inference process is offline.
    command = ["gh", "api", "--hostname", "github.com", "--method", "GET",
               f"repos/{REPO}/issues/comments/{comment_id}"]
    env = dict(os.environ, GH_PROMPT_DISABLED="1", GH_NO_UPDATE_NOTIFIER="1")
    try:
        output = subprocess.check_output(command, env=env, stderr=subprocess.DEVNULL, timeout=15)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError("Could not verify a PR #24 approval reference") from exc
    return json.loads(output, object_pairs_hook=unique_object)


def verified_comment(reference, author, fetch):
    pattern_match = COMMENT_URL.fullmatch(reference) if isinstance(reference, str) else None
    require(pattern_match, "Missing or invalid PR #24 comment reference")
    comment_id = pattern_match.group(1)
    result = fetch(comment_id)
    user = result.get("user", {})
    require(str(result.get("id")) == comment_id and result.get("html_url") == reference
            and result.get("issue_url") == ISSUE_API and user.get("login") == author
            and user.get("id") == AUTHOR_IDS[author] and isinstance(result.get("body"), str),
            "PR #24 comment identity or author did not verify")
    return result["body"], result.get("created_at"), result.get("updated_at")


def statement(role, decision, policy_sha):
    return (f"APRIL300-RECEIPT-V1 | {role} | {SCOPE} | {decision} | "
            f"protocol={PROTOCOL_SHA} | policy={policy_sha} | calls=600")


def verify_authorization(record, policy, policy_sha, fetch=get_comment):
    required = {"schema", "scope", "protocol_spec_sha256", "authorization_policy_sha256",
                "planned_calls", "authorization", "guidance_reference", "chen_provenance_reference",
                "provenance_decision", *ROLE_DECISIONS}
    require(set(record) == required and record["schema"] == "april300-authorization-record-v1",
            "Authorization record has missing or unexpected fields")
    require(record["scope"] == SCOPE and record["protocol_spec_sha256"] == PROTOCOL_SHA
            and record["authorization_policy_sha256"] == policy_sha
            and type(record["planned_calls"]) is int and record["planned_calls"] == 600
            and record["authorization"] == AUTHORIZE and record["provenance_decision"] == PROVENANCE,
            "Scope, call count, approved hashes or explicit authorization differ")
    references = [record[k] for k in ("guidance_reference", "chen_provenance_reference", *ROLE_DECISIONS)]
    require(all(isinstance(ref, str) and COMMENT_URL.fullmatch(ref) for ref in references)
            and len(set(references)) == len(references), "Require distinct PR #24 approval references")
    for record_key, policy_key in (("guidance_reference", "guidance"),
                                   ("chen_provenance_reference", "chen_provenance")):
        pin = policy[policy_key]
        require(record[record_key] == pin["reference"], "Recorded guidance or Chen provenance reference differs")
        body, _, _ = verified_comment(pin["reference"], "chenfengru", fetch)
        require(hashlib.sha256(body.encode()).hexdigest() == pin["body_sha256"],
                "Recorded guidance or Chen provenance text differs")
    timestamps = {}
    for field, (author, role, decision) in ROLE_DECISIONS.items():
        body, created, updated = verified_comment(record[field], author, fetch)
        require(body.strip() == statement(role, decision, policy_sha),
                f"Explicit {role} decision for this policy was not found")
        require(isinstance(created, str) and isinstance(updated, str), "Decision timestamp is missing")
        timestamps[role] = (created, updated)
    execution_created, _ = timestamps["execution"]
    require(all(execution_created > timestamps[role][1] for role in ("team-scope", "yuqi-review")),
            "Execution authorization must follow the current team and Yuqi decisions")


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()


def verify_packet(root, packet, model, protocol):
    for path, checksum in protocol["private_preflight_artifacts_sha256"].items():
        require(sha_file(packet / path) == checksum, f"Original private packet hash differs for {path}")
    for path, checksum in protocol["native_sources_sha256"].items():
        require(sha_file(root / path) == checksum, f"Native source hash differs for {path}")
    inventory = protocol["inference"]["model_inventory"]
    require(model.name == inventory["revision"] and model.is_dir(), "Model snapshot revision differs")
    cache = model / ".cache"
    actual = {p.name for p in model.iterdir()}
    if cache.is_dir() and not cache.is_symlink():
        actual.remove(".cache")
    require(actual == inventory["files"].keys(), "Model inventory differs")
    for filename, expected in inventory["files"].items():
        path = model / filename
        require(not path.is_symlink() and path.is_file() and path.stat().st_size == expected["bytes"]
                and sha_file(path) == expected["sha256"], f"Model file differs for {filename}")


def verify_paths(root, record, run):
    output_root = root / "outputs"
    require(output_root.resolve() == output_root and record.parent.resolve() == record.parent
            and record.parent.parent == output_root and record.name == "authorization.json"
            and record.is_file() and not record.is_symlink(),
            "Use authorization.json in a direct private outputs subdirectory")
    require(run == record.parent / "run" and not os.path.lexists(run), "Use a fresh private run directory")
    for path in (record.parent, record):
        info = path.stat()
        require(info.st_uid == os.getuid() and stat.S_IMODE(info.st_mode) & 0o077 == 0,
                "Authorization directory and record must be private and owned")
    for path in (record, run / "run.json"):
        try:
            git(root, "check-ignore", "--", str(path))
        except subprocess.SubprocessError as exc:
            raise ValueError("Authorization and run paths must be Git-ignored") from exc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("root", "packet", "model", "record", "run"):
        parser.add_argument("--" + option, type=Path, required=True)
    args = parser.parse_args()
    try:
        root = args.root.resolve()
        require(sys.version_info[:3] == (3, 12, 12) and not sys.flags.optimize,
                "Use the pinned unoptimized Python 3.12.12")
        require(not git(root, "status", "--porcelain"), "Use a clean reviewed worktree")
        spec = root / "docs/april300-protocol-freeze.json"
        require(sha_file(spec) == PROTOCOL_SHA, "Original April specification hash differs")
        policy_path = root / "docs/april300-authorization-policy.json"
        policy = read_json(policy_path)
        verify_policy(policy, root)
        git(root, "merge-base", "--is-ancestor", PROTOCOL_COMMIT, "HEAD")
        changes = git(root, "diff", "--no-renames", "--name-status", PROTOCOL_COMMIT, "HEAD").splitlines()
        require(set(changes) == {f"A\t{path}" for path in AMENDMENT_FILES},
                "Worktree changes must be confined to the reviewed amendment files")
        verify_paths(root, args.record, args.run)
        verify_authorization(read_json(args.record), policy, sha_file(policy_path))
        verify_packet(root, args.packet, args.model, read_json(spec))
    except (KeyError, TypeError, ValueError, OSError, subprocess.SubprocessError) as exc:
        parser.exit(2, f"April300 authorization denied: {exc}\n")
    print("April300 authorization checks passed.")


if __name__ == "__main__":
    main()
