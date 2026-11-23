"""Independent checks of evaluator-owned normalized inputs, not native logs.

No imports from Chen's alias/renderer code or the frozen Session 2 evaluator.
Structural/provenance errors abort evaluation; invalid raw outputs use fallback.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
import hashlib
import json
import math
import re

INPUT_SCHEMA = "hw3-independent-inputs-v1"
ATTEMPT_SCHEMA = "hw3-independent-attempts-v1"
TRUTH_SCHEMA = "hw3-independent-truth-v1"
ARMS = ("A0", "A1")
ALIASES = [f"C{i:02d}" for i in range(1, 51)]
FEATURES = ("candidate_id", "prior_asset_buys", "category_affinity", "normalized_popularity")


class InputError(ValueError):
    """Inconsistent inputs; do not turn integrity errors into model failures."""


def require(condition, message):
    if not condition:
        raise InputError(message)


def fields(value, names, context):
    require(type(value) is dict and set(value) == set(names), f"Unexpected {context} fields")


def canonical(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
                       separators=(",", ":")) + "\n").encode("utf-8")


def sha(content):
    return hashlib.sha256(content).hexdigest()


def checksum(value):
    require(type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) is not None, "Invalid SHA-256")


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InputError("Duplicate JSON object key")
        result[key] = value
    return result


def _constant(_):
    raise InputError("Nonstandard JSON constant")


def loads(text):
    """Reject duplicate object keys, NaN and Infinity, unlike default json.loads."""
    return json.loads(text, object_pairs_hook=_pairs, parse_constant=_constant)


def ids(values, count=None, *, allow_empty=False):
    require(type(values) is list, "IDs must be an ordered list")
    require(all(type(v) is str and v and v == v.strip() for v in values), "Invalid identifier")
    require(len(values) == len(set(values)), "Duplicate identifiers")
    require(allow_empty or bool(values), "Empty identifiers")
    if count is not None:
        require(len(values) == count, "Incorrect identifier count")


def features(candidate_ids, rows):
    require(type(rows) is list and len(rows) == 50, "Require 50 feature rows")
    for candidate, row in zip(candidate_ids, rows):
        fields(row, FEATURES, "feature")
        require(row["candidate_id"] == candidate, "Feature IDs/order differ")
        require(type(row["prior_asset_buys"]) is int and row["prior_asset_buys"] >= 0, "Invalid prior Buy count")
        for key in FEATURES[2:]:
            v = row[key]
            require(type(v) in (int, float) and math.isfinite(v) and 0 <= v <= 1, "Invalid feature ratio")
            scaled = Decimal(str(v)) * 1_000_000
            require(scaled == scaled.to_integral_value(), "Feature ratio is not six-decimal quantized")


def mapping_hash(candidate_ids, aliases):
    """Independent implementation of PR #14's ordered mapping hash (no final LF)."""
    body = {"candidate_ids": candidate_ids, "aliases_by_position": aliases}
    return sha(json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))


def _rendered(arm, frozen):
    fields(arm, ("candidate_ids", "aliases_by_position", "mapping_sha256", "settings_sha256",
                 "feature_payload", "prompt"), "arm input")
    require(arm["candidate_ids"] == frozen["candidate_ids"], "Arm candidate membership/order differs")
    aliases = arm["aliases_by_position"]
    ids(aliases, 50)
    require(set(aliases) == set(ALIASES), "Alias vocabulary differs")
    checksum(arm["mapping_sha256"])
    require(arm["mapping_sha256"] == mapping_hash(arm["candidate_ids"], aliases), "Mapping hash mismatch")
    checksum(arm["settings_sha256"])
    payload, prompt = arm["feature_payload"], arm["prompt"]
    require(type(payload) is str and payload.count("Rows:\n") == 1, "Unsupported feature payload layout")
    prefix, serialized = payload.split("Rows:\n", 1)
    require(bool(prefix), "Missing feature instructions")
    try:
        rows = loads(serialized)
    except (ValueError, TypeError):
        raise InputError("Invalid feature payload JSON") from None
    expected = [[alias, *[r[key] for key in FEATURES[1:]]]
                for alias, r in zip(aliases, frozen["feature_rows"])]
    require(canonical(rows) == canonical(expected), "Rendered non-ID features or row alignment differ")
    require(type(prompt) is str and prompt.startswith(payload), "Prompt is not the supplied payload plus suffix")
    return prefix, prompt[len(payload):]


def validate_inputs(document):
    fields(document, ("schema", "protocol", "users"), "input envelope")
    require(document["schema"] == INPUT_SCHEMA, "Unsupported input schema")
    protocol = document["protocol"]
    fields(protocol, ("protocol_hash", "cutoff", "end_exclusive", "users", "eligible_assets",
                      "candidate_count", "k", "exclude_seen"), "normalized protocol")
    checksum(protocol["protocol_hash"])
    for key in ("cutoff", "end_exclusive"):
        v = protocol[key]
        try:
            require(type(v) is str and str(date.fromisoformat(v)) == v, "Invalid ISO date")
        except (ValueError, TypeError):
            raise InputError("Invalid ISO date") from None
    require(protocol["end_exclusive"] > protocol["cutoff"], "Invalid relevance interval")
    require(type(protocol["candidate_count"]) is int and protocol["candidate_count"] == 50
            and type(protocol["k"]) is int and protocol["k"] == 10 and protocol["exclude_seen"] is False,
            "Require 50 candidates, k=10 and repeated purchases allowed")
    ids(protocol["users"], allow_empty=True)
    ids(protocol["eligible_assets"])
    require(protocol["eligible_assets"] == sorted(protocol["eligible_assets"]), "Eligible universe is not canonical")
    require(type(document["users"]) is list, "Missing frozen user rows")
    for row in document["users"]:
        fields(row, ("user_id", "candidate_ids", "feature_rows", "control_asset_ids", "arms"), "frozen user")
    require([r["user_id"] for r in document["users"]] == protocol["users"], "Frozen user membership/order differs")
    settings, renderings = set(), set()
    for row in document["users"]:
        ids(row["candidate_ids"], 50)
        require(set(row["candidate_ids"]) <= set(protocol["eligible_assets"]), "Ineligible candidate")
        features(row["candidate_ids"], row["feature_rows"])
        ids(row["control_asset_ids"], 10)
        require(set(row["control_asset_ids"]) <= set(row["candidate_ids"]), "Control must be asset IDs in frozen pool")
        fields(row["arms"], ARMS, "paired arms")
        parity = [_rendered(row["arms"][a], row) for a in ARMS]
        require(parity[0] == parity[1], "Non-ID instructions or prompt suffix differ")
        renderings.add(parity[0])
        require(row["arms"]["A0"]["aliases_by_position"] == ALIASES, "A0 must be identity aliases in row order")
        require(row["arms"]["A1"]["aliases_by_position"] != ALIASES, "A1 must change alias bindings")
        settings.update(row["arms"][a]["settings_sha256"] for a in ARMS)
    expected_templates = 1 if document["users"] else 0
    require(len(settings) == expected_templates, "Model/template/decoding setting pins differ across users or arms")
    require(len(renderings) == expected_templates, "Instruction template/suffix differs across users")


def validate_attempts(document, inputs):
    fields(document, ("schema", "protocol_hash", "inputs_sha256", "records"), "attempt envelope")
    require(document["schema"] == ATTEMPT_SCHEMA, "Unsupported attempt schema")
    require(document["protocol_hash"] == inputs["protocol"]["protocol_hash"]
            and document["inputs_sha256"] == sha(canonical(inputs)), "Attempt input binding differs")
    require(type(document["records"]) is list, "Missing attempt records")
    expected = {(u, a) for u in inputs["protocol"]["users"] for a in ARMS}
    frozen = {r["user_id"]: r for r in inputs["users"]}
    paired = {}
    for r in document["records"]:
        fields(r, ("user_id", "arm", "mapping_sha256", "settings_sha256", "status", "raw_text"), "attempt")
        require(type(r["user_id"]) is str and type(r["arm"]) is str, "Invalid attempt routing types")
        key = (r["user_id"], r["arm"])
        require(key in expected and key not in paired, "Extra or duplicate user-arm attempt")
        arm = frozen[r["user_id"]]["arms"][r["arm"]]
        require(r["mapping_sha256"] == arm["mapping_sha256"]
                and r["settings_sha256"] == arm["settings_sha256"], "Attempt mapping/settings binding differs")
        require(type(r["status"]) is str and r["status"] in ("returned", "truncated", "error", "missing"),
                "Unknown normalized attempt status")
        require(r["raw_text"] is None or type(r["raw_text"]) is str, "Raw completion must be text or null")
        require(r["status"] != "returned" or type(r["raw_text"]) is str, "Returned attempt lacks raw text")
        require(r["status"] != "missing" or r["raw_text"] is None, "Missing attempt must have null raw text")
        paired[key] = r
    require(set(paired) == expected, "Missing user-arm attempt; explicit failure records required")
    return paired


def validate_truth(document, inputs):
    fields(document, ("schema", "protocol_hash", "inputs_sha256", "users"), "truth envelope")
    require(document["schema"] == TRUTH_SCHEMA, "Unsupported truth schema")
    require(document["protocol_hash"] == inputs["protocol"]["protocol_hash"]
            and document["inputs_sha256"] == sha(canonical(inputs)), "Truth input binding differs")
    require(type(document["users"]) is list, "Missing truth rows")
    for r in document["users"]:
        fields(r, ("user_id", "relevant_asset_ids"), "truth row")
        ids(r["relevant_asset_ids"], allow_empty=True)
        require(set(r["relevant_asset_ids"]) <= set(inputs["protocol"]["eligible_assets"]), "Truth contains ineligible asset")
    require([r["user_id"] for r in document["users"]] == inputs["protocol"]["users"], "Truth users/order differ")
    return {r["user_id"]: set(r["relevant_asset_ids"]) for r in document["users"]}


def classify_raw(record, aliases):
    """Independent strict parser. Error categories are normalized, not native codes."""
    if record["status"] in ("error", "missing"):
        return False, record["status"], None
    try:
        value = loads(record["raw_text"])
    except (ValueError, TypeError, RecursionError):
        return False, "truncated" if record["status"] == "truncated" else "invalid_json", None
    if type(value) is not list:
        return False, "not_array", None
    if len(value) != 10:
        return False, "wrong_length", None
    if any(type(v) is not str for v in value):
        return False, "non_string", None
    if len(set(value)) != 10:
        return False, "duplicate", None
    if not set(value) <= set(aliases):
        return False, "out_of_pool", None
    return True, None, value


def inverse_valid(aliases, arm):
    """Called only after raw validation. No function accepts fallback aliases."""
    inverse = dict(zip(arm["aliases_by_position"], arm["candidate_ids"]))
    return [inverse[v] for v in aliases]
