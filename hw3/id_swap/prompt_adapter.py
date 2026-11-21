"""Build A0/A1 feature-only prompts without moving candidate rows or features.

Pure preparation only: no labels, model loading, inference, or private disk writes.
Uses the shared HW2 feature-prompt policy and its format-only clarification.
Tokenization/chat-template rendering and token-budget checks belong to a future
separately pinned inference runner, not this module.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json

from hw2.inference.format_recovery import clarify
from hw2.ranking.features import build_feature_prompt, validate_feature_rows
from hw3.id_swap.aliases import AliasAssignment, alias_feature_rows, build_alias_assignment

_ROWS_MARKER = "Rows:\n"


@dataclass(frozen=True)
class ArmPrompt:
    arm: str
    assignment: AliasAssignment
    feature_payload: str
    prompt: str

    @property
    def prompt_sha256(self) -> str:
        return hashlib.sha256(self.prompt.encode("utf-8")).hexdigest()


def _payload_rows(payload: str) -> tuple[str, list[list[object]]]:
    """Parse only the 50 transmitted four-column rows from a known policy prompt."""
    if type(payload) is not str or payload.count(_ROWS_MARKER) != 1:
        raise ValueError("Unexpected frozen feature prompt structure")
    prefix, serialized = payload.split(_ROWS_MARKER, 1)
    rows = json.loads(serialized)
    if type(rows) is not list or len(rows) != 50 or any(
        type(row) is not list or len(row) != 4 for row in rows
    ):
        raise ValueError("Unexpected frozen feature row layout")
    return prefix, rows


def build_prompt_pair(
    candidate_ids: list[str], feature_rows: list[dict], *, permutation_seed: int
) -> tuple[ArmPrompt, ArmPrompt]:
    """Construct controlled A0/A1 prompts for the *same* ordered 50 assets.

    A0 maps original row i to Ci. A1 shuffles only the alias assignments.
    A1 uses an explicit predeclared seed; no implicit default or tuning.
    Only the candidate_id field may change between the two prompt payloads.
    """
    if type(permutation_seed) is not int or permutation_seed < 0:
        raise ValueError("A1 permutation_seed must be a predeclared nonnegative integer")
    original_rows = validate_feature_rows(candidate_ids, feature_rows)
    assignments = (
        build_alias_assignment(candidate_ids),
        build_alias_assignment(candidate_ids, permutation_seed=permutation_seed),
    )
    if assignments[0].aliases_by_position == assignments[1].aliases_by_position:
        raise ValueError("A1 must differ from A0 in at least one ID binding")

    arms = []
    for name, assignment in zip(("A0", "A1"), assignments):
        aliased_rows = alias_feature_rows(assignment, original_rows)
        payload = build_feature_prompt(list(assignment.aliases_by_position), aliased_rows)
        arms.append(ArmPrompt(name, assignment, payload, clarify(payload)))

    left, right = arms
    left_header, left_rows = _payload_rows(left.feature_payload)
    right_header, right_rows = _payload_rows(right.feature_payload)
    if left_header != right_header:
        raise ValueError("A0/A1 prompt instructions differ")
    if left.prompt != clarify(left.feature_payload) or right.prompt != clarify(right.feature_payload):
        raise ValueError("Output-format clarification differs")
    if set(left.assignment.aliases_by_position) != set(right.assignment.aliases_by_position):
        raise ValueError("A0/A1 alias vocabularies differ")
    if left.assignment.candidate_ids != right.assignment.candidate_ids:
        raise ValueError("A0/A1 candidate order differs")
    for original, a0_row, a1_row, a0_alias, a1_alias in zip(
        original_rows, left_rows, right_rows,
        left.assignment.aliases_by_position, right.assignment.aliases_by_position,
    ):
        expected_non_id = [
            original["prior_asset_buys"], original["category_affinity"],
            original["normalized_popularity"],
        ]
        if (a0_row != [a0_alias, *expected_non_id]
                or a1_row != [a1_alias, *expected_non_id]):
            raise ValueError("A0/A1 altered non-ID data or row position")
    return left, right
