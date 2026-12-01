"""Pure native-Executor outcome -> PR #37 normalized saved-attempt projection.

This module NEVER runs a model, reads an official bundle, reads outcomes/truth,
writes files, chooses a Final policy, or authorizes execution. Inputs are
already-recorded, private Executor results. The resulting raw_text is PRIVATE.
Only an explicitly provided, previously agreed policy can project real records.
"""
import json

from hw2.inference.output_validation import parse_ranking

POLICY_SCHEMA = "fkn-final-acceptance-policy-v1"
POLICY_KEYS = {
    "schema", "status", "confirmation_reference", "method_label",
    "require_eos", "invalid_returned", "incomplete_returned",
    "operational_failure", "recovery",
}
SERVED = {"control_top10", "unserved"}
RECORD_KEYS = {
    "user_id", "attempt_id", "mapping_sha256", "status", "raw_text",
    "finish_reason", "eos_observed", "native_complete", "strict_raw_valid",
    "method_accepted", "operational_failure", "fallback_used",
    "termination_confirmed", "repaired", "retry_count", "error",
    "final_asset_ids",
}


def check_declared_policy(policy, *, synthetic_only=False):
    """Validate explicit policy fields; confirmation reference needs human review."""
    if type(policy) is not dict or set(policy) != POLICY_KEYS:
        raise ValueError("Missing/unknown explicitly declared policy fields")
    if policy["schema"] != POLICY_SCHEMA:
        raise ValueError("Unsupported policy schema")
    if policy["status"] != "jointly_confirmed":
        if not (synthetic_only is True and policy["status"] == "synthetic_test_only"):
            raise ValueError("Final policy is not jointly confirmed")
    for field in ("confirmation_reference", "method_label"):
        if type(policy[field]) is not str or not policy[field].strip():
            raise ValueError("Missing declared policy identity")
    if type(policy["require_eos"]) is not bool:
        raise ValueError("EOS serving rule must be explicit")
    if any(policy[k] not in SERVED for k in
           ("invalid_returned", "incomplete_returned", "operational_failure")):
        raise ValueError("Serving rule unsupported or pending")
    if policy["recovery"] != "single_attempt_no_retry":
        raise ValueError("Unapproved recovery strategy")
    return policy


def normalize_attempt(prepared, outcome, policy, attempt_id, *, synthetic_only=False):
    """Normalize an already-finished Executor.run result without generating.

    The official candidate IDs and raw model text must be kept on local private
    storage. status='returned' requires confirmed exit/identity, a full raw text,
    and actual explicit native finish_reason/EOS observations.
    Missing native evidence is an operational error, NEVER a served JSON result.
    """
    check_declared_policy(policy, synthetic_only=synthetic_only)
    if (type(attempt_id) is not str or not attempt_id.strip()
            or type(prepared) is not dict
            or type(prepared.get("user_id")) is not str
            or type(prepared.get("mapping_sha256")) is not str
            or len(prepared["mapping_sha256"]) != 64):
        raise ValueError("Unverified mapping/attempt identity")
    if (type(outcome) is not dict or type(outcome.get("state")) is not dict
            or outcome.get("status") not in
                ("completed", "error", "timeout", "interrupted")
            or type(outcome.get("termination_confirmed")) is not bool):
        raise ValueError("Unknown Executor outcome schema")
    ids, aliases, inverse, control = (
        prepared.get("candidate_ids"), prepared.get("aliases"),
        prepared.get("inverse"), prepared.get("control_top10"),
    )
    if (type(ids) not in (tuple, list) or len(ids) != 50
            or len(set(ids)) != 50 or type(aliases) not in (tuple, list)
            or tuple(aliases) != tuple(f"C{i:02d}" for i in range(1, 51))
            or type(inverse) is not dict
            or tuple(inverse.get(a) for a in aliases) != tuple(ids)
            or type(control) not in (tuple, list)
            or len(control) != 10 or len(set(control)) != 10
            or not set(control).issubset(ids)):
        raise ValueError("Prepared mapping/Control contract differs")
    state = outcome["state"]
    raw = state.get("raw")
    if raw is not None and type(raw) is not str:
        raise ValueError("Native raw text must be a string or None")
    finish = state.get("finish_reason")
    eos = state.get("eos_observed")
    # Don't assign a fake EOS/finish reason to incomplete/errored runs.
    if finish not in (None, "stop", "length"):
        raise ValueError("Unknown native finish reason")
    if eos is not None and type(eos) is not bool:
        raise ValueError("Unknown native EOS observation")
    native = (finish == "stop" and eos is True) if (
        finish is not None and eos is not None) else None
    full_return = (
        outcome["status"] == "completed"
        and outcome["termination_confirmed"] is True
        and outcome.get("exitcode") == 0
        and state.get("identity") == attempt_id
        and state.get("phase") == "finished"
        and raw is not None
        and native is not None
        and state.get("complete") is native
    )
    if full_return:
        status = "returned"
        error = None
    else:
        status = outcome["status"] if outcome["status"] in (
            "timeout", "interrupted") else "error"
        error = (
            "worker_evidence_or_execution_unconfirmed" if outcome["status"] == "completed"
            else "worker_" + outcome["status"] + "_without_accepted_return"
        )
    operational = status != "returned"
    raw_valid = None
    aliases_parsed = None
    if raw is not None:
        try:
            aliases_parsed = parse_ranking(raw, aliases)
            raw_valid = True
        except ValueError:
            raw_valid = False
    accepted = (not operational and raw_valid is True
                and (policy["require_eos"] is False or native is True))
    if accepted:
        final = [inverse[a] for a in aliases_parsed]
        fallback = False
    else:
        serving = (policy["operational_failure"] if operational
                   else policy["invalid_returned"] if raw_valid is not True
                   else policy["incomplete_returned"])
        fallback = serving == "control_top10"
        # Never serve results when worker termination is not confirmed.
        if fallback and outcome["termination_confirmed"] is not True:
            fallback = False
        final = list(control) if fallback else None
    if final is not None:
        parse_ranking(json.dumps(final), ids)
    result = {
        "user_id": prepared["user_id"],
        "attempt_id": attempt_id,
        "mapping_sha256": prepared["mapping_sha256"],
        "status": status, "raw_text": raw,
        "finish_reason": finish, "eos_observed": eos,
        "native_complete": native,
        "strict_raw_valid": raw_valid if not operational else None,
        "method_accepted": bool(accepted),
        "operational_failure": bool(operational),
        "fallback_used": bool(fallback),
        "termination_confirmed": outcome["termination_confirmed"],
        "repaired": False, "retry_count": 0,
        "error": error,
        "final_asset_ids": final,
    }
    if set(result) != RECORD_KEYS:
        raise AssertionError("PR #37 normalized record schema changed")
    return result
