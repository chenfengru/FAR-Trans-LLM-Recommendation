"""Historical-only candidate audit. No model, official cohort or saved scores."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import date, timedelta, datetime, timezone
import hashlib
import io
import json
import math
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
import zipfile

from third_party.teacher_far_trans import starter

GLOBAL_END = '2021-09-01'
WINDOWS = ('2021-03-01', '2021-05-01', '2021-07-01')
NAMES = ('asset_information.csv', 'customer_information.csv', 'close_prices.csv', 'transactions.csv')
DATA_PINS = {
    'transactions.csv':'358871fa1311a802799df86e56c3d633513566965b01412d058e0f8fbe6cd54b',
    'asset_information.csv':'33f9897b14087068fba53a0bc9e24a0031b096bd3ad3e977e534153f29b7a590',
    'customer_information.csv':'c4ad52ebca90e32bf3df5eb64f362b7a3437b77d978b22627cc46927fe7064af',
    'close_prices.csv':'6ba1fe8390b31dfb3ab4e3e824910f9e8da4684cb6074cdb82eb6422a323656d',
}
OFFICIAL_STARTER_SHA = 'c19b21adeb824737d09835fb5b8818e2d310fee83e5af909eaf8897ea1705b24'
OFFICIAL_EVALUATOR_SHA = 'f1d0db35c230da6630ed66a3005d1c8efd47f5bc0c5c2a2b41cbace205f76e1e'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def end_day(cutoff):
    return (date.fromisoformat(cutoff)+timedelta(days=60)).isoformat()


def validate_schedule():
    require(all(end_day(c) <= WINDOWS[2] for c in WINDOWS[:2]), 'training labels cross validation cutoff')
    require(end_day(WINDOWS[2]) < GLOBAL_END, 'validation labels cross official boundary')


def read_historical(path):
    """Date-gate before reading user, asset, event or numeric fields.

    Full raw bytes are hashed for identity. CSV decoding sees fields, but rows at
    or after September are discarded based only on timestamp before consumers.
    The process never builds official-window label objects.
    """
    require(path.name in NAMES and not path.is_symlink(), 'source not allowlisted')
    raw = path.read_bytes()
    reader = csv.reader(io.StringIO(raw.decode('utf-8-sig'), newline=''))
    header = next(reader)
    require(len(header) == len(set(header)) and 'timestamp' in header, 'invalid CSV header')
    time_index = header.index('timestamp')
    records = []
    for values in reader:
        require(len(values) == len(header), 'CSV row width mismatch')
        day = values[time_index][:10]
        require(date.fromisoformat(day).isoformat() == day, 'invalid timestamp')
        if day >= GLOBAL_END:
            continue
        records.append(dict(zip(header, values)))
    require(bool(records), 'no historical records')
    days = [r['timestamp'][:10] for r in records]
    return records, dict(sha256=sha(raw), size_bytes=len(raw), columns=header,
                        retained_rows=len(records), min_retained_day=min(days), max_retained_day=max(days))


def prepare_transactions(rows):
    seen, clean, excluded = set(), [], Counter()
    for row in rows:
        # Full-row exact duplicate policy, before the negative-ID exclusion.
        key = tuple(sorted(row.items()))
        if key in seen:
            excluded['exact_duplicate_rows'] += 1
            continue
        seen.add(key)
        if int(row['transactionID']) < 0:
            excluded['reconstructed_initial_position_rows'] += 1
            continue
        clean.append(row)
    return clean, dict(excluded)


def snapshot(data, cutoff):
    end = end_day(cutoff)
    require(end < GLOBAL_END, 'window crosses official boundary')
    def latest(rows, key):
        result = {}
        for row in rows:
            if row['timestamp'][:10] >= cutoff:
                continue
            prior = result.get(row[key])
            if prior is None or row['timestamp'] > prior['timestamp']:
                result[row[key]] = row
        return result
    assets = latest(data['asset_information.csv'], 'ISIN')
    profiles = latest(data['customer_information.csv'], 'customerID')
    priced = set()
    for row in data['close_prices.csv']:
        if row['timestamp'][:10] >= cutoff:
            continue
        value = float(row['closePrice'])
        require(math.isfinite(value), 'invalid close price')
        if value > 0:
            priced.add(row['ISIN'])
    assets = {key:row for key,row in assets.items() if key in priced}
    history, truth, last_buy = defaultdict(Counter), defaultdict(set), defaultdict(dict)
    before_days, target_days = [], []
    for row in data['transactions.csv']:
        day = row['timestamp'][:10]
        if day >= end:
            continue
        if day < cutoff:
            before_days.append(day)
        else:
            target_days.append(day)
        if row['transactionType'] != 'Buy' or row['ISIN'] not in assets:
            continue
        uid, asset = row['customerID'], row['ISIN']
        if day < cutoff:
            history[uid][asset] += 1
            last_buy[uid][asset] = max(last_buy[uid].get(asset, day), day)
        else:
            truth[uid].add(asset)
    users = sorted(uid for uid in profiles if history.get(uid))
    require(len(assets) >= 50 and bool(users), 'insufficient warm users or eligible assets')
    # Sufficiency is descriptive, not a sample-size/power claim.
    require(before_days and min(before_days) < cutoff, 'no historical transaction coverage')
    require(target_days and min(target_days) < end and max(target_days) >=
            (date.fromisoformat(end)-timedelta(days=7)).isoformat(), 'target coverage not demonstrated through final week')
    return dict(assets=assets, profiles=profiles, history=history, truth=truth,
                last_buy=last_buy, users=users, coverage=dict(
                    historical_transaction_start=min(before_days), historical_transaction_end=max(before_days),
                    target_transaction_start=min(target_days), target_transaction_end=max(target_days),
                    profiles_asof=len(profiles), warm_users=len(users), eligible_assets=len(assets)))


def unique_prefix(orders, budget):
    chosen, seen = [], set()
    for order in orders:
        for asset in order:
            if asset not in seen:
                chosen.append(asset)
                seen.add(asset)
                if len(chosen) == budget:
                    return chosen
    return chosen


def balanced_union(orders, budget):
    """Round-robin originals; CBF, recent, repeat; skip duplicates, no labels."""
    interleaved = [[order[i] for order in orders if i < len(order)]
                   for i in range(max(map(len, orders)))]
    return unique_prefix(interleaved, budget)


def candidates_for(history, last, features, popularity, budget=50):
    scores = starter.content_scores(history, features)
    cold = not history or not any(scores.values())
    if cold:
        scores = popularity
    cbf = starter.order(scores)
    pop = starter.order(popularity)
    recent = sorted(last, key=lambda asset:(-date.fromisoformat(last[asset]).toordinal(), asset))
    repeat = sorted(history, key=lambda asset:(-history[asset], -date.fromisoformat(last[asset]).toordinal(), asset))
    recent_pool = unique_prefix([recent, pop], budget)
    repeat_pool = unique_prefix([repeat, pop], budget)
    pools = dict(cbf50=cbf[:budget], recent_buy50=recent_pool, repeat_buy50=repeat_pool,
                 union50=balanced_union([cbf, recent_pool, repeat_pool], budget))
    latest_buy10 = unique_prefix([recent, pop], 10)
    return pools, cbf, latest_buy10, cold


def oracle_ndcg(pool, truth):
    # Full-universe truth in IDCG; never candidate-restricted normalization.
    if not truth:
        return 0.0
    hits = min(10, len(set(pool) & truth))
    discount = lambda n: sum(1/math.log2(i+2) for i in range(n))
    return discount(hits)/discount(min(10,len(truth)))


class Totals:
    def __init__(self):
        self.users = self.nonempty = self.truth_total = self.hit_total = 0
        self.hit_users = self.full_rankings = 0
        self.recalls = self.oracle = self.ndcg = 0.0
        self.counts = Counter()
    def add(self, pool, ranked, truth):
        require(len(pool) == len(set(pool)), 'duplicate candidates')
        require(len(ranked) == len(set(ranked)) and set(ranked) <= set(pool), 'invalid ranking')
        hits = len(set(pool)&truth)
        self.users += 1;self.nonempty += bool(truth);self.truth_total += len(truth);self.hit_total += hits
        self.hit_users += hits > 0;self.full_rankings += len(ranked) == 10
        self.recalls += hits/len(truth) if truth else 0
        self.oracle += oracle_ndcg(pool, truth)
        self.ndcg += starter.ndcg10(ranked, truth)
        self.counts[len(pool)] += 1
    def summary(self):
        return dict(eligible_users=self.users, nonempty_truth_users=self.nonempty,
            candidate_recall_all=self.recalls/self.users,
            candidate_recall_nonempty=self.recalls/self.nonempty if self.nonempty else None,
            candidate_recall_micro=self.hit_total/self.truth_total if self.truth_total else None,
            relevant_assets_total=self.truth_total, retrieved_relevant_assets=self.hit_total,
            truth_hit_user_coverage_nonempty=self.hit_users/self.nonempty if self.nonempty else None,
            ranking_coverage=self.full_rankings/self.users, full_top10_rankings=self.full_rankings,
            candidate_counts=dict(min=min(self.counts),max=max(self.counts),
                                  mean=sum(k*v for k,v in self.counts.items())/self.users,
                                  distribution=dict(sorted(self.counts.items()))),
            oracle_ndcg10_all=self.oracle/self.users,
            oracle_ndcg10_nonempty=self.oracle/self.nonempty if self.nonempty else None,
            ranked_ndcg10_all=self.ndcg/self.users,
            ranked_ndcg10_nonempty=self.ndcg/self.nonempty if self.nonempty else None)


def evaluate_window(data, cutoff):
    snap = snapshot(data, cutoff)
    features = {asset:starter.tokens(row) for asset,row in snap['assets'].items()}
    pop = starter.popularity_scores(snap['history'], snap['assets'])
    totals = {name:Totals() for name in ('cbf50','recent_buy50','repeat_buy50','union50','latest_buy_reference10')}
    counts = Counter()
    for uid in snap['users']:
        pools, cbf_order, latest, cold = candidates_for(snap['history'][uid],snap['last_buy'][uid],features,pop)
        truth = snap['truth'].get(uid,set())
        counts['cold_cbf_profiles'] += cold
        counts['repeat_relevant_assets'] += len(truth & set(snap['history'][uid]))
        for name,pool in pools.items():
            require(len(pool)==50 and set(pool)<=set(snap['assets']), 'candidate budget/universe mismatch')
            membership=set(pool)
            ranked=[asset for asset in cbf_order if asset in membership][:10]
            totals[name].add(pool, ranked, truth)
        # This is an end-to-end 10-slot reference, not a competing 50-slot pool.
        totals['latest_buy_reference10'].add(latest,latest,truth)
    summaries={name:total.summary() for name,total in totals.items()}
    cbf=summaries['cbf50']
    return dict(cutoff=cutoff,end_exclusive=end_day(cutoff),role='validation' if cutoff==WINDOWS[2] else 'training_development',
        coverage=snap['coverage'],cohort_policy='all as-of-known warm users; no official users file, future activity filter or sample',
        cohort_sha256=sha(canonical(snap['users']).encode()),eligible_universe_sha256=sha(canonical(sorted(snap['assets'])).encode()),
        users=len(snap['users']),nonempty_truth_users=cbf['nonempty_truth_users'],repeat_relevant_assets=counts['repeat_relevant_assets'],
        total_relevant_assets=cbf['relevant_assets_total'],cold_cbf_profiles=counts['cold_cbf_profiles'],
        methods=summaries,cbf_headroom=dict(
            retrieval_loss_all=(cbf['nonempty_truth_users']/cbf['eligible_users'])-cbf['oracle_ndcg10_all'],
            within_pool_ranking_gap_all=cbf['oracle_ndcg10_all']-cbf['ranked_ndcg10_all']))


def verify_package(path):
    with zipfile.ZipFile(path) as z:
        names={'starter':'FAR_Trans_FKN_Final/far_trans_starter/starter.py',
               'evaluator':'FAR_Trans_FKN_Final/fkn_final_evaluate.py'}
        blobs={k:z.read(v) for k,v in names.items()}
    require(sha(blobs['starter'])==OFFICIAL_STARTER_SHA and sha(blobs['evaluator'])==OFFICIAL_EVALUATOR_SHA,'unrecognized official source')
    local=Path(starter.__file__).read_bytes()
    require(blobs['starter'].replace(b'\r\n',b'\n')==local.replace(b'\r\n',b'\n'),'official/vendored semantic source mismatch')
    return dict(official_starter_sha256=sha(blobs['starter']),official_evaluator_source_sha256=sha(blobs['evaluator']),
                reused_starter_sha256=sha(local),line_ending_normalized_equivalence=True,
                package_read_allowlist=list(names.values()),official_evaluator_executed=False)


def run(data_dir, package, output):
    validate_schedule()
    output=Path(output).expanduser()
    require(not output.exists(), 'refuse to overwrite output')
    began=time.monotonic()
    protocol=verify_package(package)
    data,inventory={},{}
    for name in NAMES:
        data[name],inventory[name]=read_historical(data_dir/name)
    require(all(inventory[name]['sha256']==DATA_PINS[name] for name in NAMES), 'raw source hash differs from preflight-pinned dataset')
    data['transactions.csv'],excluded=prepare_transactions(data['transactions.csv'])
    # No fitting or parameter changes occur between development and validation.
    windows=[]
    for cutoff in WINDOWS:
        print('Evaluating development cutoff '+cutoff, file=sys.stderr, flush=True)
        windows.append(evaluate_window(data,cutoff))
        print('Completed development cutoff '+cutoff, file=sys.stderr, flush=True)
    source_files=[Path(__file__),Path(starter.__file__),Path(__file__).parent/'tests/test_audit.py']
    root=Path(__file__).resolve().parents[3]
    provenance=dict(source_sha256={str(p.relative_to(root)):sha(p.read_bytes()) for p in source_files},
        execution_head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip(),
        git_status=subprocess.check_output(['git','status','--porcelain'],cwd=root,text=True),
        python=platform.python_version(),configuration=dict(cutoffs=list(WINDOWS),horizon_days=60,candidate_budget=50,
            union='round-robin CBF, recent, repeat; deterministic skip duplicates',
            repeat_order='descending historical eligible Buy row count, descending last Buy day, ascending asset ID',
            common_ranker='unchanged full-universe CBF order restricted to each candidate pool',
            history_and_metadata='strictly before each cutoff; global timestamp gate strictly before September 1',
            no_fit=True,seed=None))
    provenance['configuration_sha256']=sha(canonical(provenance['configuration']).encode())
    result=dict(schema='fkn-final-development-g0-v1',created_at=datetime.now(timezone.utc).isoformat(),
        scope='historical development only; no official cohort, official outcomes or saved official predictions read',
        official_source=protocol,provenance=provenance,raw_source_inventory=inventory,
        excluded_historical_transactions=excluded,windows=windows,elapsed_seconds=time.monotonic()-began)
    # Detect any concurrent raw-file modification, without interpreting future rows.
    for name in NAMES:require(sha((data_dir/name).read_bytes())==inventory[name]['sha256'],'raw source changed')
    output.mkdir(parents=True,mode=0o700,exist_ok=False)
    for name,text in [('aggregate.json',json.dumps(result,indent=2,allow_nan=False)+'\n'),('REPORT.md',report(result))]:
        fd=os.open(output/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,'w') as f:f.write(text)
    return result


def report(result):
    lines=['# G0 chronological development retrieval audit','',
        'Development-only historical windows. Warm cohorts and eligible universes are reconstructed independently at each cutoff. All feature/history inputs precede the cutoff; distinct eligible Buy targets occupy the next 60 days. March/May labels end before July validation; July targets end before September. Repeats remain relevant.',
        '', '| Cutoff | Target end (exclusive) | Eligible assets | Warm users | Nonempty truth |',
        '|---|---|---:|---:|---:|']
    for w in result['windows']:lines.append(f"| {w['cutoff']} | {w['end_exclusive']} | {w['coverage']['eligible_assets']} | {w['users']} | {w['nonempty_truth_users']} |")
    lines += ['', '| Cutoff | Method | Recall nonempty | Oracle nDCG all | Oracle nonempty | Common-CBF nDCG all* | Ranking coverage | Candidates |',
              '|---|---|---:|---:|---:|---:|---:|---:|']
    for w in result['windows']:
        for name,m in w['methods'].items():
            lines.append(f"| {w['cutoff']} | {name} | {m['candidate_recall_nonempty']:.6f} | {m['oracle_ndcg10_all']:.6f} | {m['oracle_ndcg10_nonempty']:.6f} | {m['ranked_ndcg10_all']:.6f} | {m['ranking_coverage']:.2%} | {m['candidate_counts']['mean']:.0f} |")
    lines += ['', '*Latest Buy is the separate full-universe end-to-end reference, using its own recency/popularity ranking and only ten output slots. Its 10-slot retrieval statistics are descriptive and not a matched-budget comparison. All other methods use the identical CBF scoring order on their respective 50-slot pools.', '',
        'Candidate recall is intersection / full eligible truth size, with macro nonempty, macro all (empty=0) and micro recall in aggregate.json. Oracle nDCG ranks captured positives first but IDCG includes every relevant asset in the cutoff-specific eligible universe. Ranking coverage is the fraction of warm users receiving ten distinct eligible recommendations. Truth-hit coverage is separately reported. All summaries keep empty-truth users in primary nDCG.', '',
        'No official evaluator or inference was run. Only the four named CSV sources and two official source-code members were read. Timestamp gating precedes accessing user/asset/type fields in discarded rows; complete source bytes, including discarded rows, are hashed for provenance. No official-window label objects are built.', '',
        'Limitations: these are dependent chronological cohorts, not independent trials; all warm users are used rather than the official 500. Metadata coverage and population composition may shift. No hyperparameter search, uncertainty estimates, supervised training or fine-tuning was performed. A 50-slot pool composition comparison does not isolate the effect of increasing candidate budget. Results do not estimate official Final quality.', '',
        'Raw data and per-user predictions/targets/scores are never serialized. Exact source/data hashes, configuration, coverage and full aggregate metrics are in aggregate.json. The completed A0 root is not opened.','']
    return '\n'.join(lines)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir',type=Path,required=True)
    parser.add_argument('--official-package',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    result=run(args.data_dir,args.official_package,args.output)
    print(canonical(dict(output=str(args.output),windows=[dict(cutoff=w['cutoff'],users=w['users'],nonempty=w['nonempty_truth_users']) for w in result['windows']],elapsed_seconds=result['elapsed_seconds'])))


if __name__=='__main__':
    main()
