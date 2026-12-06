"""Input-only historical bridge. Never imports G0 snapshot, truth or scorers.

Reads timestamp strings from full source CSVs to discard rows >= cutoff.
Full bytes are hashed and CSV fields are decoded; no future row is projected,
converted to an event, used for cohort/features, or serialized into the bundle.
"""
from collections import Counter, defaultdict
from datetime import date, datetime
import csv
import hashlib
import io
import json
import math
from pathlib import Path

SCHEMA = "track-a-recent-buy-inputs-v1"
FIELDS = {
    "asset_information.csv": ("ISIN", "timestamp"),
    "customer_information.csv": ("customerID", "timestamp"),
    "close_prices.csv": ("ISIN", "timestamp", "closePrice"),
    "transactions.csv": ("transactionID", "customerID", "ISIN",
                         "transactionType", "timestamp"),
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def canonical(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")


def sha(value):
    return hashlib.sha256(value).hexdigest()


def day(value):
    require(isinstance(value, str), "date must be a string")
    parsed = date.fromisoformat(value)
    require(parsed.isoformat() == value, "date must be YYYY-MM-DD")
    return parsed


def identifier(value):
    require(isinstance(value, str) and value and value == value.strip(), "bad ID")
    return value


def timestamp(value):
    require(isinstance(value, str) and len(value) >= 10, "bad timestamp")
    parsed = datetime.fromisoformat(value)
    # Preserve G0's naive timestamp/day convention; do not silently shift zones.
    require(parsed.tzinfo is None, "timezone conversion requires a new contract")
    day(value[:10])
    return value[:10]


def read_sources(paths, *, cutoff, expected_sha256):
    """Pinned four-file reader; preprocessing is applied only to historical rows.

    Exact full raw CSV rows deduplicate before negative transaction-ID exclusion.
    No raw source header or row is copied into the delivered user records.
    """
    day(cutoff)
    require(set(paths) == set(FIELDS) == set(expected_sha256), "four sources required")
    data, receipts = {}, {}
    for name in sorted(FIELDS):
        path = Path(paths[name])
        require(path.name == name and not path.is_symlink(), "invalid source path")
        raw = path.read_bytes()
        pin = expected_sha256[name]
        require(isinstance(pin, str) and len(pin) == 64 and
                all(c in "0123456789abcdef" for c in pin), "invalid source hash pin")
        require(sha(raw) == pin, "source byte hash mismatch")
        reader = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
        header = next(reader, [])
        require(len(header) == len(set(header)) and set(FIELDS[name]) <= set(header),
                "source header mismatch")
        ti = header.index("timestamp")
        rows, seen = [], set()
        duplicates = negatives = skipped = 0
        for values in reader:
            require(len(values) == len(header), "source row width mismatch")
            event_day = timestamp(values[ti])
            if event_day >= cutoff:
                skipped += 1
                continue
            if name == "transactions.csv":
                key = tuple(values)  # all columns, not just projected columns
                if key in seen:
                    duplicates += 1
                    continue
                seen.add(key)
            row = {field: values[header.index(field)] for field in FIELDS[name]}
            if name == "transactions.csv" and int(row["transactionID"]) < 0:
                negatives += 1
                continue
            rows.append(row)
        data[name] = rows
        receipts[name] = {"sha256": pin, "size_bytes": len(raw),
                          "historical_rows": len(rows),
                          "rows_discarded_by_date": skipped,
                          "exact_duplicate_transactions": duplicates,
                          "negative_id_transactions": negatives}
    return data, receipts


def snapshot_inputs(data, *, cutoff):
    """Use only the projected historical records from read_sources(). No truth."""
    boundary = day(cutoff)
    require(set(data) == set(FIELDS), "unexpected source")
    for name, rows in data.items():
        for row in rows:
            require(set(row) == set(FIELDS[name]), "unexpected projected field")
            require(timestamp(row["timestamp"]) < cutoff, "nonhistorical row")
    assets = {identifier(r["ISIN"]) for r in data["asset_information.csv"]}
    profiles = {identifier(r["customerID"]) for r in data["customer_information.csv"]}
    priced = set()
    for row in data["close_prices.csv"]:
        price = float(row["closePrice"])
        require(math.isfinite(price), "nonfinite price")
        if price > 0:
            priced.add(identifier(row["ISIN"]))
    eligible = sorted(assets & priced)
    require(len(eligible) >= 50, "fewer than 50 eligible assets")
    allowed = set(eligible)
    history, last, sequences = defaultdict(Counter), defaultdict(dict), defaultdict(list)
    for row in data["transactions.csv"]:
        require(int(row["transactionID"]) >= 0, "negative ID not cleaned")
        require(row["transactionType"] in ("Buy", "Sell"), "unknown transaction type")
        if row["transactionType"] != "Buy" or row["ISIN"] not in allowed:
            continue
        uid, asset = identifier(row["customerID"]), identifier(row["ISIN"])
        event_day = row["timestamp"][:10]
        history[uid][asset] += 1
        last[uid][asset] = max(last[uid].get(asset, event_day), event_day)
        sequences[uid].append((row["timestamp"], asset, int(row["transactionID"])))
    users = sorted(uid for uid in profiles if history.get(uid))
    require(bool(users), "empty warm cohort")
    popularity = Counter({asset: 0 for asset in eligible})
    for counts in history.values():
        popularity.update(counts.keys())  # distinct buyers, including unprofiled buyers
    return {"cutoff": cutoff, "eligible": eligible, "users": users,
            "history": history, "last": last, "sequences": sequences,
            "popularity": popularity, "boundary_ordinal": boundary.toordinal()}


def recent_pool(snap, uid):
    recent = sorted(snap["last"][uid],
                    key=lambda a: (-day(snap["last"][uid][a]).toordinal(), a))
    pop = sorted(snap["eligible"], key=lambda a: (-snap["popularity"][a], a))
    pool, seen = [], set()
    for asset in recent + pop:
        if asset not in seen:
            pool.append(asset)
            seen.add(asset)
            if len(pool) == 50:
                return pool
    raise ValueError("insufficient candidate pool")


def restricted_latest_buy(pool, latest, popularity):
    prefix = sorted((a for a in pool if a in latest),
                    key=lambda a: (-day(latest[a]).toordinal(), a))
    fill = sorted(pool, key=lambda a: (-popularity[a], a))
    return list(dict.fromkeys(prefix + fill))[:10]


def build_bundle(data, source_receipts, *, cutoff, selected_users=None,
                 expected_cohort_sha256=None, expected_universe_sha256=None):
    """Canonical ORIGINAL-asset input proposal; not a prompt or frozen run."""
    snap = snapshot_inputs(data, cutoff=cutoff)
    # G0 uses compact sorted-key ASCII JSON WITHOUT a trailing newline.
    old_hash = lambda x: sha(json.dumps(x, sort_keys=True, separators=(",", ":")).encode())
    cohort_pin, universe_pin = old_hash(snap["users"]), old_hash(snap["eligible"])
    if expected_cohort_sha256 is not None:
        require(cohort_pin == expected_cohort_sha256, "G0 cohort hash mismatch")
    if expected_universe_sha256 is not None:
        require(universe_pin == expected_universe_sha256, "G0 universe hash mismatch")
    selected = list(snap["users"] if selected_users is None else selected_users)
    require(selected and len(selected) == len(set(selected)) and
            set(selected) <= set(snap["users"]), "invalid selected users")
    require(set(source_receipts) == set(FIELDS), "source receipts missing")
    receipt_keys = {"sha256", "size_bytes", "historical_rows", "rows_discarded_by_date",
                    "exact_duplicate_transactions", "negative_id_transactions"}
    for receipt in source_receipts.values():
        require(set(receipt) == receipt_keys, "unexpected source receipt field")
        pin = receipt["sha256"]
        require(isinstance(pin, str) and len(pin) == 64 and
                all(c in "0123456789abcdef" for c in pin), "bad source receipt pin")
        require(all(type(v) is int and v >= 0 for k, v in receipt.items()
                    if k != "sha256"), "bad source receipt count")
    records = []
    for uid in selected:
        pool = recent_pool(snap, uid)
        features = []
        for asset in pool:
            latest = snap["last"][uid].get(asset)
            features.append({
                "asset_id": asset,
                "historical_buy_count": snap["history"][uid].get(asset, 0),
                "latest_buy_day": latest,
                "buy_age_days": ((day(cutoff) - day(latest)).days if latest else None),
                "distinct_buyers": snap["popularity"][asset],
            })
        # A proposed untruncated candidate-only history view. Presentation is NOT
        # yet agreed. Preserve full timestamps; equal timestamps tie by original
        # asset then transaction ID, not an asserted intraday causal sequence.
        allowed = set(pool)
        sequence = [{"asset_id": a, "timestamp":
                     datetime.fromisoformat(ts).isoformat(timespec="microseconds")}
                    for ts, a, tid in sorted(snap["sequences"][uid],
                        key=lambda e: (datetime.fromisoformat(e[0]), e[1], e[2]))
                    if a in allowed]
        control = restricted_latest_buy(pool, snap["last"][uid], snap["popularity"])
        payload = {"user_id": uid, "ordered_candidates": pool, "features": features,
                   "candidate_buy_sequence": sequence}
        records.append({"payload": payload, "reference_only":
                        {"restricted_latest_buy_top10": control},
                        "sha256": sha(canonical(payload)),
                        "ordered_pool_sha256": sha(canonical(pool)),
                        "features_sha256": sha(canonical(features)),
                        "sequence_sha256": sha(canonical(sequence))})
    manifest = {
        "schema": SCHEMA, "status": "proposal_not_prompt_ready", "cutoff": cutoff,
        "candidate_rule": "g0-g1-recent-buy50-original-asset-v1",
        "feature_version": "buy-count-last-day-age-distinct-buyers-v1",
        "alias_status": "not_assigned",
        "implementation_sha256": sha(Path(__file__).read_bytes()),
        "selection_status": ("full_historical_warm_cohort" if selected_users is None
                             else "external_subset_requires_frozen_selection_rule"),
        "sequence_view": "all-pre-cutoff-candidate-buys-timestamp-asset-id-tie-v1",
        "source_receipts": source_receipts,
        "eligible_assets": snap["eligible"], "full_warm_users": snap["users"],
        "selected_users": selected, "g0_cohort_sha256": cohort_pin,
        "g0_universe_sha256": universe_pin,
        "records_sha256": sha(canonical(records)),
    }
    return {"manifest": manifest, "records": records,
            "manifest_sha256": sha(canonical(manifest))}


def validate_bundle(bundle, data, source_receipts, *, cutoff,
                    expected_manifest_sha256, selected_users=None,
                    expected_cohort_sha256=None, expected_universe_sha256=None):
    """Regenerate from separately trusted historical inputs; exact schema/equality.

    An external manifest pin is mandatory. A digest supplied inside an untrusted
    bundle alone is not evidence that its pool, features or source receipt is true.
    """
    require(isinstance(bundle, dict) and
            set(bundle) == {"manifest", "records", "manifest_sha256"}, "bundle keys")
    require(bundle["manifest_sha256"] == expected_manifest_sha256, "external pin mismatch")
    expected = build_bundle(data, source_receipts, cutoff=cutoff,
                            selected_users=selected_users,
                            expected_cohort_sha256=expected_cohort_sha256,
                            expected_universe_sha256=expected_universe_sha256)
    require(bundle == expected, "bundle content differs from historical reconstruction")
    return {"valid": True, "users": len(expected["records"]), "candidates_per_user": 50,
            "manifest_sha256": expected["manifest_sha256"]}
