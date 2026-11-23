"""Reuse Starter baseline semantics on frozen inputs and pre-cutoff context."""

from pathlib import Path

from hw3.evaluation import checks
from individual.xiayuqi.hw2.audit_coverage import historical_inputs
from third_party.teacher_far_trans import starter


STARTER_METHODS = ("popularity", "cbf", "latest_buy", "latest_buy_or_sell")
BASELINE_METHODS = tuple(f"starter_{method}_{scope}"
                         for scope in ("unrestricted", "top50") for method in STARTER_METHODS)


def build_baselines(data_dir, inputs):
    """Return eight method-to-user rankings without materializing a truth table.

    The caller must verify data provenance and authorize the supplied source access.
    Popularity uses all pre-cutoff buyers. CBF uses the full eligible asset vectors
    and user history before restricting the scored universe. Recency applies its
    original constrained popularity fill inside each applicable eligible set.
    """
    checks.validate_inputs(inputs)
    protocol = inputs["protocol"]
    users, cutoff = protocol["users"], protocol["cutoff"]
    data_dir = Path(data_dir)
    assets, profiles, history = historical_inputs(data_dir, cutoff)
    checks.require(sorted(assets) == protocol["eligible_assets"],
                   "Historical eligible universe differs from the frozen inputs")
    checks.require(all(uid in profiles for uid in users), "Frozen user absent from pre-cutoff profiles")

    features = {asset: starter.tokens(row) for asset, row in assets.items()}
    popularity = starter.popularity_scores(history, assets)
    contexts, unrestricted = starter.contexts_for(
        users, assets, profiles, history, features, popularity, cutoff,
        protocol["candidate_count"], protocol["exclude_seen"],
    )
    pools = {row["user_id"]: row["candidate_ids"] for row in inputs["users"]}
    restricted_contexts = {uid: dict(contexts[uid], eligible_asset_ids=pools[uid]) for uid in users}
    restricted = {
        uid: {
            "popularity": starter.order({asset: popularity[asset] for asset in pools[uid]})[:10],
            "cbf": starter.encode_ranking(history.get(uid, {}), restricted_contexts[uid], features, popularity),
        }
        for uid in users
    }
    # The unchanged Starter scans every retained pre-cutoff event kind. Its
    # latest_buy_or_sell consequently uses kinds beyond Buy/Sell if present.
    events = starter.scan_recent_events(data_dir, cutoff, assets)
    result = {}
    for scope, method_contexts, rankings in (
        ("unrestricted", contexts, unrestricted),
        ("top50", restricted_contexts, restricted),
    ):
        recency = starter.recency_rankings(method_contexts, popularity, events)
        for uid in users:
            rankings[uid].update(recency[uid])
        for method in STARTER_METHODS:
            result[f"starter_{method}_{scope}"] = {
                uid: starter.validate_ranking(rankings[uid][method], method_contexts[uid]["eligible_asset_ids"])
                for uid in users
            }
    return result
