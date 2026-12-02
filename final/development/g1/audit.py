"""Aggregate-only G1. No official predictions, labels, model or training."""
import argparse
from collections import Counter
from datetime import date, datetime, timezone
from fractions import Fraction
import json
import math
import os
from pathlib import Path
import platform
import subprocess
import time

from final.development.g0 import audit as g0
from hw2.ranking.scoring import rank_top10

G0_COMMIT='0e4a46d9f66eb33e0124de4da56af788bc9c6ec7'
G0_AGGREGATE_SHA='003b76b696c89d51ac5b238b9174402e526deb8dae5a7634db24889f21b1c96b'
POOLS=('popularity50','cbf50','recent_buy50','union50')
RANKERS=('three_feature_control','restricted_latest_buy')


def verify_g0(path):
    raw=path.read_bytes()
    g0.require(g0.sha(raw)==G0_AGGREGATE_SHA,'G0 aggregate hash mismatch')
    result=json.loads(raw)
    root=Path(__file__).resolve().parents[3]
    g0.require(result['provenance']['execution_head']==G0_COMMIT,'wrong G0 execution commit')
    for name,pin in result['provenance']['source_sha256'].items():
        g0.require(g0.sha((root/name).read_bytes())==pin,'G0 source hash mismatch')
    return result


def categories_asof(rows,cutoff):
    latest={}
    for row in rows:
        if row['timestamp'][:10]>=cutoff:
            continue
        asset,timestamp=row['ISIN'],row['timestamp']
        value=row.get('assetCategory','').strip().casefold()
        category=None if value in ('','not_available','nan','null','none','n/a') else value
        if asset not in latest or timestamp>latest[asset][0]:
            latest[asset]=(timestamp,{category})
        elif timestamp==latest[asset][0]:
            latest[asset][1].add(category)
    return {asset:next(iter(values)) if len(values)==1 else None
            for asset,(_,values) in latest.items()}


def ratio(numerator,denominator):
    # Exact rational rounding, once to 6 decimals, half even (frozen policy).
    g0.require(0<=numerator<=denominator,'invalid feature ratio')
    if denominator==0:
        return 0.0
    quotient,remainder=divmod(numerator*1_000_000,denominator)
    if remainder*2>denominator or (remainder*2==denominator and quotient%2):
        quotient+=1
    return float(Fraction(quotient,1_000_000))


def feature_rows(pool,history,categories,popularity):
    categorized=Counter()
    for asset,count in history.items():
        category=categories.get(asset)
        if category is not None:
            categorized[category]+=count
    total=sum(history.values())
    maximum=max(popularity[asset] for asset in pool)
    return [dict(candidate_id=asset,prior_asset_buys=history.get(asset,0),
        category_affinity=ratio(categorized.get(categories.get(asset),0),total),
        normalized_popularity=ratio(popularity[asset],maximum)) for asset in pool]


def latest_rank(pool,last,popularity):
    allowed=set(pool)
    prefix=sorted((asset for asset in last if asset in allowed),
                  key=lambda asset:(-date.fromisoformat(last[asset]).toordinal(),asset))
    fill=g0.starter.order({asset:popularity[asset] for asset in pool})
    return g0.unique_prefix([prefix,fill],10)


def union_trace(cbf,recent,repeat,history,budget=50):
    admitted=[];seen=set();sources=Counter()
    for i in range(max(len(cbf),len(recent),len(repeat))):
        for name,order in [('cbf',cbf),('recent',recent),('repeat',repeat)]:
            if i>=len(order) or order[i] in seen:
                continue
            asset=order[i];seen.add(asset);admitted.append(asset)
            label=name if name=='cbf' else name+('_history' if asset in history else '_popularity_fill')
            sources[label]+=1
            if len(admitted)==budget:
                return admitted,sources
    return admitted,sources


def agreement(a,b):
    return dict(exact_order=int(a==b),same_set=int(set(a)==set(b)))


def compare_summary(actual,expected):
    """Reconcile all original G0 aggregate metrics, not only rounded nDCG."""
    if isinstance(actual,dict):
        actual={str(k):v for k,v in actual.items()};expected={str(k):v for k,v in expected.items()}
        g0.require(set(actual)==set(expected),'G0 summary keys differ')
        for key in actual:compare_summary(actual[key],expected[key])
    elif isinstance(actual,(int,float)) and not isinstance(actual,bool):
        g0.require(math.isclose(actual,expected,rel_tol=1e-12,abs_tol=1e-12),'G0 summary numeric mismatch')
    else:
        g0.require(actual==expected,'G0 summary mismatch')


def evaluate_window(data,cutoff,old):
    snap=g0.snapshot(data,cutoff)
    users=snap['users'];universe=set(snap['assets'])
    g0.require(g0.sha(g0.canonical(users).encode())==old['cohort_sha256'],'G0 cohort differs')
    g0.require(g0.sha(g0.canonical(sorted(universe)).encode())==old['eligible_universe_sha256'],'G0 universe differs')
    features={asset:g0.starter.tokens(row) for asset,row in snap['assets'].items()}
    pop=g0.starter.popularity_scores(snap['history'],snap['assets'])
    categories=categories_asof(data['asset_information.csv'],cutoff)
    totals={pool:{ranker:g0.Totals() for ranker in RANKERS} for pool in POOLS}
    reference=g0.Totals();composition={name:Counter() for name in POOLS}
    old_totals={name:g0.Totals() for name in old['methods']}
    old_agreement=Counter();new_agreement={ranker:Counter() for ranker in RANKERS}
    pair_checks=0;feature_checks=0
    for uid in users:
        history=snap['history'][uid];last=snap['last_buy'][uid];truth=snap['truth'].get(uid,set())
        original,cbf,latest,_=g0.candidates_for(history,last,features,pop)
        pools={name:original[name] for name in POOLS if name!='popularity50'}
        pools['popularity50']=g0.starter.order(pop)[:50]
        traced,sources=union_trace(cbf,original['recent_buy50'],original['repeat_buy50'],history)
        g0.require(traced==pools['union50'],'union source trace changed G0 pool')
        composition['union50'].update({'first_admission_'+k:v for k,v in sources.items()})
        # Reconstruct original G0 ranks privately; never serialize IDs or scores.
        old_ranks={}
        for name,pool in original.items():
            members=set(pool);ranked=[asset for asset in cbf if asset in members][:10]
            old_ranks[name]=ranked;old_totals[name].add(pool,ranked,truth)
        old_totals['latest_buy_reference10'].add(latest,latest,truth)
        old_agreement.update(agreement(old_ranks['cbf50'],old_ranks['union50']))
        ranked_by_pool={}
        for name in POOLS:
            pool=pools[name]
            g0.require(len(pool)==len(set(pool))==50 and set(pool)<=universe,'invalid 50-candidate pool')
            frozen_tuple=tuple(pool)
            rows=feature_rows(pool,history,categories,pop)
            g0.require([row['candidate_id'] for row in rows]==pool,'feature ID/order mismatch')
            rankings=dict(three_feature_control=rank_top10(pool,rows),
                          restricted_latest_buy=latest_rank(pool,last,pop))
            g0.require(tuple(pool)==frozen_tuple,'ranker mutated candidate pool')
            pair_checks+=1;feature_checks+=len(rows)
            ranked_by_pool[name]=rankings
            for ranker,ranked in rankings.items():
                g0.require(len(ranked)==len(set(ranked))==10 and set(ranked)<=set(pool),'invalid Top10')
                totals[name][ranker].add(pool,ranked,truth)
            c=composition[name];c['candidate_slots']+=50
            c['historically_bought_slots']+=sum(asset in history for asset in pool)
            c['not_previously_bought_slots']+=sum(asset not in history for asset in pool)
            if name=='recent_buy50':
                history_slots=min(50,len(last))
                c['history_prefix_slots']+=history_slots;c['popularity_fill_slots']+=50-history_slots
                c['users_requiring_popularity_fill']+=history_slots<50
        for ranker in RANKERS:
            new_agreement[ranker].update(agreement(ranked_by_pool['cbf50'][ranker],ranked_by_pool['union50'][ranker]))
        g0.require(latest_rank(sorted(universe),last,pop)==latest,'unrestricted Latest Buy parity failure')
        reference.add(latest,latest,truth)
    for name,total in old_totals.items():compare_summary(total.summary(),old['methods'][name])
    matrix={pool:{ranker:total.summary() for ranker,total in arms.items()} for pool,arms in totals.items()}
    for pool in POOLS:
        for key in ('candidate_recall_all','candidate_recall_nonempty','candidate_recall_micro','oracle_ndcg10_all','oracle_ndcg10_nonempty'):
            g0.require(matrix[pool][RANKERS[0]][key]==matrix[pool][RANKERS[1]][key],'retrieval metric changed between paired rankers')
    for c in composition.values():
        c['historically_bought_fraction']=c['historically_bought_slots']/c['candidate_slots']
    def deltas(a,b):
        return {key:a[key]-b[key] for key in ('ranked_ndcg10_all','ranked_ndcg10_nonempty')}
    ref=reference.summary()
    return dict(cutoff=cutoff,end_exclusive=g0.end_day(cutoff),coverage=snap['coverage'],users=len(users),
        nonempty_truth_users=old['nonempty_truth_users'],matrix=matrix,unrestricted_latest_buy=ref,
        checks=dict(identical_pool_pair_checks=pair_checks,aligned_pre_cutoff_feature_rows=feature_checks,
                    all_pools_exactly_50=True,all_rankings_valid=True,g0_all_metrics_reproduced=True),
        g0_token_cbf_top10_agreement=dict(users=len(users),**old_agreement),
        g1_three_feature_and_latest_agreement={ranker:dict(users=len(users),**a) for ranker,a in new_agreement.items()},
        pool_composition={name:dict(c) for name,c in composition.items()},
        ranking_only_latest_minus_three_feature={pool:deltas(matrix[pool][RANKERS[1]],matrix[pool][RANKERS[0]]) for pool in POOLS},
        retrieval_only_minus_cbf50={ranker:{pool:deltas(matrix[pool][ranker],matrix['cbf50'][ranker]) for pool in POOLS} for ranker in RANKERS},
        restricted_latest_minus_unrestricted={pool:deltas(matrix[pool]['restricted_latest_buy'],ref) for pool in POOLS})


def run(data_dir,package,g0_path,output):
    g0.require(not output.exists(),'no-overwrite output required')
    began=time.monotonic();old=verify_g0(g0_path);g0.validate_schedule()
    protocol=g0.verify_package(package)
    data={};inventory={}
    for name in g0.NAMES:
        data[name],inventory[name]=g0.read_historical(data_dir/name)
        g0.require(inventory[name]['sha256']==g0.DATA_PINS[name],'raw source hash mismatch')
    data['transactions.csv'],excluded=g0.prepare_transactions(data['transactions.csv'])
    windows=[]
    for cutoff,previous in zip(g0.WINDOWS,old['windows']):
        print('G1 evaluating '+cutoff,flush=True)
        windows.append(evaluate_window(data,cutoff,previous))
    root=Path(__file__).resolve().parents[3]
    sources=[Path(__file__),Path(__file__).parent/'tests/test_audit.py',Path(g0.__file__),
             Path(g0.starter.__file__),root/'hw2/ranking/scoring.py']
    config=dict(windows=list(g0.WINDOWS),horizon_days=60,pools=list(POOLS),candidate_budget=50,rankers=list(RANKERS),
        three_feature_formula='min(prior_asset_buys,3)/3 + category_affinity + normalized_popularity',
        feature_policy='same frozen pre-cutoff category/ratio policy; half even 6 decimals; popularity max is pool-relative',
        three_feature_ties='original order of the particular pool',
        latest_buy='last eligible Buy day descending, asset ID ascending; fill by cutoff-global distinct-buyer popularity descending then asset ID ascending, restricted to pool',
        union='unchanged G0 round-robin CBF, Recent-Buy50, Repeat-Buy50, dedup first admission',
        interpretation='G1 three-feature Control differs from G0 token-vector CBF; original G0 is reproduced separately',seed=None)
    result=dict(schema='fkn-final-g1-matched-ablation-v1',created_at=datetime.now(timezone.utc).isoformat(),
        g0_aggregate_sha256=G0_AGGREGATE_SHA,g0_execution_commit=G0_COMMIT,
        provenance=dict(execution_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip(),
            git_status=subprocess.check_output(['git','status','--porcelain'],cwd=root,text=True),python=platform.python_version(),
            source_sha256={str(p.relative_to(root)):g0.sha(p.read_bytes()) for p in sources},
            configuration=config,configuration_sha256=g0.sha(g0.canonical(config).encode())),
        raw_source_inventory=inventory,official_source=protocol,excluded_historical_transactions=excluded,
        windows=windows,elapsed_seconds=time.monotonic()-began)
    for name in g0.NAMES:g0.require(g0.sha((data_dir/name).read_bytes())==inventory[name]['sha256'],'raw input changed')
    verify_g0(g0_path)
    output.mkdir(parents=True,mode=0o700,exist_ok=False)
    for name,text in [('aggregate.json',json.dumps(result,indent=2,allow_nan=False)+'\n'),('REPORT.md',report(result))]:
        fd=os.open(output/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,'w') as stream:stream.write(text)
    return result


def report(r):
    lines=['# G1 matched retrieval × ranking ablation','',
        'Frozen three-feature Control and pool-restricted Latest Buy share exactly the same ordered 50-candidate pool per pair. The original token-vector CBF is used for retrieval and G0 reproduction, not mislabeled as the three-feature ranking rule.', '',
        '| Cutoff | Pool | Ranker | Users | Nonempty | Recall nonempty | Micro recall | Oracle all (upper bound) | Oracle nonempty (upper bound) | Achieved all | Achieved nonempty | Coverage |',
        '|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for w in r['windows']:
        for pool in POOLS:
            for ranker in RANKERS:
                m=w['matrix'][pool][ranker]
                lines.append(f"| {w['cutoff']} | {pool} | {ranker} | {m['eligible_users']} | {m['nonempty_truth_users']} | {m['candidate_recall_nonempty']:.6f} | {m['candidate_recall_micro']:.6f} | {m['oracle_ndcg10_all']:.6f} | {m['oracle_ndcg10_nonempty']:.6f} | {m['ranked_ndcg10_all']:.6f} | {m['ranked_ndcg10_nonempty']:.6f} | {m['ranking_coverage']:.0%} |")
        m=w['unrestricted_latest_buy'];lines.append(f"| {w['cutoff']} | unrestricted reference, 10 outputs | Latest Buy | {m['eligible_users']} | {m['nonempty_truth_users']} | {m['candidate_recall_nonempty']:.6f} | {m['candidate_recall_micro']:.6f} | {m['oracle_ndcg10_all']:.6f} | {m['oracle_ndcg10_nonempty']:.6f} | {m['ranked_ndcg10_all']:.6f} | {m['ranked_ndcg10_nonempty']:.6f} | {m['ranking_coverage']:.0%} |")
    lines += ['', 'Oracle and achieved results must be compared using the same population denominator. All-user metrics keep empty-truth users at zero; IDCG includes full cutoff-eligible truth, including outside-pool positives. JSON also includes macro-all recall, exact candidate counts, matched ranking/retrieval deltas and restricted-versus-unrestricted Latest Buy deltas.', '', '# Private-list agreement and source composition','']
    for w in r['windows']:
        a=w['g0_token_cbf_top10_agreement'];lines.append(f"- {w['cutoff']}: original G0 CBF50+token-CBF versus Union50+token-CBF: exact-order agreement {a['exact_order']}/{a['users']}; same-set agreement {a['same_set']}/{a['users']}.")
        for name in ('recent_buy50','union50'):
            c=w['pool_composition'][name];lines.append(f"  - {name}: {c['historically_bought_slots']} historical-purchase slots / {c['candidate_slots']} total slots ({c['historically_bought_fraction']:.2%}). Composition counters: `{json.dumps(c,sort_keys=True)}`.")
    lines += ['', 'Union source counters describe deterministic first admission, not exclusive asset provenance or causal attribution. A CBF-admitted asset can also be historically bought. Recent/Repeat popularity-fill positions are distinguished from history prefixes.', '',
        '# Methodology and limits','',
        'Same G0 March/May/July cutoffs, 60-day end-exclusive windows and fresh as-of warm cohorts. Eligible assets are reconstructed per cutoff. Negative reconstructed positions and full-row duplicates are removed; repeat purchases remain valid. Target windows end April 30, June 30 and August 30. All source rows are timestamp-gated before consumption; no September/October targets, official cohort, A0 outputs, saved official scores, inference or training are used.', '',
        'Frozen feature counts include repeated eligible historical Buy rows. Category affinity includes unknown-category purchases in its denominator, gives unknown/conflicting latest categories zero affinity, and uses no future backfill. Popularity uses all historical buyers and is normalized by maximum inside each pool. Ratios are quantized once, exact half-even at six decimals. Score ties use each pool original order. Therefore retrieval-only comparisons fix the ranking algorithm, but pool changes can change normalization and tie order; they do not hold numerical scores constant.', '',
        'Restricted Latest Buy sorts last historical Buy day descending then asset ID ascending, and fills remaining slots from popularity descending then asset ID ascending inside the same pool. Unrestricted reference uses this identical rule on the full eligible universe. It has 10 outputs and is not a 50-candidate matrix cell.', '',
        'All G0 method summaries, cohort hashes and universe hashes were reproduced and reconciled. G0 output/source pins were verified before and after execution. Exact G1 source, input and configuration hashes are in aggregate.json. No per-user records are serialized. Cohorts overlap and drift; July is reused development validation, not a new blind test. No significance or official benchmark improvement is claimed.','']
    return '\n'.join(lines)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir',type=Path,required=True);parser.add_argument('--official-package',type=Path,required=True)
    parser.add_argument('--g0-aggregate',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();result=run(args.data_dir,args.official_package,args.g0_aggregate,args.output)
    print(g0.canonical(dict(output=str(args.output),elapsed_seconds=result['elapsed_seconds'])))


if __name__=='__main__':main()
