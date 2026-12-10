"""One predeclared four-window CPU fit; immutable original July validation.

Separate execution authority is required. Never invokes the original two-window
runner, a model API, September scoring, final refit, or a retry path.
"""
import gc
import json
import math
from pathlib import Path
import random
import sys
import time

from . import input_bridge as b, cpu_references as refs, temporal_ltr as t

PROTOCOL_SHA = '54e7dbc91e98675e0d4bcd6ea0c139f1a3abcd3be5cdc638ddfc04b4046d9262'
BASE_PROTOCOL_SHA = '6bb5b47e515a05d46bac860d76768585244b05003718b9531f1a5fce1b0ba65b'
OLD_INVENTORY_SHA = '065c723bc1bbba04da6865affc92e79897a600f1470af8f94ef128a40a3a3746'
WINDOWS = [('2021-02-01','2021-04-02'),('2021-03-01','2021-04-30'),
           ('2021-04-01','2021-05-31'),('2021-05-01','2021-06-30')]


def validate_contract(p, original):
    b.require([(w['cutoff'],w['end_exclusive']) for w in p['training_snapshots']] == WINDOWS,
              'fixed four training windows')
    b.require(p['features']==original['features'] and p['learner']==original['learner']
              and p['recency_frequency']==original['recency_frequency'], 'frozen feature/learner drift')
    b.require([f['name'] for f in p['features']]==list(t.FEATURES), 'ten-feature order')
    v=p['validation']
    b.require((v['cutoff'],v['end_exclusive'],v['users'])==('2021-07-01','2021-08-30',10604),
              'frozen full July validation')
    b.require(all((b.day(e)-b.day(c)).days==60 and e<v['cutoff'] for c,e in WINDOWS),
              'training label boundary')
    b.require(p['budgets']['new_fits']==1 and not p['budgets']['auto_retry'], 'one fit only')
    b.require(p['comparison']['bootstrap']['draws']==10000
              and p['comparison']['bootstrap']['seed']==20261209, 'fixed bootstrap')


def advance(delta, lower, *, gates_passed):
    return bool(gates_passed and delta>1e-12 and lower>0)


def percentile(values, fraction):
    ordered=sorted(values); x=(len(ordered)-1)*fraction
    lo=int(x); hi=min(lo+1,len(ordered)-1)
    return ordered[lo]+(ordered[hi]-ordered[lo])*(x-lo)


def paired_bootstrap(deltas, *, progress=None):
    b.require(len(deltas)>0 and all(math.isfinite(x) for x in deltas), 'paired finite deltas')
    rng=random.Random(20261209); samples=[]; n=len(deltas)
    for draw in range(10000):
        samples.append(sum(deltas[rng.randrange(n)] for _ in range(n))/n)
        if progress and (draw+1)%1000==0:progress(draw+1)
    return dict(mean=sum(deltas)/n,ci95=[percentile(samples,.025),percentile(samples,.975)],
                draws=10000,seed=20261209,engine='Python random.Random.randrange',unit='paired July user')


def run():
    root=Path.cwd(); parent=root/'outputs/four-window-cpu-20261210-v1'; out=parent/'run'
    sys.path.insert(0,str(root/'outputs/temporal-cpu-20261208-v1/site-packages'))
    import numpy as np
    import lightgbm as lgb
    b.require(lgb.__version__=='4.6.0','fixed LightGBM version')
    proposal=root/'docs/final-temporal-cpu-four-window-proposal-2026-12-10.json'
    raw=proposal.read_bytes();b.require(b.sha(raw)==PROTOCOL_SHA,'external confirmed proposal SHA')
    p=json.loads(raw);old=root/'outputs/temporal-cpu-20261208-v1/run'
    original_raw=(old/'PROTOCOL.json').read_bytes()
    b.require(b.sha(original_raw)==BASE_PROTOCOL_SHA,'original protocol SHA')
    validate_contract(p,json.loads(original_raw))
    b.require(b.sha((old/'INVENTORY.json').read_bytes())==OLD_INVENTORY_SHA,'original inventory SHA')
    inv=json.loads((old/'INVENTORY.json').read_bytes())
    for name,pin in inv.items():
        payload=(old/name).read_bytes()
        b.require(dict(bytes=len(payload),sha256=b.sha(payload))==pin,'original cache integrity')
    for name,pin in json.loads((old/'SOURCE-PINS.json').read_bytes()).items():
        b.require(b.sha(Path(__file__).with_name(name).read_bytes())==pin,'original source drift')
    oldmodel=(old/'lightgbm-model.txt').read_bytes()
    b.require(b.sha(oldmodel)==p['frozen_baseline']['model_sha256'],'original model seal')
    for field,name in [('result_sha256','RESULT.json'),('july_features_sha256','features-2.npy'),
       ('july_truth_sha256','truth-2.json'),('july_snapshot_inputs_sha256','snapshot-2-inputs.json'),
       ('july_full50_sha256','july-cpu-full50.jsonl'),('private_per_user_sha256','PRIVATE-PER-USER.json')]:
        b.require(inv[name]['sha256']==p['frozen_baseline'][field],'proposal/cache binding')
    out.mkdir(exist_ok=False)
    def write(name,obj):
        with (out/name).open('xb') as f:f.write(b.canonical(obj))
    write('PROTOCOL.json',p)
    write('AUTHORIZATION.json',dict(user='Current chat: execute CPU four-window fit and full July10604 comparison according to confirmed protocol',
      chen='https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/47#issuecomment-7592831254',
      scope='one new CPU fit and one July comparison; no LLM, September scoring or final refit'))
    write('SOURCE-PINS.json',{n:b.sha(Path(__file__).with_name(n).read_bytes()) for n in ('temporal_expansion.py','temporal_ltr.py','input_bridge.py','cpu_references.py','matched_scoring.py')})
    journal=[]
    def checkpoint(phase,**fields):
        rss=t.peak_rss_bytes();journal.append(dict(phase=phase,peak_rss_bytes=rss,**fields))
        (out/'PROGRESS.json').write_bytes(b.canonical(journal))
        print(json.dumps(journal[-1]),flush=True)
        b.require(rss<=4*2**30,'4GiB memory cap')
    checkpoint('build',stage='preflight_complete')
    try:
        start=time.monotonic();datasets=[];reports=[]
        pins=json.loads((root/'outputs/may-cpu-handoff-20261208-v1/configuration.json').read_bytes())['source_pins']
        oldjuly=json.loads((old/'snapshot-2-inputs.json').read_bytes())
        b.require(pins=={n:r['sha256'] for n,r in oldjuly['source_receipts'].items()},'raw source pins to original snapshot')
        paths={n:root/'data/final-official-lf-20261128'/n for n in pins}
        for index,(cutoff,end) in enumerate(WINDOWS):
            if cutoff in ('2021-03-01','2021-05-01'):
                oi=0 if cutoff=='2021-03-01' else 1
                manifest=json.loads((old/f'snapshot-{oi}-inputs.json').read_bytes())
                b.require((manifest['cutoff'],manifest['end_exclusive'])==(cutoff,end)
                          and manifest['features']==list(t.FEATURES), 'cached snapshot contract')
                x=np.load(old/f'features-{oi}.npy',allow_pickle=False)
                y=np.load(old/f'labels-{oi}.npy',allow_pickle=False)
                b.require(b.sha(x.tobytes())==manifest['feature_bytes_sha256'] and x.shape==(len(y),10)
                          and len(y)==manifest['groups']*50 and x.dtype==np.float32,'cached arrays shape/content')
                previous=json.loads((old/'RESULT.json').read_bytes())['training'][oi]
                reports.append(dict(previous,reused_authenticated_cache=True))
                write(f'snapshot-{index}-cache.json',dict(cutoff=cutoff,source_manifest_sha256=inv[f'snapshot-{oi}-inputs.json']['sha256'],feature_sha256=inv[f'features-{oi}.npy']['sha256'],label_sha256=inv[f'labels-{oi}.npy']['sha256']))
            else:
                data,receipts=b.read_sources(paths,cutoff=cutoff,expected_sha256=pins)
                snap=b.snapshot_inputs(data,cutoff=cutoff)
                categories=refs.categories_asof(refs.read_categories(paths['asset_information.csv'],cutoff=cutoff,expected_sha256=pins['asset_information.csv']),cutoff)
                users=snap['users'];x=np.empty((len(users)*50,10),dtype=np.float32);pools=[]
                for i,uid in enumerate(users):
                    pool=b.recent_pool(snap,uid);pools.append(pool)
                    x[i*50:(i+1)*50]=t.feature_rows(snap,uid,pool,categories)
                manifest=dict(cutoff=cutoff,end_exclusive=end,users=users,eligible=snap['eligible'],features=list(t.FEATURES),source_receipts=receipts,ordered_pools_sha256=b.sha(b.canonical(pools)),feature_bytes_sha256=b.sha(x.tobytes()),groups=len(users),rows=len(x))
                write(f'snapshot-{index}-inputs.json',manifest)
                np.save(out/f'features-{index}.npy',x,allow_pickle=False)
                del data,snap,categories;gc.collect()
                checkpoint('build',stage='historical_features_sealed_before_labels',cutoff=cutoff,groups=len(users),rows=len(x))
                truth=t.read_truth(paths['transactions.csv'],expected_sha256=pins['transactions.csv'],cutoff=cutoff,end_exclusive=end,users=users,eligible=set(manifest['eligible']))
                write(f'truth-{index}.json',truth)
                y=np.array([int(asset in set(truth[u])) for u,pool in zip(users,pools) for asset in pool],dtype=np.uint8)
                np.save(out/f'labels-{index}.npy',y,allow_pickle=False)
                reports.append(dict(cutoff=cutoff,end_exclusive=end,users=len(users),eligible_assets=len(manifest['eligible']),rows=len(x),nonempty_truth_users=sum(bool(v) for v in truth.values()),target_pairs=sum(map(len,truth.values())),candidate_positive_rows=int(y.sum()),all_zero_candidate_groups=int((y.reshape(-1,50).sum(axis=1)==0).sum()),reused_authenticated_cache=False))
                del truth,pools
            b.require(x.shape==(len(y),10) and len(y)%50==0 and set(np.unique(y))<={0,1},'binary full50 training groups')
            datasets.append((x,y));checkpoint('build',stage='snapshot_ready',**reports[-1])
        # Authenticate exact full July features/order/pools, without rebuilding or sampling.
        users=oldjuly['users'];b.require(len(users)==10604 and len(oldjuly['eligible'])==774,'July cohort/universe')
        valx=np.load(old/'features-2.npy',allow_pickle=False)
        b.require(valx.shape==(530200,10) and b.sha(valx.tobytes())==oldjuly['feature_bytes_sha256'],'exact July feature bytes')
        oldrows=[json.loads(line) for line in (old/'july-cpu-full50.jsonl').read_text(encoding='utf-8').splitlines()]
        b.require([r['user_id'] for r in oldrows]==users,'July ordered ranking records')
        pools=[r['full_rankings']['restricted_latest_buy'] for r in oldrows]
        b.require(b.sha(b.canonical(pools))==oldjuly['ordered_pools_sha256'],'exact July ordered pools')
        build_seconds=time.monotonic()-start;b.require(build_seconds<=900,'build time cap')
        checkpoint('fit',stage='build_complete',build_seconds=build_seconds)
        write('FIT-STARTED.json',dict(fits=1,protocol_sha256=PROTOCOL_SHA))
        began=time.monotonic();trainx=np.concatenate([d[0] for d in datasets]);trainy=np.concatenate([d[1] for d in datasets])
        params=dict(p['learner']);params.pop('version')
        model=lgb.LGBMRanker(**params)
        model.fit(trainx,trainy,group=[50]*(len(trainy)//50),feature_name=list(t.FEATURES))
        fit_seconds=time.monotonic()-began
        model.booster_.save_model(str(out/'lightgbm-four-window.txt'))
        b.require(model.booster_.num_trees()==100 and fit_seconds<=900,'100-tree fit time cap')
        del trainx,trainy,datasets;gc.collect()
        checkpoint('validate',stage='fit_complete',fit_seconds=fit_seconds,fits=1)
        began=time.monotonic();pred=model.predict(valx,num_iteration=100)
        b.require(np.isfinite(pred).all() and len(pred)==530200,'single full prediction pass')
        neworders=[t.rank_values(pool,pred[i*50:(i+1)*50]) for i,pool in enumerate(pools)]
        with (out/'july-new-full50.jsonl').open('xb') as f:
            for uid,order in zip(users,neworders):f.write(b.canonical(dict(user_id=uid,ranking=order)))
        write('PREDICTION-FREEZE.json',dict(users=10604,candidate_rows=530200,prediction_sha256=b.sha((out/'july-new-full50.jsonl').read_bytes()),model_sha256=b.sha((out/'lightgbm-four-window.txt').read_bytes()),protocol_sha256=PROTOCOL_SHA,truth_parsed_for_comparison=False))
        truth=json.loads((old/'truth-2.json').read_bytes())
        b.require(set(truth)==set(users) and sum(bool(truth[u]) for u in users)==1587,'full truth denominator')
        prior=json.loads((old/'PRIVATE-PER-USER.json').read_bytes())
        b.require(prior['users']==users,'old per-user score order')
        from third_party.teacher_far_trans.starter import ndcg10 as teacher_ndcg10
        new=[]
        for uid,order in zip(users,neworders):
            target=set(truth[uid]);score=t.binary_ndcg10(order[:10],target)
            b.require(score==teacher_ndcg10(order[:10],target),'teacher formula crosscheck')
            new.append(score)
        scores={'four_window':new,'original_march_may':prior['scores']['lightgbm'],'restricted_latest_buy':prior['scores']['restricted_latest_buy']}
        b.require(all(len(v)==10604 for v in scores.values()),'paired score lengths')
        def summarize(indices):
            nz=[i for i in indices if truth[users[i]]]
            return {name:dict(users=len(indices),nonempty_truth_users=len(nz),all_user_mean=sum(v[i] for i in indices)/len(indices),nonempty_mean=sum(v[i] for i in nz)/len(nz) if nz else None) for name,v in scores.items()}
        metrics=summarize(list(range(10604)))
        b.require(metrics['original_march_may']['all_user_mean']==p['frozen_baseline']['july_all_mean'] and metrics['restricted_latest_buy']['all_user_mean']==p['frozen_baseline']['latest_buy_all_mean'],'exact reused original aggregates')
        sample=json.loads((old/'july200-sample.json').read_bytes())
        b.require(sample['users']==t.sample_users(users) and sample['label_access_before_sample'] is False,'authenticated fixed July200 slice')
        index={u:i for i,u in enumerate(users)};subset=summarize([index[u] for u in sample['users']])
        write('PRIVATE-PER-USER.json',dict(users=users,scores=scores))
        validation_seconds=time.monotonic()-began;b.require(validation_seconds<=300,'validation time cap')
        checkpoint('bootstrap',stage='single_score_pass_complete',validation_seconds=validation_seconds)
        began=time.monotonic();deltas=[a-c for a,c in zip(new,scores['original_march_may'])]
        paired=paired_bootstrap(deltas,progress=lambda draws:checkpoint('bootstrap',draws=draws))
        bootstrap_seconds=time.monotonic()-began;b.require(bootstrap_seconds<=300,'bootstrap time cap')
        passed=advance(paired['mean'],paired['ci95'][0],gates_passed=True)
        b.require(b.sha((old/'lightgbm-model.txt').read_bytes())==b.sha(oldmodel),'old Booster unchanged')
        result=dict(schema='four-window-cpu-result-v1',status='complete',new_fits=1,prediction_passes=1,scoring_passes=1,old_model_refits=0,protocol_sha256=PROTOCOL_SHA,training=reports,full_july_metrics=metrics,july200_descriptive_slice=subset,paired_new_minus_old=paired,advance=passed,selected_model='four_window' if passed else 'original_march_may',cost=dict(build_seconds=build_seconds,fit_seconds=fit_seconds,validation_seconds=validation_seconds,bootstrap_seconds=bootstrap_seconds,peak_rss_bytes=t.peak_rss_bytes()),model_sha256=b.sha((out/'lightgbm-four-window.txt').read_bytes()),model_bytes=(out/'lightgbm-four-window.txt').stat().st_size,teacher_formula_exact_checks=10604,changed_top10_order=sum(n[:10]!=o['full_rankings']['lightgbm'][:10] for n,o in zip(neworders,oldrows)),changed_top10_set=sum(set(n[:10])!=set(o['full_rankings']['lightgbm'][:10]) for n,o in zip(neworders,oldrows)),original_model_sha256=b.sha(oldmodel),llm_calls=0,september_score_calls=0,final_refits=0,scope='exposed July development only; adjacent labels overlap; no confirmatory holdout/general LLM gain claim',environment=dict(python=sys.version,numpy=np.__version__,lightgbm=lgb.__version__))
        checkpoint('complete',stage='result_ready',advance=passed)
        write('RESULT.json',result)
        write('INVENTORY.json',{f.name:dict(bytes=f.stat().st_size,sha256=b.sha(f.read_bytes())) for f in out.iterdir() if f.is_file()})
        print(json.dumps(result),flush=True)
    except BaseException as exc:
        (out/'FAILURE.json').write_bytes(b.canonical(dict(error=type(exc).__name__,detail=str(exc),retry=False)))
        raise


if __name__=='__main__':
    run()
