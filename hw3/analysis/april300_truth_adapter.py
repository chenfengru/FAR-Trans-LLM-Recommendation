"""Bind the Starter's April future-Buy sets to frozen evaluator inputs.

Constructing real truth is a separate authorized operation. This module has no
CLI, performs no I/O on import, and never constructs or changes a cohort.
"""

from datetime import date
from pathlib import Path

from hw3.evaluation import checks
from third_party.teacher_far_trans import starter


CUTOFF = "2021-04-01"
END_EXCLUSIVE = "2021-05-01"


def _april_protocol(inputs):
    checks.validate_inputs(inputs)
    protocol = inputs["protocol"]
    checks.require((protocol["cutoff"], protocol["end_exclusive"]) == (CUTOFF, END_EXCLUSIVE),
                   "Require the frozen April window")
    checks.require(bool(protocol["users"]), "Require a nonempty frozen cohort")
    return protocol


def _bound_truth(starter_data, inputs, protocol):
    assets, profiles, _, future_buys, end, _ = starter_data
    checks.require(end == protocol["end_exclusive"], "Starter and frozen window ends differ")
    checks.require(assets.keys() == set(protocol["eligible_assets"]),
                   "Starter and frozen eligible asset universes differ")
    checks.require(set(protocol["users"]) <= profiles.keys(),
                   "Frozen user lacks a pre-cutoff Starter profile")
    truth = {
        "schema": checks.TRUTH_SCHEMA,
        "protocol_hash": protocol["protocol_hash"],
        "inputs_sha256": checks.sha(checks.canonical(inputs)),
        "users": [
            {"user_id": user, "relevant_asset_ids": sorted(future_buys.get(user, ()))}
            for user in protocol["users"]
        ],
    }
    checks.validate_truth(truth, inputs)
    return truth


def truth_from_starter(starter_data, inputs):
    """Normalize truth from an already authorized, exact-window Starter load."""
    return _bound_truth(starter_data, inputs, _april_protocol(inputs))


def build_truth(data_dir, inputs):
    """Load Starter CSVs only after the caller has authorized April truth access.

    Starter applies its original ISO calendar-day slicing, exact full-row
    deduplication, negative-ID exclusion, eligible Buy selection and binary
    purchase relevance. Its full eligible universe must match the frozen one.
    """
    protocol = _april_protocol(inputs)
    horizon_days = (date.fromisoformat(END_EXCLUSIVE) - date.fromisoformat(CUTOFF)).days
    starter_data = starter.load_data(Path(data_dir), CUTOFF, horizon_days)
    return _bound_truth(starter_data, inputs, protocol)
