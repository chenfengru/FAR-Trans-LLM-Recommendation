"""CPU reference preparation only: no labels, evaluation or inference runner."""
from collections import Counter
import csv
from fractions import Fraction
import io
from pathlib import Path

from . import input_bridge as b
from .item_cf import Purchase, fit

CONTROL_SOURCE_LF_SHA256 = "bd530100271e4f7f3f46f8646b0e2f2fe068fff6c895b278a5d02e00700fde0b"
UNKNOWN = {"", "not_available", "nan", "null", "none", "n/a"}


def read_categories(path, *, cutoff, expected_sha256):
    """Separate, source-pinned historical category sidecar, never a prompt field."""
    path = Path(path)
    b.require(path.name == "asset_information.csv" and not path.is_symlink(),
              "invalid category source")
    raw = path.read_bytes()
    b.require(b.sha(raw) == expected_sha256, "category source hash mismatch")
    reader = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    header = next(reader, [])
    b.require(len(header) == len(set(header)) and {"ISIN", "timestamp"} <= set(header),
              "category header mismatch")
    result = []
    for values in reader:
        b.require(len(values) == len(header), "category row width mismatch")
        ts = values[header.index("timestamp")]
        if b.timestamp(ts) >= cutoff:
            continue
        result.append({"ISIN": values[header.index("ISIN")], "timestamp": ts,
                       "assetCategory": (values[header.index("assetCategory")]
                                         if "assetCategory" in header else "")})
    return result


def categories_asof(rows, cutoff):
    latest = {}
    for row in rows:
        b.require(set(row) == {"ISIN", "timestamp", "assetCategory"}, "category row fields")
        b.require(b.timestamp(row["timestamp"]) < cutoff, "nonhistorical category row")
        asset, ts = b.identifier(row["ISIN"]), row["timestamp"]
        value = row["assetCategory"].strip().casefold()
        category = None if value in UNKNOWN else value
        if asset not in latest or ts > latest[asset][0]:
            latest[asset] = (ts, {category})
        elif ts == latest[asset][0]:
            latest[asset][1].add(category)
    return {asset: next(iter(values)) if len(values) == 1 else None
            for asset, (_, values) in latest.items()}


def ratio(numerator, denominator):
    """G1 exact rational, once to six decimals, half-even."""
    b.require(type(numerator) is int and type(denominator) is int
              and 0 <= numerator <= denominator, "bad feature ratio")
    if denominator == 0:
        return 0.0
    q, remainder = divmod(numerator * 1_000_000, denominator)
    if remainder * 2 > denominator or (remainder * 2 == denominator and q % 2):
        q += 1
    return float(Fraction(q, 1_000_000))


def control_features(pool, history, categories, popularity):
    categorized = Counter()
    for asset, count in history.items():
        category = categories.get(asset)
        if category is not None:
            categorized[category] += count
    total, maximum = sum(history.values()), max(popularity[a] for a in pool)
    return [{"candidate_id": asset, "prior_asset_buys": history.get(asset, 0),
             "category_affinity": ratio(categorized.get(categories.get(asset), 0), total),
             "normalized_popularity": ratio(popularity[asset], maximum)}
            for asset in pool]


def control_scorer():
    # A main-branch dependency, NOT an unmerged G1 import. Windows CRLF is
    # explicitly allowed for equivalent source; record actual bytes separately.
    from hw2.ranking import scoring
    raw = Path(scoring.__file__).read_bytes()
    b.require(b.sha(raw.replace(b"\r\n", b"\n")) == CONTROL_SOURCE_LF_SHA256,
              "Control scorer source changed")
    return scoring.rank_top10, b.sha(raw)


def prepare_references(bundle, data, receipts, category_rows, *,
                       expected_manifest_sha256, selected_users=None,
                       expected_cohort_sha256=None, expected_universe_sha256=None):
    """Prepare three rankings from trusted inputs; no metric/label parameter.

    Source-authenticity chain is read_sources + read_categories using the same
    trusted metadata pin. Caller-supplied rows alone are not proof of provenance.
    """
    cutoff = bundle["manifest"]["cutoff"]
    b.validate_bundle(bundle, data, receipts, cutoff=cutoff,
                      expected_manifest_sha256=expected_manifest_sha256,
                      selected_users=selected_users,
                      expected_cohort_sha256=expected_cohort_sha256,
                      expected_universe_sha256=expected_universe_sha256)
    snap = b.snapshot_inputs(data, cutoff=cutoff)
    categories = categories_asof(category_rows, cutoff)
    rank_control, actual_control_hash = control_scorer()
    model = fit((Purchase(uid, asset, snap["last"][uid][asset])
                 for uid in sorted(snap["history"])
                 for asset in sorted(snap["history"][uid])),
                snap["eligible"], cutoff=cutoff)
    records = []
    for record in bundle["records"]:
        uid = record["payload"]["user_id"]
        pool = record["payload"]["ordered_candidates"]
        rows = control_features(pool, snap["history"][uid], categories, snap["popularity"])
        ranked = {
            "restricted_latest_buy": b.restricted_latest_buy(
                pool, snap["last"][uid], snap["popularity"]),
            "item_cf": [r.asset_id for r in model.rank(uid, pool)],
            "three_feature_control": rank_control(pool, rows),
        }
        b.require(ranked["restricted_latest_buy"] ==
                  record["reference_only"]["restricted_latest_buy_top10"],
                  "Latest Buy differs from sealed reference")
        for ranking in ranked.values():
            b.require(len(ranking) == len(set(ranking)) == 10 and
                      set(ranking) <= set(pool), "invalid reference ranking")
        records.append({"user_id": uid, "ordered_pool_sha256": record["ordered_pool_sha256"],
                        "control_feature_rows": rows,
                        "control_features_sha256": b.sha(b.canonical(rows)),
                        "rankings": ranked})
    result = {
        "schema": "track-a-cpu-reference-preparation-v1",
        "status": "source_synthetic_only_until_joint_protocol_freeze",
        "input_manifest_sha256": expected_manifest_sha256,
        "source_sha256": {name: r["sha256"] for name, r in receipts.items()},
        "category_rows_sha256": b.sha(b.canonical(category_rows)),
        "item_cf_history_sha256": model.history_sha256,
        "control_source_raw_sha256": actual_control_hash,
        "control_source_lf_sha256": CONTROL_SOURCE_LF_SHA256,
        "implementation_sha256": b.sha(Path(__file__).read_bytes()),
        "item_cf_source_sha256": b.sha(Path(__file__).with_name("item_cf.py").read_bytes()),
        "primary_reference": "restricted_latest_buy",
        "exploratory_references": ["item_cf", "three_feature_control"],
        "records": records,
    }
    return {"payload": result, "sha256": b.sha(b.canonical(result))}
