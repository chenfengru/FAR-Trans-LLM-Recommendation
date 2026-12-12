"""History-aware Qwen3 prompt preparation from Yuqi's sealed v1 input records.

Pure source/synthetic layer: NO data loading, scorer, model, tokenizer, or inference.
Candidate canonical order is deliberately distinct from display order AND aliases.
Never exposes the `reference_only` baseline or original asset/user IDs to the LLM.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
import hashlib
import json
import re
from typing import Any

from hw2.inference.output_validation import parse_ranking

SCHEMA = "chen-history-aware-prompt-v1-proposed"
SOURCE_SCHEMA = "track-a-recent-buy-inputs-v1"
CUTOFF = "2021-05-01"
CANDIDATES = 50
TOP_K = 10
MAX_HISTORY_EVENTS = 20  # Proposed engineering ceiling; not MLX-token-calibrated.
DISPLAY_SEED = 20261206
ALIAS_SEED = 20261207
SAMPLE_SEED = 20261208

PAYLOAD_FIELDS = frozenset({"user_id", "ordered_candidates", "features", "candidate_buy_sequence"})
FEATURE_FIELDS = frozenset({"asset_id", "historical_buy_count", "latest_buy_day", "buy_age_days", "distinct_buyers"})
SEQUENCE_FIELDS = frozenset({"asset_id", "timestamp"})
RECORD_FIELDS = frozenset({"payload", "reference_only", "sha256", "ordered_pool_sha256", "features_sha256", "sequence_sha256"})
SYSTEM_MESSAGE = (
    "You are a ranking component in a historical financial-asset recommendation experiment. "
    "Use ONLY the supplied pre-cutoff purchase facts and candidate features. "
    "Rank exactly 10 distinct candidates by expected relevance to a future Buy event. "
    "Past purchases may be recommended again. Do not invent returns, performance, "
    "risk, or suitability. The candidate input order and opaque aliases convey NO "
    "ranking preference. The purchase sequence is oldest to newest; exact same-time "
    "ordering does not establish a causal order. "
    "Reply ONLY with a complete JSON array of 10 unique supplied alias strings; "
    "no commentary, code fences, reasoning, or additional keys."
)


def fail_if(test: bool, message: str) -> None:
    if test:
        raise ValueError(message)


def canonical(value: Any) -> bytes:
    return (json.dumps(value, sort_keys=True, ensure_ascii=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")


def digest(value: Any) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()


def valid_id(value: Any) -> str:
    fail_if(type(value) is not str or not value or value != value.strip(), "invalid ID")
    return value


def valid_sha(value: Any) -> str:
    fail_if(type(value) is not str or re.fullmatch(r"[0-9a-f]{64}", value) is None,
            "missing/invalid external-format SHA256")
    return value


def as_day(value: Any) -> date:
    fail_if(type(value) is not str, "day is not a string")
    try:
        d = date.fromisoformat(value)
    except (TypeError, ValueError) as e:
        raise ValueError("invalid ISO date") from e
    fail_if(d.isoformat() != value, "date must be YYYY-MM-DD")
    return d


def as_timestamp(value: Any) -> datetime:
    fail_if(type(value) is not str, "timestamp must be string")
    try:
        dt = datetime.fromisoformat(value)
    except (TypeError, ValueError) as e:
        raise ValueError("invalid ISO timestamp") from e
    fail_if(dt.tzinfo is not None or dt.isoformat(timespec="microseconds") != value,
            "timestamp must be naive exact ISO microseconds")
    return dt


def _order_key(domain: str, user_id: str, asset_id: str, seed: int) -> tuple[str, str]:
    # Use distinct domains/seeds; never pass reference rank or source index here.
    raw = canonical([SCHEMA, domain, seed, user_id, asset_id])
    return hashlib.sha256(raw).hexdigest(), asset_id


def validate_record(record: Any, *, cutoff: str = CUTOFF) -> dict:
    """Strictly verify Yuqi's record structure and internal hashes (not provenance)."""
    fail_if(type(record) is not dict or set(record) != RECORD_FIELDS, "bridge record fields")
    as_day(cutoff)
    fail_if(cutoff != CUTOFF, "this v1 contract is May-only")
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


@dataclass(frozen=True)
class PreparedPrompt:
    schema: str
    user_id: str  # Private, not in prompt messages.
    canonical_assets: tuple[str, ...]
    display_assets: tuple[str, ...]
    aliases_in_display: tuple[str, ...]
    alias_to_asset: tuple[tuple[str, str], ...]
    system_message: str
    user_message: str
    source_record_sha256: str
    canonical_pool_sha256: str
    display_sha256: str
    alias_assignment_sha256: str
    feature_sha256: str
    sequence_sha256: str
    prompt_sha256: str
    selected_sequence_length: int
    original_sequence_length: int

    def to_messages(self) -> list[dict[str, str]]:
        return [{"role": "system", "content": self.system_message},
                {"role": "user", "content": self.user_message}]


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


def decode_alias_top10(raw_text: str, prepared: PreparedPrompt) -> list[str]:
    """Strict SYNTAX+ID-only decoder; NOT EOS/native/operational acceptance."""
    fail_if(type(prepared) is not PreparedPrompt, "expected PreparedPrompt")
    allowed = [alias for alias, _ in prepared.alias_to_asset]
    aliases = parse_ranking(raw_text, allowed)
    inverse = dict(prepared.alias_to_asset)
    assets = [inverse[alias] for alias in aliases]
    fail_if(len(set(assets)) != TOP_K or not set(assets) <= set(prepared.canonical_assets),
            "broken original-asset decoding")
    return assets


def outcome_blind_sample(warm_users: list[str], *, n: int, seed: int = SAMPLE_SEED) -> list[str]:
    """Pure pre-cutoff full-warm user sample, independent of future truth/model output."""
    fail_if(type(warm_users) is not list or not warm_users or len(warm_users) != len(set(warm_users)),
            "invalid warm user IDs")
    for u in warm_users:
        valid_id(u)
    fail_if(type(n) is not int or not 1 <= n <= len(warm_users) or
            type(seed) is not int or seed < 0, "bad sampling policy")
    return sorted(warm_users, key=lambda u: _order_key("outcome-blind-sample", u, u, seed))[:n]
