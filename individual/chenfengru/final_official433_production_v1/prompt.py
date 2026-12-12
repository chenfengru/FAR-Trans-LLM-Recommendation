"""Official433 date-bound port of frozen V1 validation and message projection."""
from individual.chenfengru.final_llm_v1.prompt_contract import (
    ALIAS_SEED, CANDIDATES, DISPLAY_SEED, FEATURE_FIELDS, MAX_HISTORY_EVENTS,
    PAYLOAD_FIELDS, RECORD_FIELDS, SCHEMA, SEQUENCE_FIELDS, SYSTEM_MESSAGE, TOP_K,
    PreparedPrompt, _order_key, as_day, as_timestamp, digest, fail_if, valid_id, valid_sha,
)
import json
from typing import Any

CUTOFF = "2021-09-01"


def validate_record(record: Any, *, cutoff: str = CUTOFF) -> dict:
    """Strictly verify Yuqi's record structure and internal hashes (not provenance)."""
    fail_if(type(record) is not dict or set(record) != RECORD_FIELDS, "bridge record fields")
    as_day(cutoff)
    fail_if(cutoff != CUTOFF, "Official433 cutoff required")
    for key in ("sha256", "ordered_pool_sha256", "features_sha256", "sequence_sha256"):
        valid_sha(record[key])
    payload = record["payload"]
    fail_if(type(payload) is not dict or set(payload) != PAYLOAD_FIELDS, "payload fields")
    uid = valid_id(payload["user_id"])
    pool = payload["ordered_candidates"]
    features = payload["features"]
    events = payload["candidate_buy_sequence"]
    fail_if(type(pool) is not list or len(pool) != CANDIDATES, "expected 50 assets")
    for a in pool:
        valid_id(a)
    fail_if(len(set(pool)) != CANDIDATES, "duplicate assets")
    fail_if(type(features) is not list or len(features) != CANDIDATES, "feature count")
    fail_if(type(events) is not list, "sequence must be list")
    fail_if(digest(payload) != record["sha256"] or
            digest(pool) != record["ordered_pool_sha256"] or
            digest(features) != record["features_sha256"] or
            digest(events) != record["sequence_sha256"], "bridge record hash mismatch")
    ref = record["reference_only"]
    fail_if(type(ref) is not dict or set(ref) != {"restricted_latest_buy_top10"},
            "reference sidecar fields")
    ref10 = ref["restricted_latest_buy_top10"]
    fail_if(type(ref10) is not list or ref10 != pool[:TOP_K],
            "Recent-Buy50 canonical prefix and reference mismatch")
    historical_counts = {}
    historical_days = {}
    for asset, row in zip(pool, features):
        fail_if(type(row) is not dict or set(row) != FEATURE_FIELDS or
                row.get("asset_id") != asset, "feature ID/row mismatch")
        count, buyers = row["historical_buy_count"], row["distinct_buyers"]
        fail_if(type(count) is not int or count < 0 or
                type(buyers) is not int or buyers < (1 if count else 0), "invalid feature count")
        last, age = row["latest_buy_day"], row["buy_age_days"]
        fail_if((last is None) != (age is None) or (last is None) != (count == 0),
                "inconsistent last-buy/count/age")
        if count:
            actual_age = (as_day(cutoff) - as_day(last)).days
            fail_if(actual_age < 1 or type(age) is not int or age != actual_age,
                    "bad last-buy age")
        historical_counts[asset] = count
        historical_days[asset] = last
    counted = {asset: 0 for asset in pool}
    latest_from_events = {asset: None for asset in pool}
    last_sort: tuple[datetime, str] | None = None
    for event in events:
        fail_if(type(event) is not dict or set(event) != SEQUENCE_FIELDS, "sequence event fields")
        asset = valid_id(event["asset_id"])
        fail_if(asset not in counted, "out-of-pool sequence event")
        moment = as_timestamp(event["timestamp"])
        fail_if(moment.date() >= as_day(cutoff), "future event in prompt input")
        key = (moment, asset)
        fail_if(last_sort is not None and key < last_sort, "sequence must be chronological")
        last_sort = key
        counted[asset] += 1
        current_day = moment.date().isoformat()
        if latest_from_events[asset] is None or latest_from_events[asset] < current_day:
            latest_from_events[asset] = current_day
    fail_if(counted != historical_counts or latest_from_events != historical_days,
            "candidate sequence does not agree with sealed features")
    return payload


def prepare_prompt(record: dict, *, cutoff: str = CUTOFF,
                   display_seed: int = DISPLAY_SEED,
                   alias_seed: int = ALIAS_SEED,
                   max_history_events: int = MAX_HISTORY_EVENTS) -> PreparedPrompt:
    fail_if(type(display_seed) is not int or display_seed < 0 or
            type(alias_seed) is not int or alias_seed < 0,
            "seeds must be nonnegative integers")
    fail_if(type(max_history_events) is not int or not 1 <= max_history_events <= 100,
            "history cap must be an explicit integer in [1,100]")
    payload = validate_record(record, cutoff=cutoff)
    uid = payload["user_id"]
    pool = payload["ordered_candidates"]
    rows_by_asset = {row["asset_id"]: row for row in payload["features"]}
    alias_order = sorted(pool, key=lambda a: _order_key("independent-alias", uid, a, alias_seed))
    binding = {asset: f"C{i:02d}" for i, asset in enumerate(alias_order, 1)}
    display = sorted(pool, key=lambda a: _order_key("independent-display", uid, a, display_seed))
    alias_map = tuple(sorted(((alias, asset) for asset, alias in binding.items())))
    fail_if(set(display) != set(pool) or len(set(binding.values())) != CANDIDATES,
            "broken permutation/mapping")
    full_events = payload["candidate_buy_sequence"]
    trimmed = full_events[-max_history_events:]
    candidate_rows = [{
        "alias": binding[asset],
        "historical_buy_count": rows_by_asset[asset]["historical_buy_count"],
        "latest_buy_day": rows_by_asset[asset]["latest_buy_day"],
        "buy_age_days": rows_by_asset[asset]["buy_age_days"],
        "distinct_buyers": rows_by_asset[asset]["distinct_buyers"],
    } for asset in display]
    sequence = [{"alias": binding[event["asset_id"]], "timestamp": event["timestamp"]}
                for event in trimmed]
    transmitted = {
        "cutoff_exclusive": cutoff,
        "candidate_rows": candidate_rows,
        "recent_candidate_buy_events_oldest_to_newest": sequence,
        "history_policy": {"scope": "candidate-only", "max_events": max_history_events,
                           "shown_events": len(trimmed), "all_candidate_events": len(full_events),
                           "truncated": len(trimmed) != len(full_events),
                           "equal_time_order": "deterministic bookkeeping; not causal"},
        "repeat_buys_allowed": True,
    }
    # Prompt never interpolates original asset/customer IDs or reference_only.
    user_message = json.dumps(transmitted, ensure_ascii=True, sort_keys=True,
                              separators=(",", ":"), allow_nan=False)
    messages = [{"role": "system", "content": SYSTEM_MESSAGE},
                {"role": "user", "content": user_message}]
    return PreparedPrompt(
        schema=SCHEMA, user_id=uid, canonical_assets=tuple(pool),
        display_assets=tuple(display),
        aliases_in_display=tuple(binding[a] for a in display),
        alias_to_asset=alias_map, system_message=SYSTEM_MESSAGE,
        user_message=user_message, source_record_sha256=record["sha256"],
        canonical_pool_sha256=record["ordered_pool_sha256"],
        display_sha256=digest(display), alias_assignment_sha256=digest(alias_map),
        feature_sha256=record["features_sha256"],
        sequence_sha256=record["sequence_sha256"],
        prompt_sha256=digest(messages),
        selected_sequence_length=len(trimmed), original_sequence_length=len(full_events),
    )
