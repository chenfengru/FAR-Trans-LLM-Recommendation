"""One fixed original CPU candidate, official433; no training or score-driven selection.

Historical preparation is input-only. The unmodified official evaluator is invoked
once, only after complete input/prediction freeze and independent CSV checks.
"""
import csv,gc,hashlib,io,json,math,pathlib,subprocess,sys,time
ROOT=pathlib.Path.cwd();R=pathlib.Path(__file__).resolve().parent;OUT=R/'run'
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'outputs/temporal-cpu-20261208-v1/site-packages'))
import numpy as np
import lightgbm as lgb
from individual.xiayuqi.cpu_track_a import input_bridge as b,cpu_references as refs
from individual.xiayuqi.cpu_track_a.temporal_ltr import FEATURES,feature_rows,rank_values,peak_rss_bytes
P=ROOT/'outputs/final-official433-intake-20261211/FAR_Trans_GSB_FKN_Final_433_v2'
OLD=ROOT/'outputs/temporal-cpu-20261208-v1/run'
MODEL=OLD/'lightgbm-model.txt';METHOD='frozen_lgbm'
sha=lambda p:hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


def write(name,value):
    raw=b.canonical(value)
    with (OUT/name).open('xb') as f:f.write(raw)
    return b.sha(raw)


def checkpoint(phase,**fields):
    row=dict(phase=phase,peak_rss_bytes=peak_rss_bytes(),**fields)
    assert row['peak_rss_bytes']<=4*2**30,'CPU preparation memory cap'
    (R/'PROGRESS.json').write_bytes(b.canonical(row));print(json.dumps(row),flush=True)


def run():
    start=time.monotonic()
    package_inventory=json.loads((P.parent/'PACKAGE-INVENTORY.json').read_bytes())
    assert len(package_inventory)==19
    for name,pin in package_inventory.items():assert dict(bytes=(P/name).stat().st_size,sha256=sha(P/name))==pin,'official package drift'
    assert sha(P/'protocol.json')=='6bd2b7ef52c4e213f82537c73247e8d920ffcaa8430bff7153015ec23ea764a9'
    protocol=json.loads((P/'protocol.json').read_bytes())
    assert protocol['protocol_id']=='far-trans-gsb-fkn-final-433-v1'
    assert (protocol['cutoff'],protocol['end_exclusive'],protocol['horizon_days'],protocol['users'],protocol['eligible_assets'],protocol['k'],protocol['repeat_allowed'])==('2021-09-01','2021-10-31',60,433,785,10,True)
    users_raw=(P/'users.txt').read_bytes();users=users_raw.decode('utf-8-sig').splitlines()
    assert b.sha(users_raw)==protocol['users_sha256']=='eaf915bb84a1c9753164745544a62c3e555fbf45f992a9d002f6b4e84a8a000a'
    assert len(users)==len(set(users))==433 and all(u and u==u.strip() for u in users)
    model_pin='2d211d778b6da1d8209825a1e00d76156b79f9250e8f5a13027fbaeff9875d7e'
    assert sha(MODEL)==model_pin and lgb.__version__=='4.6.0'
    assert sha(OLD/'INVENTORY.json')=='065c723bc1bbba04da6865affc92e79897a600f1470af8f94ef128a40a3a3746'
    source_pins=json.loads((OLD/'SOURCE-PINS.json').read_bytes())
    source_dir=ROOT/'individual/xiayuqi/cpu_track_a'
    for name,pin in source_pins.items():assert sha(source_dir/name)==pin,'frozen historical feature source changed'
    OUT.mkdir(exist_ok=False)
    plan=dict(schema='official433-frozen-cpu-plan-v1',status='frozen_before_prediction_and_official_scoring',
        authorization='Yuqi current chat executes the new433 frozen CPU inputs/predictions and single official verification; no score-driven method search',
        method=METHOD,model_sha256=model_pin,origin_training='original March+May; development-selected before this official433 score',
        source_revision='aeb271c06dd6e79992c3590682937ccb977d7b98',source_pins=source_pins,
        protocol_sha256=sha(P/'protocol.json'),users_sha256=b.sha(users_raw),raw_dataset_sha256=protocol['source_sha256'],
        cutoff=protocol['cutoff'],end_exclusive=protocol['end_exclusive'],users=433,eligible_assets=785,
        features=list(FEATURES),dtype='float32',pool='unchanged Recent-Buy50; no #52 retrieval alternative',
        tie='score descending, canonical Recent-Buy50 rank ascending, original ISIN ascending',
        fits=0,prediction_passes=1,official_evaluator_calls_planned=1,reference_evaluator_calls=0,llm_calls=0,
        candidate_status='CPU candidate/component only; not an automatic team-final selection or external submission',
        runtime=dict(lightgbm=lgb.__version__,numpy=np.__version__,python=sys.version,threads=4),
        limits=dict(preparation_prediction_seconds=300,official_evaluator_seconds=120,peak_rss_gib=4,retries=0),
        runner_sha256=sha(__file__))
    write('FROZEN-PLAN.json',plan);write('SOURCE-PINS.json',source_pins)
    checkpoint('prepare',stage='plan_frozen')
    prep_start=time.monotonic()
    paths={n:ROOT/'data/final-official-lf-20261128'/n for n in protocol['source_sha256']}
    data,receipts=b.read_sources(paths,cutoff='2021-09-01',expected_sha256=protocol['source_sha256'])
    snap=b.snapshot_inputs(data,cutoff='2021-09-01')
    assert len(snap['eligible'])==785 and set(users)<=set(snap['users'])
    categories=refs.categories_asof(refs.read_categories(paths['asset_information.csv'],cutoff='2021-09-01',expected_sha256=protocol['source_sha256']['asset_information.csv']),'2021-09-01')
    records=[];pools=[]
    for uid in users:
        pool=b.recent_pool(snap,uid);rows=feature_rows(snap,uid,pool,categories)
        assert len(pool)==len(set(pool))==len(rows)==50 and set(pool)<=set(snap['eligible'])
        assert all(len(row)==10 and all(math.isfinite(v) for v in row) for row in rows)
        pools.append(pool);records.append(dict(user_id=uid,ordered_candidates=pool,feature_rows=rows))
    x=np.asarray([row for r in records for row in r['feature_rows']],dtype=np.float32)
    assert x.shape==(21650,10) and np.isfinite(x).all()
    write('inputs.json',dict(schema='official433-frozen-cpu-inputs-v1',records=records))
    np.save(OUT/'features.npy',x,allow_pickle=False)
    with (OUT/'users.txt').open('xb') as f:f.write(users_raw)
    write('eligible.json',snap['eligible'])
    write('INPUT-MANIFEST.json',dict(schema='official433-frozen-cpu-input-manifest-v1',protocol_sha256=plan['protocol_sha256'],users_sha256=plan['users_sha256'],cutoff='2021-09-01',users=433,eligible_assets=785,candidates_each=50,feature_rows=21650,feature_names=list(FEATURES),feature_dtype='float32',source_receipts=receipts,input_records_sha256=sha(OUT/'inputs.json'),feature_matrix_sha256=sha(OUT/'features.npy'),feature_value_bytes_sha256=b.sha(x.tobytes()),eligible_sha256=sha(OUT/'eligible.json'),ordered_pools_sha256=b.sha(b.canonical(pools)),source_pins=source_pins,model_sha256=model_pin,labels_parsed=False,purchase_truth_fields_included=False,llm_adapter='not an MLX request; any LLM handoff requires a separately reviewed433 adapter/config/mappings'))
    input_names=['inputs.json','features.npy','users.txt','eligible.json','INPUT-MANIFEST.json']
    write('INPUT-INVENTORY.json',{n:dict(bytes=(OUT/n).stat().st_size,sha256=sha(OUT/n)) for n in input_names})
    del data,snap,categories,records;gc.collect()
    input_seconds=time.monotonic()-prep_start
    checkpoint('prepare',stage='historical_inputs_sealed',users=433,feature_rows=21650)
    predict_start=time.monotonic();model=lgb.Booster(model_file=str(MODEL))
    assert model.feature_name()==list(FEATURES) and model.num_trees()==100
    scores=model.predict(x,num_iteration=100,num_threads=4).reshape(433,50)
    assert np.isfinite(scores).all()
    rankings=[rank_values(pool,row) for pool,row in zip(pools,scores)]
    with (OUT/'rankings.full50.jsonl').open('xb') as f:
        for uid,order in zip(users,rankings):f.write(b.canonical(dict(user_id=uid,ranking=order)))
    with (OUT/'predictions.csv').open('w',encoding='utf-8',newline='') as f:
        writer=csv.writer(f,lineterminator='\n');writer.writerow(['method','user_id','rank','ISIN'])
        for uid,ranking in zip(users,rankings):writer.writerows((METHOD,uid,rank,asset) for rank,asset in enumerate(ranking[:10],1))
    # Independent saved CSV structural acceptance, no truth access.
    with (OUT/'predictions.csv').open(encoding='utf-8',newline='') as f:
        reader=csv.DictReader(f);assert reader.fieldnames==['method','user_id','rank','ISIN'];rows=list(reader)
    eligible=set(json.loads((OUT/'eligible.json').read_bytes()))
    assert len(rows)==4330
    assert all(set(row)=={'method','user_id','rank','ISIN'} and all(isinstance(v,str) and v for v in row.values()) for row in rows)
    for i,uid in enumerate(users):
        group=rows[i*10:(i+1)*10]
        assert all(row['method']==METHOD and row['user_id']==uid for row in group)
        assert [row['rank'] for row in group]==[str(r) for r in range(1,11)]
        assets=[row['ISIN'] for row in group];assert len(set(assets))==10 and set(assets)<=eligible
        assert assets==rankings[i][:10]
    prediction_seconds=time.monotonic()-predict_start
    assert time.monotonic()-prep_start<=300,'preparation/prediction cap'
    freeze=dict(schema='official433-frozen-predictions-v1',method=METHOD,users=433,rows=4330,eligible_assets=785,predictions_sha256=sha(OUT/'predictions.csv'),full50_rankings_sha256=sha(OUT/'rankings.full50.jsonl'),input_inventory_sha256=sha(OUT/'INPUT-INVENTORY.json'),model_sha256=model_pin,protocol_sha256=plan['protocol_sha256'],before_any_official_evaluator_call=True,labels_parsed_by_preparation=False,independent_structure_acceptance=True,input_seconds=input_seconds,prediction_and_validation_seconds=prediction_seconds)
    write('PREDICTION-FREEZE.json',freeze)
    write('INPUT-ACCEPTANCE.json',dict(status='PASS',users=433,rows=4330,candidates=21650,features=10,exact_official_users_and_order=True,ten_distinct_eligible_each=True,model_unchanged=sha(MODEL)==model_pin,input_labels_parsed=False,evaluator_calls=0))
    checkpoint('evaluate',stage='predictions_frozen_before_official_score',rows=4330)
    # No rerun or alternative selection: this is the sole official score call.
    cmd=[sys.executable,'-B',str(P/'fkn_final_evaluate.py'),'--data-dir',str(ROOT/'data/final-official-lf-20261128'),'--predictions',str(OUT/'predictions.csv')]
    write('SCORING-STARTED.json',dict(official_evaluator_calls=1,prediction_freeze_sha256=sha(OUT/'PREDICTION-FREEZE.json'),evaluator_sha256=sha(P/'fkn_final_evaluate.py'),starter_sha256=sha(P/'far_trans_starter/starter.py'),scope='single frozen official433 CPU result, no score-driven variants',command='python -B <new433-package>/fkn_final_evaluate.py --data-dir <pinned-LF-data> --predictions <frozen433-predictions.csv>'))
    began=time.monotonic();done=subprocess.run(cmd,capture_output=True,timeout=120)
    with (OUT/'evaluator.stdout.json').open('xb') as f:f.write(done.stdout)
    with (OUT/'evaluator.stderr.txt').open('xb') as f:f.write(done.stderr)
    assert done.returncode==0,done.stderr.decode(errors='replace')
    evaluated=json.loads(done.stdout);metrics=evaluated['metrics']
    assert evaluated['method']==METHOD and evaluated['protocol_sha256']==plan['protocol_sha256'] and evaluated['predictions_sha256']==freeze['predictions_sha256']
    assert metrics['users']==metrics['nonempty_truth_users']==433 and metrics['empty_truth_users']==0 and metrics['ndcg_at_10']==metrics['ndcg_at_10_nonempty']
    supplied=json.loads((P/'reference_metrics/result.json').read_bytes())
    assert supplied['protocol_sha256']==plan['protocol_sha256'] and supplied['users_sha256']==plan['users_sha256']
    reference={n:dict(ndcg_at_10=m['ndcg_at_10'],cpu_minus_reference=metrics['ndcg_at_10']-m['ndcg_at_10'],provenance='same433 teacher-supplied aggregate; not independently reproduced model inference or reference scoring') for n,m in supplied['metrics'].items()}
    result=dict(schema='official433-frozen-cpu-result-v1',status='complete',method=METHOD,metrics=metrics,reference_comparison=reference,model_sha256=model_pin,protocol_sha256=plan['protocol_sha256'],users_sha256=plan['users_sha256'],predictions_sha256=freeze['predictions_sha256'],input_inventory_sha256=freeze['input_inventory_sha256'],evaluator_sha256=sha(P/'fkn_final_evaluate.py'),starter_sha256=sha(P/'far_trans_starter/starter.py'),fits=0,prediction_passes=1,official_evaluator_calls=1,reference_evaluator_calls=0,llm_calls=0,labels_only_used_inside_official_evaluator=True,per_user_truth_or_scores_exported=False,official_score_used_for_model_selection=False,candidate_not_team_final_or_submitted=True,cost=dict(input_preparation_seconds=input_seconds,prediction_validation_seconds=prediction_seconds,evaluator_seconds=time.monotonic()-began,total_worker_seconds=time.monotonic()-start,preparation_worker_peak_rss_bytes=peak_rss_bytes()),environment=plan['runtime'])
    assert sha(MODEL)==model_pin
    write('RESULT.json',result)
    write('INVENTORY.json',{f.name:dict(bytes=f.stat().st_size,sha256=sha(f)) for f in OUT.iterdir() if f.is_file()})
    checkpoint('complete',stage='single_official_score_complete')
    print(json.dumps(result),flush=True)


if __name__=='__main__':
    try:run()
    except BaseException as exc:
        (R/'FAILURE.json').write_bytes(b.canonical(dict(error=type(exc).__name__,detail=str(exc),retry=False)))
        raise
