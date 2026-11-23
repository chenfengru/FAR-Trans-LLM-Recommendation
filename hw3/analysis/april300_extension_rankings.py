"""Deterministic variants on frozen April inputs and previously saved rankings."""

from hw2.ranking.scoring import FIELDS, rank_top10, score_candidate_rows
from hw3.evaluation import checks as c


FEATURE_VARIANTS = {
    "control_full": (),
    "no_buy_count": ("prior_asset_buys",),
    "no_category_affinity": ("category_affinity",),
    "no_popularity": ("normalized_popularity",),
    "buy_count_only": ("category_affinity", "normalized_popularity"),
    "popularity_only": ("prior_asset_buys", "category_affinity"),
}
PROTECTED_COUNTS = (0, 3, 5, 10)
GATE_THRESHOLDS = (3, 5, 7)
PROTECTED_BASELINES = {"control": "control", "latest_buy": "starter_latest_buy_top50"}
VARIANTS = (*FEATURE_VARIANTS,
            *(f"{prefix}_k{k}" for prefix in PROTECTED_BASELINES for k in PROTECTED_COUNTS))


def plan():
    """Record the exact list to seal before outcome access."""
    return {
        "schema": "hw3-april300-hybrid-variants-v1",
        "variant_ids": list(VARIANTS),
        "scope": "post_hoc_exploratory_historical_april300_only",
        "feature_columns": list(FIELDS[1:]),
        "feature_mask_zero_columns": {key: list(value) for key, value in FEATURE_VARIANTS.items()},
        "score": "min(prior_asset_buys,3)/3 + category_affinity + normalized_popularity",
        "precision_and_ties": "frozen six-decimal numbers; original candidate index breaks exact score ties",
        "protected_baselines": dict(PROTECTED_BASELINES),
        "protected_counts": list(PROTECTED_COUNTS),
        "hybrid": "traditional prefix, saved A0, then traditional fill; skip duplicates; stop at ten",
        "agreement_gate": {"thresholds": list(GATE_THRESHOLDS), "rule": "shared Top10 count > threshold",
                           "status": "synthetic_only_no_authorized_independent_tuning"},
        "new_model_calls": 0,
    }


def feature_rankings(candidate_ids, feature_rows):
    """Use the original exact integer scorer and list positions for each mask."""
    full = rank_top10(candidate_ids, feature_rows)
    return {
        "control_full": full,
        **{method: rank_top10(candidate_ids, [dict(row, **dict.fromkeys(mask, 0)) for row in feature_rows])
           for method, mask in FEATURE_VARIANTS.items() if mask},
    }


def validate_ranking(candidate_ids, ranking, count=10):
    c.ids(ranking, count)
    c.require(set(ranking) <= set(candidate_ids), "Ranking contains an asset outside the frozen candidate pool")


def protected_top10(candidate_ids, traditional_ranking, saved_a0, k):
    """Merge validated asset-space lists. A short A0 is allowed only by this pure helper."""
    c.require(type(k) is int and k in PROTECTED_COUNTS, "Protection count is outside the fixed grid")
    c.ids(candidate_ids, 50)
    validate_ranking(candidate_ids, traditional_ranking, None)
    validate_ranking(candidate_ids, saved_a0, None)
    c.require(len(traditional_ranking) >= 10 and len(saved_a0) <= 10, "Invalid ranking length for protection")
    result = list(dict.fromkeys(traditional_ranking[:k] + saved_a0 + traditional_ranking))[:10]
    validate_ranking(candidate_ids, result)
    return result


def agreement_gate(candidate_ids, control, saved_a0, threshold):
    """Select A0 only above a predeclared shared-item threshold."""
    c.require(type(threshold) is int and threshold in GATE_THRESHOLDS, "Agreement threshold is outside the fixed grid")
    c.ids(candidate_ids, 50)
    validate_ranking(candidate_ids, control)
    validate_ranking(candidate_ids, saved_a0)
    return list(saved_a0 if len(set(control) & set(saved_a0)) > threshold else control)


def generate_rankings(predictions, latest_buy_top50):
    """Validate sealed native A0 against the independent parser before reusing its asset IDs."""
    inputs, native = predictions.inputs, predictions.native
    c.validate_inputs(inputs)
    normalized = c.validate_attempts(predictions.normalized, inputs)
    routes = [(uid, arm) for uid in inputs["protocol"]["users"] for arm in c.ARMS]
    c.require([(r["user_id"], r["arm"]) for r in native["records"]] == routes,
              "Native saved rankings do not preserve the frozen cohort order")
    c.require(set(latest_buy_top50) == set(inputs["protocol"]["users"]), "Latest Buy Top50 cohort differs")
    variants = {method: {} for method in VARIANTS}
    references = {method: {} for method in ("control", "llm_a0", "starter_latest_buy_top50")}
    for idx, frozen in enumerate(inputs["users"]):
        uid, candidate_ids, rows = (frozen[k] for k in ("user_id", "candidate_ids", "feature_rows"))
        record = native["records"][idx * len(c.ARMS)]
        arm = frozen["arms"]["A0"]
        valid, _, aliases = c.classify_raw(normalized[uid, "A0"], arm["aliases_by_position"])
        expected = c.inverse_valid(aliases, arm) if valid else frozen["control_asset_ids"]
        a0 = record["final_asset_ids"]
        validate_ranking(candidate_ids, a0)
        c.require(record["raw_valid"] is valid and a0 == expected
                  and record["fallback"] == (None if valid else "deterministic_control"),
                  "Saved A0 asset ranking or fallback differs from the independent parser")
        control = frozen["control_asset_ids"]
        latest = latest_buy_top50[uid]
        validate_ranking(candidate_ids, latest)
        ablations = feature_rankings(candidate_ids, rows)
        c.require(ablations["control_full"] == control, "Full scoring differs from original Control")
        full_scores = dict(score_candidate_rows(candidate_ids, rows))
        control_full = sorted(candidate_ids, key=lambda asset: -full_scores[asset])  # stable original-order ties
        c.require(control_full[:10] == control, "Extended Control prefix differs")
        references["control"][uid] = control
        references["llm_a0"][uid] = a0
        references["starter_latest_buy_top50"][uid] = latest
        for method, ranking in ablations.items():
            variants[method][uid] = ranking
        for prefix, traditional in (("control", control_full), ("latest_buy", latest)):
            for k in PROTECTED_COUNTS:
                variants[f"{prefix}_k{k}"][uid] = protected_top10(candidate_ids, traditional, a0, k)
            c.require(variants[f"{prefix}_k0"][uid] == a0 and variants[f"{prefix}_k10"][uid] == traditional[:10],
                      "Hybrid endpoint differs from its saved reference")
    return variants, references
