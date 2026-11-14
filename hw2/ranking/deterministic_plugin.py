"""Starter plugin for a frozen, precomputed three-feature manifest.

Run with:
  FAR_TRANS_FEATURE_MANIFEST=/absolute/path/to/manifest.json
  FAR_TRANS_BASELINE_PROTOCOL=/absolute/path/to/protocol.json
  FAR_TRANS_MANIFEST_SHA256=<64-character manifest SHA256>

No transaction data, evaluation labels, or model is loaded by the plugin.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from hw2.ranking.scoring import rank_top10, score_candidate_rows  # noqa: E402


def _read_and_hash(path: Path, digest: str) -> dict:
    content = path.read_bytes()
    actual = hashlib.sha256(content).hexdigest()
    if actual != digest:
        raise ValueError(f"Manifest SHA-256 mismatch: {path}")
    return json.loads(content)


def _load_contract() -> tuple[dict, dict]:
    keys = ("FAR_TRANS_FEATURE_MANIFEST", "FAR_TRANS_BASELINE_PROTOCOL",
            "FAR_TRANS_MANIFEST_SHA256")
    settings = tuple(os.environ.get(key) for key in keys)
    if any(not x for x in settings):
        raise ValueError(f"Set all three required environment variables: {', '.join(keys)}")
    if not re.fullmatch(r"[0-9a-f]{64}", settings[2]):
        raise ValueError("FAR_TRANS_MANIFEST_SHA256 must be 64 lowercase hex digits")
    manifest_path, protocol_path, expected = settings
    protocol = json.loads(Path(protocol_path).read_text(encoding="utf-8"))
    body = {k: v for k, v in protocol.items() if k != "protocol_hash"}
    protocol_digest = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    if protocol.get("protocol_hash") != protocol_digest:
        raise ValueError("Baseline protocol_hash is not internally valid")
    document = _read_and_hash(Path(manifest_path), expected)
    if type(document.get("schema_version")) is not int or document["schema_version"] != 1:
        raise ValueError("Unsupported manifest schema version")
    if (document.get("protocol_hash") != protocol_digest
            or document.get("cutoff_exclusive") != protocol["cutoff"]):
        raise ValueError("Manifest and local baseline protocol disagree")
    users = protocol["users"]
    if (type(users) is not list or not users
            or any(type(uid) is not str or not uid or uid != uid.strip() for uid in users)
            or len(set(users)) != len(users)):
        raise ValueError("Baseline users must be unique nonempty unpadded strings")
    entries = document.get("users")
    if (type(entries) is not list or len(entries) != len(users)
            or any(type(e) is not dict for e in entries)
            or [e.get("user_id") for e in entries] != users):
        raise ValueError("Manifest must contain exactly the ordered baseline cohort")
    by_user = {}
    for entry in entries:
        ids, rows = entry.get("candidate_ids"), entry.get("feature_rows")
        # This validates the same strict feature schema as the scorer.
        score_candidate_rows(ids, rows)
        if any(isin not in protocol["eligible_assets"] for isin in ids):
            raise ValueError("Manifest includes ineligible candidate")
        by_user[entry["user_id"]] = (ids, rows)
    return protocol, by_user


def rerank(context: dict, candidate_ids: list[str]) -> list[str]:
    """Rank the teacher Starter's actual CBF top-50; never alter candidates."""
    protocol, by_user = _load_contract()
    uid = context["user_id"]
    if uid not in by_user:
        raise ValueError("User not in frozen manifest")
    if context.get("cutoff") != protocol["cutoff"]:
        raise ValueError("Current Starter cutoff differs from frozen baseline")
    ids, rows = by_user[uid]
    if candidate_ids != ids:
        raise ValueError("Current Starter CBF candidates differ from frozen manifest")
    return rank_top10(candidate_ids, rows)
