"""Paired label-free metrics over validated saved attempts, with no data readers."""

from collections import Counter
from statistics import fmean, median

from hw3.evaluation import checks
from hw3.evaluation.paired_statistics import TRANSITIONS, exact_mcnemar


PARENT_ERROR_CATEGORIES = {
    "generation_hard_timeout",
    "interrupted_completion_unknown_no_retry",
    "worker_attempt_identity_mismatch",
    "worker_generation_error",
    "worker_process_lost",
}


def _arm_outcome(native, attempt, frozen):
    """Cross-check the native projection and recompute strict asset rankings."""
    arm = frozen["arms"][attempt["arm"]]
    result = native["result"]
    checks.require(
        type(native["attempt_number"]) is int and native["attempt_number"] == 1
        and native["repaired"] is False and native["identity"] == result["identity"]
        and native["mapping_sha256"] == attempt["mapping_sha256"]
        and native["settings_sha256"] == attempt["settings_sha256"]
        and result["raw_text"] == attempt["raw_text"],
        "Native attempt identity, source binding or projection differs",
    )
    parent_error = native["parent_error"]
    if parent_error:
        # Never report exception text, even as an aggregate category.
        reason = parent_error if parent_error in PARENT_ERROR_CATEGORIES else "other_parent_error"
    elif result.get("error"):
        reason = "worker_reported_error"
    else:
        reason = None
    finish, eos = result.get("finish_reason"), result.get("terminal_token_is_eos")
    truncation = None
    if reason:
        status = "error"
    elif finish == "stop" and eos is True:
        status = "returned"
    elif finish == "length" or (finish == "stop" and eos is False):
        status = "truncated"
        truncation = "length" if finish == "length" else "stop_without_eos"
    else:
        status, reason = "error", "unknown_native_completion"
    complete = status == "returned"
    checks.require(
        native["status"] == attempt["status"] == status and native["native_complete"] is complete,
        "Native completion/status disagrees with its saved evidence",
    )
    valid, invalid_category, aliases = checks.classify_raw(attempt, arm["aliases_by_position"])
    ranking = checks.inverse_valid(aliases, arm) if valid else list(frozen["control_asset_ids"])
    checks.require(
        native["raw_valid"] is valid and native["final_asset_ids"] == ranking
        and native["fallback"] == (None if valid else "deterministic_control"),
        "Native validity, ranking or Control fallback differs",
    )
    return {
        "raw_valid": valid,
        "raw_invalid_category": invalid_category,
        "native_status": status,
        "native_complete": complete,
        "native_error_reason": reason,
        "native_truncation_reason": truncation,
        "control_fallback": not valid,
        "top10_asset_ids": ranking,
    }


def _rank_metrics(a0, a1):
    rank_a0 = {asset: index for index, asset in enumerate(a0, 1)}
    rank_a1 = {asset: index for index, asset in enumerate(a1, 1)}
    movement = [
        {"asset_id": asset, "rank_a0": i, "rank_a1": rank_a1[asset], "delta_a1_minus_a0": rank_a1[asset] - i}
        for asset, i in rank_a0.items() if asset in rank_a1
    ]
    entered = [asset for asset in a1 if asset not in rank_a0]
    left = [asset for asset in a0 if asset not in rank_a1]
    same_positions = sum(x == y for x, y in zip(a0, a1))
    return {
        "overlap_count": len(movement),
        "asset_overlap_at_10": len(movement) / 10,
        "exact_order_agreement": a0 == a1,
        "top1_agreement": a0[0] == a1[0],
        "same_position_count": same_positions,
        "same_position_rate": same_positions / 10,
        "entering_count": len(entered),
        "leaving_count": len(left),
        "symmetric_difference_count": len(entered) + len(left),
        "entered_asset_ids": entered,
        "left_asset_ids": left,
        "shared_asset_rank_movement": movement,
        "mean_absolute_shared_rank_movement": (
            fmean(abs(item["delta_a1_minus_a0"]) for item in movement) if movement else None
        ),
    }


def _fraction(numerator, denominator):
    return numerator / denominator if denominator else None


def _histogram(values, support):
    counts = Counter(values)
    return {str(value): counts[value] for value in support}


def _rank_summary(rows, total_users):
    n = len(rows)
    exact = sum(row["exact_order_agreement"] for row in rows)
    top1 = sum(row["top1_agreement"] for row in rows)
    shifts = [asset["delta_a1_minus_a0"] for row in rows for asset in row["shared_asset_rank_movement"]]
    absolute_shifts = [abs(shift) for shift in shifts]
    user_displacements = [row["mean_absolute_shared_rank_movement"] for row in rows
                          if row["mean_absolute_shared_rank_movement"] is not None]
    histograms = {}
    for field in ("overlap_count", "same_position_count", "entering_count", "leaving_count"):
        histograms[f"{field}_distribution"] = _histogram((row[field] for row in rows), range(11))
    return {
        "users": n,
        "fraction_of_all_users": _fraction(n, total_users),
        "mean_asset_overlap_at_10": fmean(row["asset_overlap_at_10"] for row in rows) if n else None,
        "median_asset_overlap_at_10": median(row["asset_overlap_at_10"] for row in rows) if n else None,
        "exact_order_count": exact,
        "exact_order_rate": _fraction(exact, n),
        "top1_agreement_count": top1,
        "top1_agreement_rate": _fraction(top1, n),
        "mean_same_position_rate": fmean(row["same_position_rate"] for row in rows) if n else None,
        **histograms,
        "symmetric_difference_count_distribution": _histogram(
            (row["symmetric_difference_count"] for row in rows), range(0, 21, 2)
        ),
        "rank_movement": {
            "shared_assets": len(shifts),
            "users_with_shared_assets": len(user_displacements),
            "mean_absolute_positions": fmean(absolute_shifts) if shifts else None,
            "median_absolute_positions": median(absolute_shifts) if shifts else None,
            "mean_user_absolute_positions": fmean(user_displacements) if user_displacements else None,
            "signed_position_delta_distribution": _histogram(shifts, range(-9, 10)),
            "absolute_position_delta_distribution": _histogram(absolute_shifts, range(10)),
        },
    }


def _arm_summary(rows):
    valid = sum(row["raw_valid"] for row in rows)
    complete = sum(row["native_complete"] for row in rows)
    errors = Counter(row["native_error_reason"] for row in rows if row["native_error_reason"])
    truncations = Counter(row["native_truncation_reason"] for row in rows if row["native_truncation_reason"])
    categories = Counter(row["raw_invalid_category"] for row in rows if not row["raw_valid"])
    statuses = _histogram((row["native_status"] for row in rows), ("returned", "truncated", "error"))
    return {
        "raw_valid_count": valid,
        "raw_invalid_count": len(rows) - valid,
        "raw_valid_rate": _fraction(valid, len(rows)),
        "raw_invalid_rate": _fraction(len(rows) - valid, len(rows)),
        "native_complete_count": complete,
        "native_complete_rate": _fraction(complete, len(rows)),
        "native_status_counts": statuses,
        "native_error_reason_counts": dict(errors),
        "native_truncation_reason_counts": dict(truncations),
        "timeout_count": errors["generation_hard_timeout"],
        "unknown_completion_count": errors["unknown_native_completion"] + errors["interrupted_completion_unknown_no_retry"],
        "control_fallback_count": sum(row["control_fallback"] for row in rows),
        "raw_invalid_categories": dict(categories),
        "strict_json_invalid_categories": {
            key: count for key, count in categories.items() if key not in {"error", "missing"}
        },
    }


def analyze(inputs, normalized, native):
    """Return aggregate and private per-user results in frozen input order."""
    checks.validate_inputs(inputs)
    attempts = checks.validate_attempts(normalized, inputs)
    checks.fields(native, ("schema", "contract_sha256", "records"), "native attempt envelope")
    checks.require(native["schema"] == "hw3-native-attempts-v1" and type(native["records"]) is list,
                   "Unsupported native attempt envelope")
    checks.checksum(native["contract_sha256"])
    users = inputs["users"]
    routes = [(row["user_id"], arm) for row in users for arm in checks.ARMS]
    for records in (normalized["records"], native["records"]):
        checks.require([(row["user_id"], row["arm"]) for row in records] == routes,
                       "Saved attempts differ from frozen user-arm order")
    native_rows = dict(zip(routes, native["records"]))
    transitions = dict.fromkeys(TRANSITIONS, 0)
    private = []
    for row in users:
        uid = row["user_id"]
        outcomes = {arm: _arm_outcome(native_rows[uid, arm], attempts[uid, arm], row) for arm in checks.ARMS}
        a0, a1 = (outcomes[arm] for arm in checks.ARMS)
        transition = "_".join("valid" if outcome["raw_valid"] else "invalid" for outcome in (a0, a1))
        transitions[transition] += 1
        both = transition == "valid_valid"
        comparisons = _rank_metrics(a0["top10_asset_ids"], a1["top10_asset_ids"])
        private.append({
            "user_id": uid, "arms": outcomes, "both_raw_valid": both,
            "ranking": comparisons if both else None, "fallback_inclusive_ranking": comparisons,
        })
    mcnemar = exact_mcnemar(transitions)
    return ({
        "validity": {
            "users": len(users),
            "by_arm": {arm: _arm_summary([row["arms"][arm] for row in private]) for arm in checks.ARMS},
            "transitions_a0_to_a1": transitions,
            "a1_minus_a0_raw_invalidity_rate": mcnemar["invalidity_difference_a1_minus_a0"],
            "exact_mcnemar": mcnemar,
        },
        "both_raw_valid_ranking": _rank_summary([row["ranking"] for row in private if row["both_raw_valid"]],
                                               len(users)),
        "fallback_inclusive_ranking_descriptive": _rank_summary(
            [row["fallback_inclusive_ranking"] for row in private], len(users)
        ),
    }, {"users": private})
