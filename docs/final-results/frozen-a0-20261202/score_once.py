"""One authorized frozen-run evaluation, with independent truth and official cross-check."""
import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
WORKSPACE = ROOT.parent.parent
PACKAGE = WORKSPACE / 'session/s4/FAR_Trans_FKN_Final'
DATA = WORKSPACE / 'data/final-official-lf-20261128'
RUN = ROOT / 'extracted/original/a0-official-20261201-run01'

def sha(path):
    hasher = hashlib.sha256()
    with path.open('rb') as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b''):
            hasher.update(block)
    return hasher.hexdigest()
def load(path):
    return json.loads(path.read_bytes())
def save(name, value):
    with (ROOT / name).open('x', encoding='utf-8') as handle:
        json.dump(value, handle, indent=2)
        handle.write('\n')
def rows(path):
    with path.open(encoding='utf-8-sig', newline='') as handle:
        yield from csv.DictReader(handle)

assert load(ROOT / 'acceptance-receipt.json')['status'] == 'PASS'
assert not (ROOT / 'scoring-started.json').exists(), 'Single scoring pass already started'
pins = {'protocol.json': '350165674ae34fbc8cad25051ee86eeae5930690bd96b4f6c65b6ef0af8e629d',
        'users.txt': '22e733966f672916d07dcdf84820c68638419240c9ceab35b8fae146610d9393',
        'fkn_final_evaluate.py': 'f1d0db35c230da6630ed66a3005d1c8efd47f5bc0c5c2a2b41cbace205f76e1e',
        'far_trans_starter/starter.py': 'c19b21adeb824737d09835fb5b8818e2d310fee83e5af909eaf8897ea1705b24'}
for name, pin in pins.items():
    assert sha(PACKAGE / name) == pin, 'official package byte pin: ' + name
protocol = load(PACKAGE / 'protocol.json')
for name, pin in protocol['source_sha256'].items():
    assert sha(DATA / name) == pin, 'official data byte pin: ' + name
assert sha(RUN / 'predictions.csv') == 'ede798712ca54bb17e845c758f356561b4028f32dedc5347edef353a2b16dcfb'
users = [line.strip() for line in (PACKAGE / 'users.txt').read_text(encoding='utf-8').splitlines() if line.strip()]
assert len(users) == len(set(users)) == 500
save('scoring-started.json', {'authorized': True, 'single_pass': True, 'package_hashes': pins,
                            'data_hashes': protocol['source_sha256'], 'no_inference': True})
try:
    # Independent implementation: no starter/evaluator imports and no pool-limited truth.
    cutoff, end = protocol['cutoff'], protocol['end_exclusive']
    def snapshots(name, identifier):
        selected = {}
        for row in rows(DATA / name):
            if row['timestamp'][:10] >= cutoff:
                continue
            old = selected.get(row[identifier])
            if old is None or old['timestamp'] < row['timestamp']:
                selected[row[identifier]] = row
        return selected
    assets = snapshots('asset_information.csv', 'ISIN')
    profiles = snapshots('customer_information.csv', 'customerID')
    priced = {row['ISIN'] for row in rows(DATA / 'close_prices.csv')
              if row['timestamp'][:10] < cutoff and float(row['closePrice']) > 0}
    eligible = set(assets) & priced
    assert len(eligible) == 785 and set(users) <= set(profiles)
    relevant = {user: set() for user in users}
    historical = set()
    seen = set()
    excluded = Counter()
    for row in rows(DATA / 'transactions.csv'):
        key = tuple(sorted(row.items()))
        if key in seen:
            excluded['exact_duplicate_rows'] += 1
            continue
        seen.add(key)
        if int(row['transactionID']) < 0:
            excluded['reconstructed_initial_position_rows'] += 1
            continue
        if row['transactionType'] != 'Buy' or row['ISIN'] not in eligible:
            continue
        user = row['customerID']
        if user not in relevant:
            continue
        day = row['timestamp'][:10]
        if day < cutoff:
            historical.add(user)
        elif cutoff <= day < end:
            relevant[user].add(row['ISIN'])
    del seen
    assert historical == set(users)
    assert sum(bool(items) for items in relevant.values()) == 71
    controls = [json.loads(line) for line in (WORKSPACE / 'outputs/final-original-asset-inputs-20261130/control.jsonl').read_bytes().splitlines()]
    assert [row['user_id'] for row in controls] == users
    control_path = ROOT / 'frozen-control-top10.csv'
    with control_path.open('x', encoding='utf-8', newline='') as handle:
        writer = csv.writer(handle)
        writer.writerow(['method', 'user_id', 'rank', 'ISIN'])
        for row in controls:
            assert row['control_top10'] == row['control_order'][:10]
            for rank, asset in enumerate(row['control_top10'], 1):
                writer.writerow(['frozen_control', row['user_id'], rank, asset])
    paths = {'final_qwen3_feature_only': RUN / 'predictions.csv', 'frozen_control': control_path}
    metrics = {}
    per_user = {}
    for method, path in paths.items():
        rankings = defaultdict(dict)
        for row in rows(path):
            assert row['method'] == method and row['user_id'] in relevant and row['ISIN'] in eligible
            rank = int(row['rank'])
            assert 1 <= rank <= 10 and rank not in rankings[row['user_id']]
            rankings[row['user_id']][rank] = row['ISIN']
        assert set(rankings) == set(users)
        values = []
        for user in users:
            ranking = rankings[user]
            assert set(ranking) == set(range(1, 11)) and len(set(ranking.values())) == 10
            truth = relevant[user]
            ideal = sum(1 / math.log2(rank + 1) for rank in range(1, min(10, len(truth)) + 1))
            dcg = sum(1 / math.log2(rank + 1) for rank in range(1, 11) if ranking[rank] in truth)
            score = dcg / ideal if ideal else 0.0
            values.append({'user_id': user, 'relevant_count': len(truth), 'ndcg_at_10': score})
        metrics[method] = {'users': 500, 'nonempty_truth_users': 71, 'empty_truth_users': 429,
                           'ndcg_at_10': sum(r['ndcg_at_10'] for r in values) / 500,
                           'ndcg_at_10_nonempty': sum(r['ndcg_at_10'] for r in values if r['relevant_count']) / 71}
        per_user[method] = values
        save(method + '-private-per-user.json', values)
    save('independent-metrics.json', {'methods': metrics, 'excluded_rows': dict(excluded)})
    save('private-truth.json', {user: sorted(items) for user, items in relevant.items()})
    commands = []
    for method, path in paths.items():
        command = [sys.executable, '-B', str(PACKAGE / 'fkn_final_evaluate.py'), '--data-dir', str(DATA),
                   '--predictions', str(path), '--method', method]
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        commands.append({'argv': command, 'returncode': result.returncode})
        assert result.returncode == 0, 'official evaluator failed; private stderr withheld'
        official = json.loads(result.stdout)
        save(method + '-official-evaluator.json', official)
        assert official['metrics'] == metrics[method], 'independent/official metric disagreement'
        assert official['excluded_rows'] == dict(excluded), 'exclusion accounting disagreement'
    save('scoring-commands.json', commands)
    save('scoring-receipt.json', {'status': 'PASS', 'single_independent_pass_per_method': True,
         'single_official_crosscheck_per_method': True, 'exact_aggregate_agreement': True,
         'truth_universe': 'all 785 eligible assets; IDCG not restricted to candidate pool',
         'interval': '[2021-09-01,2021-10-31)', 'empty_truth_retained': 429,
         'methods': metrics, 'excluded_rows': dict(excluded),
         'control_projection': 'unchanged saved control_top10 extracted to separate CSV; no rebuilding',
         'control_csv_sha256': sha(control_path), 'llm_predictions_sha256': sha(RUN / 'predictions.csv')})
    print(json.dumps({'status': 'PASS', 'metrics': metrics, 'exact_official_agreement': True}, indent=2))
except Exception as error:
    save('scoring-blocker.json', {'status': 'STOP', 'exception_type': type(error).__name__, 'reason': str(error),
                                'do_not_rerun_automatically': True})
    raise
