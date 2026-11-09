"""Summarize the unmodified Glasgow FAR-Trans ZIP using Python 3.10+."""
import argparse
from bisect import bisect_left
from collections import Counter, defaultdict
import csv
from datetime import date
import hashlib
import io
import json
from pathlib import Path
from zipfile import ZipFile

ROOT = "FAR-Trans/"
TABLES = {
    "transactions": ("timestamp",),
    "customer_information": ("timestamp", "lastQuestionnaireDate"),
    "asset_information": ("timestamp",),
    "close_prices": ("timestamp",),
    "limit_prices": ("minDate", "maxDate"),
    "markets": (),
}
MISSING = {"", "not_available", "nan", "null", "n/a", "none", "nat"}


def missing(value):
    return value.strip().lower() in MISSING


def read_table(archive, name, dates):
    with archive.open(f"{ROOT}{name}.csv") as raw:
        reader = csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8-sig", newline=""))
        rows = list(reader)
    columns = reader.fieldnames
    if not columns or any(None in row or None in row.values() for row in rows):
        raise ValueError(f"Malformed CSV: {name}")
    ranges = {}
    for column in dates:
        values = [date.fromisoformat(row[column]) for row in rows if not missing(row[column])]
        ranges[column] = [min(values).isoformat(), max(values).isoformat()] if values else []
    return rows, {
        "rows": len(rows),
        "columns": columns,
        "missing": {column: sum(missing(row[column]) for row in rows) for column in columns},
        "date_ranges": ranges,
    }


def keys(rows, *columns):
    return Counter(tuple(row[column] for column in columns) for row in rows)


def key_stats(rows, *columns):
    counts = keys(rows, *columns)
    return {
        "distinct": len(counts),
        "repeated_keys": sum(count > 1 for count in counts.values()),
        "excess_rows": sum(count - 1 for count in counts.values()),
    }


def coverage(source, target, column):
    source_keys = keys(source, column)
    unmatched = source_keys.keys() - keys(target, column).keys()
    return {"unmatched_distinct": len(unmatched),
            "unmatched_rows": sum(source_keys[key] for key in unmatched)}


def asset_timeline(assets):
    by_day = defaultdict(lambda: defaultdict(set))
    for row in assets:
        if not missing(row["timestamp"]):
            by_day[row["ISIN"]][row["timestamp"]].add(row["assetCategory"])
    return {isin: (sorted(updates), updates) for isin, updates in by_day.items()}


def prior_category(isin, cutoff, timeline):
    days, updates = timeline.get(isin, ([], {}))
    index = bisect_left(days, cutoff) - 1
    if index < 0:
        return None
    categories = updates[days[index]]
    if len(categories) == 1:
        category = next(iter(categories))
        if not missing(category):
            return category
    return None


def count_distribution(counts):
    return {label: sum(low <= value <= high for value in counts)
            for label, low, high in (
                ("1", 1, 1), ("2", 2, 2), ("3", 3, 3),
                ("4-5", 4, 5), ("6-10", 6, 10), ("11-20", 11, 20),
                ("21-50", 21, 50), ("51-100", 51, 100), ("101+", 101, float("inf")),
            )}


def matching(histories, maximum):
    groups = defaultdict(Counter)
    excluded = 0
    for history in histories.values():
        if not 1 <= len(history) <= maximum:
            continue
        if any(category is None for _, category in history):
            excluded += 1
            continue
        signature = tuple(sorted(Counter(category for _, category in history).items()))
        assets = tuple(sorted(isin for isin, _ in history))
        groups[signature][assets] += 1
    group_sizes = []
    donor_counts = Counter()
    for group in groups.values():
        size = sum(group.values())
        group_sizes.append(size)
        for frequency in group.values():
            donor_counts[size - frequency] += frequency
    return {
        "maximum_rows": maximum,
        "excluded_unknown_category": excluded,
        "category_complete": sum(group_sizes),
        "category_signatures": len(groups),
        "largest_signature": max(group_sizes, default=0),
        "with_any_other_investor": sum(size for size in group_sizes if size > 1),
        "with_different_asset_multiset": sum(group_sizes) - donor_counts[0],
        "different_asset_donor_count_bands": {
            "0": donor_counts[0],
            "1-4": sum(n for count, n in donor_counts.items() if 1 <= count < 5),
            "5+": sum(n for count, n in donor_counts.items() if count >= 5),
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--cutoffs", nargs="+", type=date.fromisoformat,
                        default=[date(year, 1, 1) for year in (2020, 2021, 2022)])
    args = parser.parse_args()

    result = {"archive_sha256": hashlib.sha256(args.archive.read_bytes()).hexdigest()}
    with ZipFile(args.archive) as archive:
        bad_member = archive.testzip()
        if bad_member:
            raise ValueError(f"Failed ZIP CRC verification: {bad_member}")
        result["archive_members"] = archive.namelist()
        data, result["tables"] = {}, {}
        for name, dates in TABLES.items():
            data[name], result["tables"][f"{name}.csv"] = read_table(archive, name, dates)
        result["text_file_lines"] = {
            name: len(archive.read(ROOT + name).decode("utf-8-sig").splitlines())
            for name in ("README.txt", "questionnaires.csv")
        }

    tx = data["transactions"]
    customer = data["customer_information"]
    asset = data["asset_information"]
    close = data["close_prices"]
    limit = data["limit_prices"]
    market = data["markets"]
    result["keys"] = {
        "transactions.transactionID": key_stats(tx, "transactionID"),
        "transactions.all_fields": key_stats(tx, *tx[0]),
        "customers.customerID": key_stats(customer, "customerID"),
        "customers.customerID+timestamp": key_stats(customer, "customerID", "timestamp"),
        "assets.ISIN": key_stats(asset, "ISIN"),
        "assets.ISIN+timestamp": key_stats(asset, "ISIN", "timestamp"),
        "close.ISIN+timestamp": key_stats(close, "ISIN", "timestamp"),
        "limits.ISIN": key_stats(limit, "ISIN"),
        "markets.marketID": key_stats(market, "marketID"),
    }
    result["foreign_keys"] = {
        f"{source}->{target}.{column}": coverage(data[source], data[target], column)
        for source, target, column in (
            ("transactions", "customer_information", "customerID"),
            ("transactions", "asset_information", "ISIN"),
            ("transactions", "close_prices", "ISIN"),
            ("transactions", "limit_prices", "ISIN"),
            ("transactions", "markets", "marketID"),
            ("asset_information", "markets", "marketID"),
            ("asset_information", "close_prices", "ISIN"),
            ("close_prices", "asset_information", "ISIN"),
            ("close_prices", "limit_prices", "ISIN"),
            ("limit_prices", "close_prices", "ISIN"),
            ("customer_information", "transactions", "customerID"),
            ("asset_information", "transactions", "ISIN"),
        )
    }
    trade_day_keys = keys(tx, "ISIN", "timestamp")
    close_day_keys = keys(close, "ISIN", "timestamp")
    result["trade_rows_without_same_day_close"] = sum(
        trade_day_keys[key] for key in trade_day_keys.keys() - close_day_keys.keys()
    )
    result["transaction_id_collisions"] = {
        "ids_with_multiple_customers": sum(
            count > 1 for count in Counter(
                transaction_id for transaction_id, _ in keys(tx, "transactionID", "customerID")
            ).values()
        ),
        "customer_and_transaction_id": key_stats(tx, "customerID", "transactionID"),
    }
    result["transaction_types"] = Counter(row["transactionType"] for row in tx)
    result["asset_categories_snapshot_rows"] = Counter(row["assetCategory"] for row in asset)
    result["profile_field_states"] = {
        col: Counter("missing" if missing(row[col]) else
                     "predicted" if row[col].startswith("Predicted_") else "recorded"
                     for row in customer)
        for col in ("customerType", "riskLevel", "investmentCapacity")
    }
    result["profile_questionnaire_after_snapshot"] = sum(
        not missing(row["lastQuestionnaireDate"]) and not missing(row["timestamp"])
        and row["lastQuestionnaireDate"] > row["timestamp"] for row in customer
    )
    result["profile_2000_01_01"] = {
        field: sum(row[field] == "2000-01-01" for row in customer)
        for field in ("timestamp", "lastQuestionnaireDate")
    }
    first_profile = {}
    for row in sorted(customer, key=lambda row: row["timestamp"]):
        if not missing(row["timestamp"]):
            first_profile.setdefault(row["customerID"], row["timestamp"])
    result["transactions_without_strictly_earlier_profile"] = sum(
        row["timestamp"] <= first_profile.get(row["customerID"], "9999-12-31") for row in tx
    )
    timeline = asset_timeline(asset)
    result["assets_with_multiple_recorded_categories"] = sum(
        len(set().union(*updates.values())) > 1 for _, updates in timeline.values()
    )
    tagged = [(row, prior_category(row["ISIN"], row["timestamp"], timeline)) for row in tx]
    result["transactions_without_strict_prior_asset_category"] = sum(
        category is None for _, category in tagged
    )

    result["activity"] = {}
    for cutoff in sorted({day.isoformat() for day in args.cutoffs} | {"full_archive"}):
        histories = defaultdict(list)
        for row, category in tagged:
            if cutoff == "full_archive" or row["timestamp"] < cutoff:
                histories[row["customerID"]].append((row["ISIN"], category))
        counts = [len(history) for history in histories.values()]
        result["activity"][cutoff] = {
            "active_investors": len(counts),
            "transaction_rows": sum(counts),
            "max_rows_per_investor": max(counts, default=0),
            "investors_by_transaction_count": count_distribution(counts),
            "sparse_1_to_3": sum(1 <= count <= 3 for count in counts),
            "sparse_1_to_5": sum(1 <= count <= 5 for count in counts),
        }
        if cutoff != "full_archive":
            categories_at_cutoff = {isin: prior_category(isin, cutoff, timeline) for isin in timeline}
            as_of_cutoff = {
                investor: [(isin, categories_at_cutoff.get(isin)) for isin, _ in history]
                for investor, history in histories.items() if len(history) <= 5
            }
            result["activity"][cutoff]["matching"] = {
                "category_before_trade": [matching(histories, n) for n in (3, 5)],
                "category_before_cutoff": [matching(as_of_cutoff, n) for n in (3, 5)],
            }
            result["activity"][cutoff]["profiles_before_cutoff_without_history"] = sum(
                first_seen < cutoff and investor not in histories
                for investor, first_seen in first_profile.items()
            )

    result["source_record"] = {"member": f"{ROOT}transactions.csv",
                               "data_record_1_based": 1, "physical_line_1_based": 2,
                               "values": tx[0]}
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
