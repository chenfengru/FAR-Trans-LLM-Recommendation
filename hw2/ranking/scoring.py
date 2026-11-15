"""Deterministic Top-10 scorer for an already-frozen FAR-Trans CBF top-50 pool.

The scorer never loads historical/future data, constructs features, or calls a model.
Both ranking arms must receive the SAME serialized 3-feature manifest.
"""
from __future__ import annotations

from decimal import Decimal
from math import isfinite

SCALE = 1_000_000
FIELDS = ("candidate_id", "prior_asset_buys", "category_affinity",
          "normalized_popularity")


def _six_decimal_units(value: int | float, field: str) -> int:
    """Read an already-quantized JSON number exactly. Never round features again."""
    if type(value) not in (int, float) or not isfinite(value):
        raise ValueError(f"{field} must be a finite JSON number, not bool")
    if not 0 <= value <= 1:
        raise ValueError(f"{field} must be in [0, 1]")
    scaled = Decimal(str(value)) * SCALE
    if scaled != scaled.to_integral_value():
        raise ValueError(f"{field} was not quantized to six decimals")
    return int(scaled)


def score_candidate_rows(candidate_ids: list[str],
                         feature_rows: list[dict]) -> list[tuple[str, int]]:
    """Return (candidate_id, 3_000_000*S) in original CBF candidate order.

    S = min(prior_asset_buys,3)/3 + category_affinity + normalized_popularity.
    Multiplying by 3e6 makes all comparisons exact integer comparisons.
    """
    if type(candidate_ids) is not list or len(candidate_ids) != 50:
        raise ValueError("Expected exactly 50 ordered candidate IDs")
    if any(type(i) is not str or not i or i != i.strip()
           for i in candidate_ids) or len(set(candidate_ids)) != 50:
        raise ValueError("Candidate IDs must be 50 unique nonempty unpadded strings")
    if type(feature_rows) is not list or len(feature_rows) != 50:
        raise ValueError("Expected exactly 50 feature rows")

    scored = []
    for expected_id, row in zip(candidate_ids, feature_rows):
        if type(row) is not dict or set(row) != set(FIELDS):
            raise ValueError("Feature rows must contain exactly the four agreed fields")
        if type(row["candidate_id"]) is not str or row["candidate_id"] != expected_id:
            raise ValueError("Feature ID/order differs from frozen candidate pool")
        buys = row["prior_asset_buys"]
        if type(buys) is not int or buys < 0:
            raise ValueError("prior_asset_buys must be a nonnegative integer")
        affinity = _six_decimal_units(row["category_affinity"], "category_affinity")
        popularity = _six_decimal_units(row["normalized_popularity"],
                                        "normalized_popularity")
        score_units = min(buys, 3) * SCALE + 3 * (affinity + popularity)
        scored.append((expected_id, score_units))
    return scored


def rank_top10(candidate_ids: list[str], feature_rows: list[dict]) -> list[str]:
    """Descending score, then original CBF candidate index for exact ties."""
    scored = score_candidate_rows(candidate_ids, feature_rows)
    indices = sorted(range(50), key=lambda pos: (-scored[pos][1], pos))
    result = [scored[pos][0] for pos in indices[:10]]
    assert len(result) == len(set(result)) == 10
    return result
