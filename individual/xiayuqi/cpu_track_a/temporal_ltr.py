"""Bounded temporal CPU experiment. No model API, official labels or LLM calls.

Run only under an explicit execution instruction. The input-only bridge remains
unchanged; label loading is a separate, date-restricted function in this module.
"""
import argparse
from collections import Counter
import csv
from datetime import timedelta
import gc
import io
import json
import math
from pathlib import Path
import platform
import sys
import time

from . import input_bridge as b
from . import cpu_references as refs
from .matched_scoring import binary_ndcg10

FEATURES = ("days_since_last_buy", "has_prior_buy", "buy_count_7d",
            "buy_count_30d", "buy_count_90d", "buy_count_lifetime",
            "latest_buy_rank", "category_affinity", "distinct_buyers",
            "pool_normalized_popularity")
SAMPLE_SCHEMA = "chen-history-aware-prompt-v1-proposed"


def sample_users(users, n=200, seed=20261208):
    b.require(len(users) == len(set(users)) >= n, "sample cohort")
    return sorted(users, key=lambda u: (
        b.sha(b.canonical([SAMPLE_SCHEMA, "outcome-blind-sample", seed, u, u])), u))[:n]


def validate_protocol(p):
    b.require([x["name"] for x in p["features"]] == list(FEATURES), "feature contract")
    b.require(p["training_snapshots"] == [
        dict(cutoff="2021-03-01", end_exclusive="2021-04-30"),
        dict(cutoff="2021-05-01", end_exclusive="2021-06-30")], "fixed training windows")
    v = p["validation"]
    b.require((v["cutoff"], v["end_exclusive"]) == ("2021-07-01", "2021-08-30"),
              "fixed development window")
    for w in p["training_snapshots"] + [v]:
        b.require((b.day(w["end_exclusive"]) - b.day(w["cutoff"])).days == 60,
                  "sixty-day window")
        b.require(w["end_exclusive"] <= "2021-09-01", "official-label boundary")
    b.require(all(w["end_exclusive"] <= v["cutoff"] for w in p["training_snapshots"]),
              "training labels overlap validation cutoff")
    b.require(p["learner"]["n_estimators"] == 100 and p["learner"]["n_jobs"] == 4
              and p["learner"]["version"] == "lightgbm==4.6.0", "fixed learner")


def feature_rows(snap, uid, pool, categories):
    """Historical-only numeric rows, in the unmodified Recent-Buy50 order."""
    b.require(pool == b.recent_pool(snap, uid), "candidate-order drift")
    cutoff = snap["cutoff"]
    windows = {d: (b.day(cutoff) - timedelta(days=d)).isoformat() for d in (7, 30, 90)}
    counts = {d: Counter() for d in windows}
    for ts, asset, _ in snap["sequences"][uid]:
        b.require(b.timestamp(ts) < cutoff, "future feature event")
        for d, lower in windows.items():
            if ts[:10] >= lower:
                counts[d][asset] += 1
    ctrl = refs.control_features(pool, snap["history"][uid], categories, snap["popularity"])
    result = []
    for rank, (asset, row) in enumerate(zip(pool, ctrl), 1):
        last = snap["last"][uid].get(asset)
        age = min(3650, (b.day(cutoff) - b.day(last)).days) if last else 3650
        values = [age, int(last is not None), *(counts[d][asset] for d in (7, 30, 90)),
                  snap["history"][uid].get(asset, 0), rank, row["category_affinity"],
                  snap["popularity"][asset], row["normalized_popularity"]]
        b.require(len(values) == 10 and all(math.isfinite(x) for x in values), "feature values")
        result.append(values)
    return result


def rank_values(pool, values):
    b.require(len(pool) == len(values) == len(set(pool)) == 50, "full pool required")
    b.require(all(math.isfinite(float(x)) for x in values), "nonfinite prediction")
    # Recent-Buy50 order is exactly the restricted Latest Buy complete order.
    return [pool[i] for i in sorted(range(50), key=lambda i: (-float(values[i]), i, pool[i]))]


def frequency_scores(rows):
    return [row[1] / (1 + row[0]) + .05 * math.log1p(row[3]) for row in rows]


def read_truth(path, *, expected_sha256, cutoff, end_exclusive, users, eligible):
    """Project only one permitted development-label window; full-universe truth."""
    b.require((b.day(end_exclusive) - b.day(cutoff)).days == 60 and
              end_exclusive <= "2021-09-01", "forbidden label scope")
    raw = Path(path).read_bytes()
    b.require(b.sha(raw) == expected_sha256, "label source hash mismatch")
    reader = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    header = next(reader)
    b.require(len(header) == len(set(header)) and set(b.FIELDS["transactions.csv"]) <= set(header),
              "label source header")
    ti = header.index("timestamp")
    truth, seen = {u: set() for u in users}, set()
    for values in reader:
        b.require(len(values) == len(header), "label row width")
        day = values[ti][:10]
        if not cutoff <= day < end_exclusive:
            continue  # No IDs/type/numeric target parsing outside this window.
        b.timestamp(values[ti])
        key = tuple(values)
        if key in seen:
            continue
        seen.add(key)
        row = dict(zip(header, values))
        if int(row["transactionID"]) < 0:
            continue
        if (row["transactionType"] == "Buy" and row["customerID"] in truth
                and row["ISIN"] in eligible):
            truth[row["customerID"]].add(row["ISIN"])
    return {u: sorted(truth[u]) for u in users}


def peak_rss_bytes():
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes
        class Counters(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
                (n, ctypes.c_size_t) for n in ("peak", "working", "quota_peak_paged",
                    "quota_paged", "quota_peak_nonpaged", "quota_nonpaged", "page", "peak_page")]
        c = Counters(); c.cb = ctypes.sizeof(c)
        kernel = ctypes.windll.kernel32
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        memory_info = ctypes.windll.psapi.GetProcessMemoryInfo
        memory_info.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
        memory_info.restype = wintypes.BOOL
        b.require(memory_info(kernel.GetCurrentProcess(),
                  ctypes.byref(c), c.cb), "memory query failed")
        return c.peak
    import resource
    return int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024))


def run(args):
    # Optional isolated --target installation; never change global dependencies.
    if args.package_dir:
        sys.path.insert(0, str(Path(args.package_dir).resolve()))
    import numpy as np
    import lightgbm as lgb
    b.require(lgb.__version__ == "4.6.0", "learner version mismatch")
    protocol_raw = Path(args.protocol).read_bytes()
    b.require(b.sha(protocol_raw) == args.protocol_sha256, "external protocol pin")
    protocol = json.loads(protocol_raw); validate_protocol(protocol)
    output = Path(args.output_dir)
    output.mkdir(exist_ok=False, parents=False)
    def write(name, value):
        raw = b.canonical(value); (output / name).write_bytes(raw); return b.sha(raw)
    write("PROTOCOL.json", protocol)
    write("AUTHORIZATION.json", dict(reference="Yuqi current chat: directly run CPU models, previous division",
          scope="March+May CPU fit and July development; Chen owns LLM; no September labels"))
    source_names = ("temporal_ltr.py", "input_bridge.py", "cpu_references.py", "matched_scoring.py")
    write("SOURCE-PINS.json", {n: b.sha(Path(__file__).with_name(n).read_bytes()) for n in source_names})
    journal = []
    def checkpoint(stage, **fields):
        rss = peak_rss_bytes()
        journal.append(dict(stage=stage, peak_rss_bytes=rss, **fields))
        write("PROGRESS.json", journal)
        print(json.dumps(journal[-1]), flush=True)
        b.require(rss <= protocol["budgets"]["peak_rss_gib"] * 2**30, "memory cap exceeded")
    root = Path(__file__).resolve().parents[3]
    pins = json.loads((root / "outputs/may-cpu-handoff-20261208-v1/configuration.json").read_bytes())["source_pins"]
    paths = {name: Path(args.data_dir) / name for name in pins}
    old = json.loads((root / "outputs/g0-g1-private-aggregate-audit-20261205/extracted/original/g0/aggregate.json").read_bytes())
    oldhash = lambda x: b.sha(json.dumps(x, sort_keys=True, separators=(",", ":")).encode())
    expected_windows = {w["cutoff"]: w for w in old["windows"]}
    datasets, snapshot_reports = [], []
    start = time.monotonic()
    try:
        for index, window in enumerate(protocol["training_snapshots"] + [protocol["validation"]]):
            cutoff = window["cutoff"]
            data, receipts = b.read_sources(paths, cutoff=cutoff, expected_sha256=pins)
            snap = b.snapshot_inputs(data, cutoff=cutoff)
            expected = expected_windows[cutoff]
            b.require(oldhash(snap["users"]) == expected["cohort_sha256"] and
                      oldhash(snap["eligible"]) == expected["eligible_universe_sha256"], "G0 population mismatch")
            categories = refs.categories_asof(refs.read_categories(paths["asset_information.csv"],
                         cutoff=cutoff, expected_sha256=pins["asset_information.csv"]), cutoff)
            users = snap["users"]
            x = np.empty((len(users) * 50, 10), dtype=np.float32)
            pools, rf_orders = [], []
            for i, uid in enumerate(users):
                pool = b.recent_pool(snap, uid)
                rows = feature_rows(snap, uid, pool, categories)
                x[i*50:(i+1)*50] = rows
                pools.append(pool)
                rf_orders.append(rank_values(pool, frequency_scores(rows)))
            # Input membership / numeric features and July200 package seal BEFORE labels.
            manifest = dict(cutoff=cutoff, end_exclusive=window["end_exclusive"],
                users=users, eligible=snap["eligible"], source_receipts=receipts,
                features=FEATURES, cohort_sha256=oldhash(users), universe_sha256=oldhash(snap["eligible"]),
                ordered_pools_sha256=b.sha(b.canonical(pools)),
                feature_bytes_sha256=b.sha(x.tobytes()), groups=len(users), rows=len(x))
            write(f"snapshot-{index}-inputs.json", manifest)
            np.save(output / f"features-{index}.npy", x, allow_pickle=False)
            if index == 2:
                sample = sample_users(users, n=window["llm_sample"], seed=window["seed"])
                bundle = b.build_bundle(data, receipts, cutoff=cutoff, selected_users=sample,
                     expected_cohort_sha256=expected["cohort_sha256"],
                     expected_universe_sha256=expected["eligible_universe_sha256"])
                write("july200-inputs.json", bundle)
                write("july200-sample.json", dict(users=sample, seed=window["seed"],
                     label_access_before_sample=False, cutoff=cutoff))
            del snap, data, categories
            gc.collect()
            checkpoint("features_sealed_before_labels", cutoff=cutoff, users=len(users), rows=len(x))
            truth = read_truth(paths["transactions.csv"], expected_sha256=pins["transactions.csv"],
                      cutoff=cutoff, end_exclusive=window["end_exclusive"], users=users,
                      eligible=set(manifest["eligible"]))
            write(f"truth-{index}.json", truth)
            y = np.array([int(asset in set(truth[u])) for u, pool in zip(users, pools) for asset in pool], dtype=np.uint8)
            np.save(output / f"labels-{index}.npy", y, allow_pickle=False)
            nonempty = sum(bool(t) for t in truth.values())
            report = dict(cutoff=cutoff, end_exclusive=window["end_exclusive"], users=len(users),
                eligible_assets=len(manifest["eligible"]), rows=len(x), nonempty_truth_users=nonempty,
                target_pairs=sum(map(len, truth.values())), candidate_positive_rows=int(y.sum()),
                all_zero_candidate_groups=int((y.reshape(-1, 50).sum(axis=1) == 0).sum()),
                population_matches_g0=True)
            snapshot_reports.append(report)
            datasets.append(dict(x=x, y=y, users=users, pools=pools, truth=truth, rf=rf_orders))
            checkpoint("snapshot_built", **report)
        build_seconds = time.monotonic() - start
        b.require(build_seconds <= protocol["budgets"]["build_wall_seconds"], "build timeout")
        checkpoint("build_complete", seconds=build_seconds)
        write("FIT-STARTED.json", dict(fits=1, protocol_sha256=args.protocol_sha256))
        t = time.monotonic()
        train_x = np.concatenate([d["x"] for d in datasets[:2]])
        train_y = np.concatenate([d["y"] for d in datasets[:2]])
        params = dict(protocol["learner"]); params.pop("version")
        model = lgb.LGBMRanker(**params)
        model.fit(train_x, train_y, group=[50] * (len(train_y)//50), feature_name=list(FEATURES))
        fit_seconds = time.monotonic() - t
        model.booster_.save_model(str(output / "lightgbm-model.txt"))
        b.require(fit_seconds <= protocol["budgets"]["fit_wall_seconds"], "fit timeout")
        checkpoint("fit_complete", seconds=fit_seconds, trees=model.booster_.num_trees(), fits=1)
        del train_x, train_y
        gc.collect()
        t = time.monotonic()
        val = datasets[2]; pred = model.predict(val["x"], num_iteration=100)
        metrics = {m: [] for m in protocol["selection"]["cpu_order"]}
        sample_indices = {u: i for i, u in enumerate(val["users"]) if u in set(sample)}
        crosschecks = 0
        from third_party.teacher_far_trans.starter import ndcg10 as teacher_ndcg10
        with (output / "july-cpu-full50.jsonl").open("w", encoding="utf-8", newline="\n") as stream:
            for i, (uid, pool) in enumerate(zip(val["users"], val["pools"])):
                orders = dict(restricted_latest_buy=pool, recency_frequency=val["rf"][i],
                              lightgbm=rank_values(pool, pred[i*50:(i+1)*50]))
                for method, order in orders.items():
                    score = binary_ndcg10(order[:10], set(val["truth"][uid]))
                    b.require(score == teacher_ndcg10(order[:10], set(val["truth"][uid])), "teacher metric mismatch")
                    metrics[method].append(score); crosschecks += 1
                stream.write(b.canonical(dict(user_id=uid, pool_sha256=b.sha(b.canonical(pool)),
                    full_rankings=orders)).decode())
        def summarize(indices):
            nonempty = [i for i in indices if val["truth"][val["users"][i]]]
            return {m: dict(users=len(indices), nonempty_truth_users=len(nonempty),
                all_user_mean=sum(values[i] for i in indices)/len(indices),
                nonempty_mean=sum(values[i] for i in nonempty)/len(nonempty) if nonempty else None)
                for m, values in metrics.items()}
        full_metrics = summarize(list(range(len(val["users"]))))
        chosen = protocol["selection"]["cpu_order"][0]
        for m in protocol["selection"]["cpu_order"][1:]:
            if full_metrics[m]["all_user_mean"] > full_metrics[chosen]["all_user_mean"] + 1e-12:
                chosen = m
        validation_seconds = time.monotonic() - t
        b.require(validation_seconds <= protocol["budgets"]["cpu_validation_wall_seconds"], "validation timeout")
        checkpoint("validation_complete", seconds=validation_seconds, selected_cpu=chosen)
        write("PRIVATE-PER-USER.json", dict(users=val["users"], scores=metrics))
        # Per-user sample is ordered by the sealed outcome-blind selection.
        write("july200-cpu-metrics.json", summarize([sample_indices[u] for u in sample]))
        result = dict(schema="bounded-temporal-cpu-result-v1", status="complete", fits=1,
            training=snapshot_reports[:2], validation=snapshot_reports[2],
            full_july_metrics=full_metrics, july200_metrics=summarize([sample_indices[u] for u in sample]),
            selected_cpu=chosen, llm_calls=0, official_labels_used=False,
            source_protocol_sha256=args.protocol_sha256, build_seconds=build_seconds,
            fit_seconds=fit_seconds, validation_seconds=validation_seconds,
            peak_rss_bytes=peak_rss_bytes(), teacher_formula_exact_checks=crosschecks,
            learner=dict(version=lgb.__version__, trees=model.booster_.num_trees(), params=params),
            model_sha256=b.sha((output/"lightgbm-model.txt").read_bytes()),
            july_input_manifest_sha256=bundle["manifest_sha256"],
            scope="exposed July development, not new official FKN evaluation; no LLM gain tested")
        write("RESULT.json", result)
        files = {str(f.relative_to(output)): dict(bytes=f.stat().st_size, sha256=b.sha(f.read_bytes()))
                 for f in output.iterdir() if f.is_file() and f.name != "INVENTORY.json"}
        write("INVENTORY.json", files)
        print(json.dumps(result), flush=True)
    except BaseException as exc:
        write("FAILURE.json", dict(error=type(exc).__name__, detail=str(exc), retry=False))
        raise


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--data-dir", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--package-dir")
    run(parser.parse_args())


if __name__ == "__main__":
    main()
