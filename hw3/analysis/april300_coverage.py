"""Candidate coverage and oracle over frozen inputs and a normalized truth document."""

from hw3.evaluation import checks
from hw3.evaluation.independent_eval import mean, ndcg10


def analyze_coverage(inputs, truth):
    """Return aggregate coverage and private per-user metrics in frozen user order.

    The Top50 oracle ranks relevant candidates first in the frozen pool order.
    Its nDCG uses the full eligible truth as the ideal denominator. The ceiling
    applies to rankings constrained to the same Top50.
    """
    checks.validate_inputs(inputs)
    relevant_by_user = checks.validate_truth(truth, inputs)
    per_user = {}
    for frozen in inputs["users"]:
        user = frozen["user_id"]
        relevant = relevant_by_user[user]
        candidates = frozen["candidate_ids"]
        positives = [asset for asset in candidates if asset in relevant]
        negatives = [asset for asset in candidates if asset not in relevant]
        oracle = (positives + negatives)[:10]
        per_user[user] = {
            "truth_count": len(relevant),
            "in_pool_positive_count": len(positives),
            "out_of_pool_positive_count": len(relevant) - len(positives),
            "top50_recall": len(positives) / len(relevant) if relevant else None,
            "oracle_top50_ndcg_at_10": ndcg10(oracle, relevant),
        }

    rows = list(per_user.values())
    nonempty = [row for row in rows if row["truth_count"]]
    relevant_pairs = sum(row["truth_count"] for row in rows)
    in_pool_pairs = sum(row["in_pool_positive_count"] for row in rows)
    summary = {
        "users": len(rows),
        "nonempty_truth_users": len(nonempty),
        "empty_truth_users": len(rows) - len(nonempty),
        "users_with_zero_in_pool_positives": sum(row["in_pool_positive_count"] == 0 for row in rows),
        "nonempty_truth_users_with_zero_in_pool_positives": sum(
            row["in_pool_positive_count"] == 0 for row in nonempty
        ),
        "eligible_relevant_user_asset_pairs": relevant_pairs,
        "in_top50_relevant_user_asset_pairs": in_pool_pairs,
        "outside_top50_relevant_user_asset_pairs": relevant_pairs - in_pool_pairs,
        "macro_top50_recall_nonempty_truth": mean([row["top50_recall"] for row in nonempty]),
        "micro_top50_recall": in_pool_pairs / relevant_pairs if relevant_pairs else None,
        "oracle_top50_ndcg_at_10_all_users": mean([row["oracle_top50_ndcg_at_10"] for row in rows]),
        "oracle_top50_ndcg_at_10_nonempty_truth": mean(
            [row["oracle_top50_ndcg_at_10"] for row in nonempty]
        ),
    }
    return summary, per_user
