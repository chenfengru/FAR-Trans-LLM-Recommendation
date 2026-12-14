"""Portable CPU preparation, optional training and prediction. Never evaluates."""
import argparse
import json
import math
from pathlib import Path
import time

from .common import (canonical, fresh_directory, identifiers, read_pinned,
    read_sealed, require, seal, sha, source_view, strict_json, write_new)
from individual.xiayuqi.cpu_track_a import input_bridge as b, cpu_references as refs
from individual.xiayuqi.cpu_track_a import temporal_ltr as temporal

CONFIG = Path(__file__).with_name('cpu-v1.json')
SOURCES = ['individual/xiayuqi/cpu_track_a/' + n for n in
           ('input_bridge.py', 'cpu_references.py', 'temporal_ltr.py', 'matched_scoring.py')]
WINDOWS = (('2021-03-01', '2021-04-30'), ('2021-05-01', '2021-06-30'))


def configuration(path, expected):
    raw = read_pinned(path, expected); c = strict_json(raw)
    require(c['schema'] == 'portable-cpu-v1' and c['features'] == list(temporal.FEATURES), "CPU schema/features")
    require(tuple(tuple(w) for w in c['training_windows']) == WINDOWS, "fixed March+May windows")
    require(c['learner']['version'] == 'lightgbm==4.6.0' and c['learner']['n_estimators'] == 100
            and c['learner']['n_jobs'] == 4, "fixed learner contract")
    require(set(c['source_sha256']) == set(b.FIELDS), "four source pins required")
    recorded = strict_json(Path(__file__).with_name("experiment_settings.json").read_bytes())["cpu"]["learner"]
    require(c["learner"] == recorded, "frozen learner parameter drift")
    observed = source_view(SOURCES)
    require({p: v['lf_view_sha256'] for p, v in observed.items()} == c['implementation_lf_sha256'],
            "portable implementation LF-view mismatch")
    return c


def prepare(config, data_dir, cutoff, users_file=None, users_sha256=None):
    """Historical-only reader and exact original feature functions, no truth access."""
    b.day(cutoff)
    paths = {name: Path(data_dir) / name for name in config['source_sha256']}
    data, receipts = b.read_sources(paths, cutoff=cutoff, expected_sha256=config['source_sha256'])
    snap = b.snapshot_inputs(data, cutoff=cutoff)
    users = snap['users']
    if users_file is not None:
        users = read_pinned(users_file, users_sha256).decode('utf-8-sig').splitlines()
    identifiers(users)
    require(set(users) <= set(snap['users']), "users not in historical warm cohort")
    categories = refs.categories_asof(refs.read_categories(paths['asset_information.csv'],
        cutoff=cutoff, expected_sha256=config['source_sha256']['asset_information.csv']), cutoff)
    pools, features = [], []
    for uid in users:
        pool = b.recent_pool(snap, uid)
        pools.append({'user_id': uid, 'ordered_candidates': pool})
        features.append(temporal.feature_rows(snap, uid, pool, categories))
    bundle = dict(schema='portable-cpu-inputs-v1', cutoff=cutoff, users=users,
        eligible=snap['eligible'], features=features, pools=pools,
        feature_names=list(temporal.FEATURES), source_receipts=receipts,
        ordered_pools_sha256=sha(canonical([p['ordered_candidates'] for p in pools])),
        source_lf_identity=source_view(SOURCES), labels_parsed=False)
    validate_inputs(bundle)
    return bundle


def validate_inputs(bundle):
    require(bundle['schema'] == 'portable-cpu-inputs-v1' and bundle['labels_parsed'] is False,
            "input-only schema required")
    b.day(bundle['cutoff']); users = bundle['users']; identifiers(users)
    assets = identifiers(bundle['eligible'])
    require(bundle['feature_names'] == list(temporal.FEATURES), "feature order")
    require(len(users) == len(bundle['pools']) == len(bundle['features']), "input coverage")
    for uid, p, rows in zip(users, bundle['pools'], bundle['features']):
        require(uid == p['user_id'] and identifiers(p['ordered_candidates'], 50) <= assets, "pool alignment")
        require(type(rows) is list and len(rows) == 50 and all(type(row) is list and len(row) == 10
            and all(type(v) in (float, int) and math.isfinite(v) for v in row) for row in rows), "feature matrix")
    require(bundle['ordered_pools_sha256'] == sha(canonical([p['ordered_candidates'] for p in bundle['pools']])),
            "ordered pool seal mismatch")
    return bundle


def read_inputs(path, expected):
    return validate_inputs(strict_json(read_sealed(path, expected)['inputs.json']))


def check_sources(bundle, config):
    receipts = bundle.get('source_receipts')
    require(isinstance(receipts, dict) and set(receipts) == set(config['source_sha256'])
            and all(isinstance(r, dict) and r.get('sha256') == config['source_sha256'][name]
                    for name, r in receipts.items()), "input source bindings")


def train(config, bundles, data_dir, *, engine=None):
    """Explicit training operation, fixed two windows, no validation/official scoring."""
    require(len(bundles) == 2 and tuple(x['cutoff'] for x in bundles) == tuple(w[0] for w in WINDOWS),
            "training only accepts March+May historical inputs")
    for bundle in bundles:
        validate_inputs(bundle)
        check_sources(bundle, config)
    import numpy as np
    if engine is None:
        import lightgbm as engine
    require(engine.__version__ == '4.6.0', "LightGBM version mismatch")
    x, y = [], []
    for bundle, (cutoff, end) in zip(bundles, WINDOWS):
        truth = temporal.read_truth(Path(data_dir) / 'transactions.csv',
            expected_sha256=config['source_sha256']['transactions.csv'], cutoff=cutoff,
            end_exclusive=end, users=bundle['users'], eligible=set(bundle['eligible']))
        for uid, p, rows in zip(bundle['users'], bundle['pools'], bundle['features']):
            x.extend(rows); y.extend(int(a in truth[uid]) for a in p['ordered_candidates'])
    params = dict(config['learner']); params.pop('version')
    model = engine.LGBMRanker(**params)
    model.fit(np.asarray(x, dtype=np.float32), np.asarray(y, dtype=np.uint8),
              group=[50] * (len(y)//50), feature_name=list(temporal.FEATURES))
    require(model.booster_.num_trees() == 100, "100-tree contract")
    return model.booster_


def predict(bundle, model):
    validate_inputs(bundle)
    require(model.feature_name() == list(temporal.FEATURES) and model.num_trees() == 100,
            "Booster feature/tree mismatch")
    import numpy as np
    x = np.asarray([row for rows in bundle['features'] for row in rows], dtype=np.float32)
    values = np.asarray(model.predict(x, num_iteration=100, num_threads=4))
    require(values.shape == (len(bundle['users'])*50,) and np.isfinite(values).all(), "prediction values")
    return [{'user_id': uid, 'ranking': temporal.rank_values(p['ordered_candidates'], values[i*50:(i+1)*50])}
            for i, (uid, p) in enumerate(zip(bundle['users'], bundle['pools']))]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, default=CONFIG)
    parser.add_argument('--config-sha256', required=True)
    sub = parser.add_subparsers(dest='operation', required=True)
    p = sub.add_parser('prepare')
    p.add_argument('--data-dir', type=Path, required=True); p.add_argument('--cutoff', required=True)
    p.add_argument('--users-file', type=Path); p.add_argument('--users-sha256')
    p.add_argument('--output', type=Path, required=True)
    t = sub.add_parser('train')
    t.add_argument('--inputs', nargs=2, type=Path, required=True)
    t.add_argument('--input-pins', nargs=2, required=True)
    t.add_argument('--data-dir', type=Path, required=True); t.add_argument('--output', type=Path, required=True)
    t.add_argument('--authorize-training', action='store_true')
    q = sub.add_parser('predict')
    q.add_argument('--inputs', type=Path, required=True); q.add_argument('--input-pin', required=True)
    q.add_argument('--model', type=Path, required=True); q.add_argument('--model-sha256', required=True)
    q.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv); c = configuration(args.config, args.config_sha256)
    if args.operation == 'train':
        require(args.authorize_training, "training requires a separate actual execution instruction and explicit flag")
        bundles = [read_inputs(p, h) for p, h in zip(args.inputs, args.input_pins)]
        require(tuple(b['cutoff'] for b in bundles) == tuple(w[0] for w in WINDOWS), "training cutoff scope")
    started = time.monotonic()
    with fresh_directory(args.output) as out:
        write_new(out / 'CONFIG.json', canonical(c))
        if args.operation == 'prepare':
            bundle = prepare(c, args.data_dir, args.cutoff, args.users_file, args.users_sha256)
            write_new(out / 'inputs.json', canonical(bundle))
            receipt = dict(users=len(bundle['users']), feature_rows=50*len(bundle['users']), labels_parsed=False)
        elif args.operation == 'train':
            model = train(c, bundles, args.data_dir)
            model.save_model(str(out / 'model.txt'))
            receipt = dict(fits=1, model_sha256=sha((out / 'model.txt').read_bytes()),
                           training_windows=WINDOWS, official_labels_used=False)
        else:
            bundle = read_inputs(args.inputs, args.input_pin)
            check_sources(bundle, c)
            read_pinned(args.model, args.model_sha256)
            import lightgbm as lgb
            require(lgb.__version__ == '4.6.0', "LightGBM version mismatch")
            model = lgb.Booster(model_file=str(args.model))
            rows = predict(bundle, model)
            write_new(out / 'rankings.full50.jsonl', b''.join(canonical(r) for r in rows))
            write_new(out / 'pools.json', canonical(bundle['pools']))
            write_new(out / 'users.json', canonical(bundle['users']))
            write_new(out / 'eligible.json', canonical(bundle['eligible']))
            receipt = dict(users=len(rows), prediction_passes=1, fits=0, model_sha256=args.model_sha256)
        receipt.update(schema='portable-cpu-operation-v1', operation=args.operation,
            config_sha256=args.config_sha256, elapsed_seconds=time.monotonic()-started,
            evaluator_calls=0, llm_calls=0, source_identity=source_view(SOURCES))
        write_new(out / 'RECEIPT.json', canonical(receipt)); inventory = seal(out)
    print(json.dumps({'inventory_sha256': inventory, 'operation': args.operation, 'evaluator_calls': 0}))


if __name__ == '__main__':
    main()
