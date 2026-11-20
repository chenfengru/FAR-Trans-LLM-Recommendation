"""Synthetic-safe alias binding primitives for the proposed HW3 ID-Swap study.

No model, dataset, scoring, or future-label access occurs here.
All user-specific mappings and raw recommendations must remain private.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import random

from hw2.inference.output_validation import parse_ranking


FEATURE_FIELDS = (
    "candidate_id",
    "prior_asset_buys",
    "category_affinity",
    "normalized_popularity",
)
CANDIDATE_COUNT = 50


@dataclass(frozen=True)
class AliasAssignment:
    """An ordered, one-to-one assignment of aliases to original asset IDs."""

    candidate_ids: tuple[str, ...]
    aliases_by_position: tuple[str, ...]

    @property
    def alias_to_asset(self) -> dict[str, str]:
        return dict(zip(self.aliases_by_position, self.candidate_ids))

    @property
    def asset_to_alias(self) -> dict[str, str]:
        return dict(zip(self.candidate_ids, self.aliases_by_position))


def build_alias_assignment(
    candidate_ids: list[str], *, permutation_seed: int | None = None
) -> AliasAssignment:
    """Keep positions fixed. Shuffle *labels*, not asset rows or features.

    Seed=None is identity A0, C01..C50 in original row order.
    A nonnegative explicit seed gives a deterministic permutation of the
    exact same vocabulary (for example seed=3101 for proposed A1).
    """
    if type(candidate_ids) is not list or len(candidate_ids) != CANDIDATE_COUNT:
        raise ValueError("Require the original ordered list of exactly 50 assets")
    if any(type(asset) is not str or not asset or asset != asset.strip()
           for asset in candidate_ids):
        raise ValueError("Asset IDs must be nonempty, unpadded strings")
    if len(set(candidate_ids)) != CANDIDATE_COUNT:
        raise ValueError("Duplicate original asset IDs")
    if permutation_seed is not None and (
        type(permutation_seed) is not int or permutation_seed < 0
    ):
        raise ValueError("Permutation seed must be a nonnegative integer or None")
    aliases = [f"C{index:02d}" for index in range(1, CANDIDATE_COUNT + 1)]
    if permutation_seed is not None:
        random.Random(permutation_seed).shuffle(aliases)
    return AliasAssignment(tuple(candidate_ids), tuple(aliases))


def alias_feature_rows(
    assignment: AliasAssignment, feature_rows: list[dict]
) -> list[dict]:
    """Copy the 50 rows and replace only their candidate_id field."""
    if type(assignment) is not AliasAssignment:
        raise ValueError("Require a validated AliasAssignment")
    if type(feature_rows) is not list or len(feature_rows) != CANDIDATE_COUNT:
        raise ValueError("Require exactly 50 original feature rows")
    result = []
    for original_asset, alias, row in zip(
        assignment.candidate_ids, assignment.aliases_by_position, feature_rows
    ):
        if type(row) is not dict or set(row) != set(FEATURE_FIELDS):
            raise ValueError("Feature row has unexpected fields")
        if type(row["candidate_id"]) is not str or row["candidate_id"] != original_asset:
            raise ValueError("Feature row order/asset does not match frozen candidates")
        clone = dict(row)
        clone["candidate_id"] = alias
        result.append(clone)
    return result


def decode_strict_completion(
    raw_text: str, assignment: AliasAssignment
) -> list[str]:
    """Strictly validate a raw LLM alias list, then inverse-map to assets.

    Caller handles invalid attempts separately and substitutes a preexisting
    Control Top-10 in *asset-ID* space. Never pass Control fallback here.
    """
    if type(assignment) is not AliasAssignment:
        raise ValueError("Require a validated AliasAssignment")
    aliases = parse_ranking(raw_text, assignment.aliases_by_position)
    inverse = assignment.alias_to_asset
    return [inverse[alias] for alias in aliases]


def mapping_sha256(assignment: AliasAssignment) -> str:
    """Private fingerprint of the *ordered* ID-to-asset assignment."""
    if type(assignment) is not AliasAssignment:
        raise ValueError("Require a validated AliasAssignment")
    body = {
        "candidate_ids": assignment.candidate_ids,
        "aliases_by_position": assignment.aliases_by_position,
    }
    raw = json.dumps(
        body, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()
