"""Build invented April CSV and prediction envelopes used by the offline demo."""

from copy import deepcopy
import csv

from hw3.evaluation import checks as c
from hw3.tests.synthetic_evaluator_fixture import bind_synthetic, make_example, raw_for_assets


def write_csv(directory, name, fields, rows):
    with (directory/name).open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(fields)
        writer.writerows(rows)


def make_case(directory, *, users=4):
    inputs, attempts, unused_truth = make_example()
    patterns, highlights = inputs["users"], attempts["records"]
    all_assets = inputs["protocol"]["eligible_assets"]
    inputs["users"] = []
    attempts["records"] = []
    users_ids = [f"SYN-APRIL-USER-{i:03d}" for i in range(users)]
    inputs["protocol"].update(users=users_ids, cutoff="2021-04-01", end_exclusive="2021-05-01")
    inputs["protocol"]["protocol_hash"] = c.sha(c.canonical(inputs["protocol"]))
    contract = c.sha(b"invented native contract")
    native = {"schema": "hw3-native-attempts-v1", "contract_sha256": contract, "records": []}
    transactions = []

    def transaction(uid, asset, kind, timestamp):
        transactions.append((len(transactions) + 1, uid, asset, kind, timestamp))

    for index, uid in enumerate(users_ids):
        case = index % 4
        frozen = deepcopy(patterns[case])
        frozen["user_id"] = uid
        inputs["users"].append(frozen)
        candidates = frozen["candidate_ids"]
        transaction(uid, candidates[case], "Buy", "2021-03-25")
        transaction(uid, candidates[10], "Sell", "2021-03-27")
        if case == 0:
            transaction(uid, candidates[0], "Buy", "2021-04-01")
            transaction(uid, "SYN-OUTSIDE-POOL", "Buy", "2021-04-30")
        elif case == 1:
            transaction(uid, candidates[10], "Buy", "2021-04-12")
        elif case == 2:
            transaction(uid, "SYN-OUTSIDE-POOL", "Buy", "2021-04-20")
        else:
            transaction(uid, candidates[0], "Buy", "2021-05-01")
        for offset, arm in enumerate(c.ARMS):
            row = dict(highlights[2 * case + offset], user_id=uid)
            force_error = case == 1 and arm == "A1"
            if force_error:
                row.update(status="error", raw_text=raw_for_assets(frozen, arm, candidates[:10]))
            attempts["records"].append(row)
            valid, _, aliases = c.classify_raw(row, frozen["arms"][arm]["aliases_by_position"])
            ranking = (c.inverse_valid(aliases, frozen["arms"][arm]) if valid else frozen["control_asset_ids"])
            identity = c.sha(c.canonical([uid, arm]))
            native["records"].append({
                **{k: row[k] for k in ("user_id", "arm", "status", "mapping_sha256", "settings_sha256")},
                "identity": identity, "attempt_number": 1, "repaired": False,
                "native_complete": not force_error, "raw_valid": valid, "final_asset_ids": ranking,
                "fallback": None if valid else "deterministic_control",
                "parent_error": "interrupted_completion_unknown_no_retry" if force_error else None,
                "result": {"identity": identity, "raw_text": row["raw_text"], "finish_reason": "stop",
                           "terminal_token_is_eos": True},
            })
    bind_synthetic(inputs, attempts, unused_truth)
    write_csv(directory, "asset_information.csv", ("ISIN", "timestamp", "assetName", "assetCategory"),
              [(asset, "2021-03-01", asset, f"SYN-CAT-{index % 4}") for index, asset in enumerate(all_assets)])
    write_csv(directory, "customer_information.csv", ("customerID", "timestamp"),
              [(uid, "2021-03-01") for uid in users_ids])
    write_csv(directory, "close_prices.csv", ("ISIN", "timestamp", "closePrice"),
              [(asset, "2021-03-01", 1) for asset in all_assets])
    write_csv(directory, "transactions.csv", ("transactionID", "customerID", "ISIN", "transactionType", "timestamp"),
              transactions)
    raw = tuple(c.canonical(obj) for obj in (inputs, attempts, native))
    pins = dict(zip(("inputs", "normalized", "native"), map(c.sha, raw)), contract=contract)
    return raw, pins
