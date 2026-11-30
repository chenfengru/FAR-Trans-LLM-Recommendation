"""Synthetic-only lossless bridge to Yuqi's reviewed Top50 fixture.

Deliberately does not read official users, asset files or labels. It depends on
the merged main-branch module under individual/xiayuqi/final_integration/.
"""
import json

from hw2.inference.format_recovery import clarify
from hw2.inference.output_validation import parse_ranking


def prepare(fixture, user_index=0):
    """Validate Yuqi's complete invented fixture before exposing one MLX prompt."""
    from individual.xiayuqi.final_integration import fixture as yuqi
    yuqi.validate_fixture(fixture)
    user = fixture["users"][user_index]
    aliases, forward, inverse = yuqi.mapping_for(user)
    rows = user["presented_feature_rows"]
    expected = {"candidate_id", "prior_asset_buys",
                "category_affinity", "normalized_popularity"}
    if len(aliases) != 50 or len(rows) != 50:
        raise ValueError("Require validated synthetic Top50")
    if any(set(row) != expected or row["candidate_id"] != alias
           for alias, row in zip(aliases, rows)):
        raise ValueError("Presented rows differ from three-feature contract")
    # Render Yuqi's exact quantized feature values; no rounding or recomputing.
    # Neither the original IDs nor the Control/fallback list enters the prompt.
    body = json.dumps({"rows": rows, "cutoff_exclusive":
                       fixture["protocol"]["cutoff_exclusive"]},
                      sort_keys=True, separators=(",", ":"), allow_nan=False)
    prompt = clarify("Synthetic financial-asset ranking exercise. Rank the "
                     "provided C01..C50 candidate aliases using the three "
                     "provided pre-cutoff numerical features. Return exactly "
                     "ten distinct aliases as a JSON string array.\n" + body)
    return {"user_id": user["user_id"], "user": user, "prompt": prompt,
            "aliases": tuple(aliases), "inverse": inverse,
            "control_top10": tuple(user["control_top10"]),
            "mapping_sha256": user["mapping_sha256"],
            "input_sha256": yuqi.digest(fixture)}


def project(prepared, raw, complete, operational_failure=None):
    """Separate JSON validity, EOS/completion, method acceptance and serving."""
    if operational_failure is not None:
        return {"strict_raw_valid": None, "native_complete": complete,
                "method_accepted": False, "operational_failure": str(operational_failure),
                "fallback_used": False, "final_asset_ids": None,
                "failure_reason": str(operational_failure)}
    try:
        # Validity refers to strict parser/alias membership only, NOT EOS.
        aliases = parse_ranking(raw, prepared["aliases"])
        strict_valid, parse_error = True, None
    except ValueError as exc:
        aliases, strict_valid, parse_error = None, False, str(exc)
    accepted = bool(strict_valid and complete is True)
    if accepted:
        originals = [prepared["inverse"][alias] for alias in aliases]
        fallback = False
    else:
        # The Control is ALREADY in original-asset space: never inverse-map it.
        originals = list(prepared["control_top10"])
        fallback = True
    if len(originals) != 10 or len(set(originals)) != 10:
        raise ValueError("Invalid original-asset Top10 after projection")
    return {"strict_raw_valid": strict_valid, "native_complete": complete,
            "method_accepted": accepted, "operational_failure": False,
            "fallback_used": fallback, "final_asset_ids": originals,
            "failure_reason": parse_error if parse_error else
                              (None if accepted else "native_completion_not_accepted")}
