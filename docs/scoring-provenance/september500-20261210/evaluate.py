import pathlib,sys,json,hashlib,time,csv,subprocess
ROOT=pathlib.Path('.').resolve();sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'outputs/temporal-cpu-20261208-v1/site-packages'))
import numpy as np,lightgbm as lgb
from individual.xiayuqi.cpu_track_a import input_bridge as b,cpu_references as refs
from individual.xiayuqi.cpu_track_a.temporal_ltr import feature_rows,rank_values,FEATURES
R=ROOT/'outputs/september500-frozen-cpu-20261210';R.mkdir(exist_ok=False)
P=ROOT/'session/s4/FAR_Trans_FKN_Final';modelpath=ROOT/'outputs/temporal-cpu-20261208-v1/run/lightgbm-model.txt'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
old=json.loads((ROOT/'outputs/final-cpu-baselines-20261128/receipt.json').read_bytes())
for n,pin in old['package_sha256'].items():assert sha(P/n)==pin,n
protocol=json.loads((P/'protocol.json').read_bytes());assert protocol['cutoff']=='2021-09-01' and protocol['end_exclusive']=='2021-10-31'
assert sha(modelpath)=='2d211d778b6da1d8209825a1e00d76156b79f9250e8f5a13027fbaeff9875d7e'
users=(P/'users.txt').read_text().splitlines();assert len(users)==len(set(users))==500
plan={'scope':'user-authorized historical old September500 only; no tuning/refit/LLM/new official submission','protocol_sha256':sha(P/'protocol.json'),'users_sha256':sha(P/'users.txt'),'model_sha256':sha(modelpath),'runner_sha256':sha(pathlib.Path(__file__)),'features':FEATURES,'tie':'LatestBuy full50 rank then original ISIN','fits':0,'prediction_passes':1,'official_evaluator_calls_planned':1}
(R/'PRE-RUN.json').write_bytes(b.canonical(plan))
started=time.monotonic();data,receipts=b.read_sources({n:ROOT/'data/final-official-lf-20261128'/n for n in protocol['source_sha256']},cutoff='2021-09-01',expected_sha256=protocol['source_sha256'])
snap=b.snapshot_inputs(data,cutoff='2021-09-01');assert len(snap['eligible'])==785 and set(users)<=set(snap['users'])
cats=refs.categories_asof(refs.read_categories(ROOT/'data/final-official-lf-20261128/asset_information.csv',cutoff='2021-09-01',expected_sha256=protocol['source_sha256']['asset_information.csv']),'2021-09-01')
pools=[b.recent_pool(snap,u) for u in users];x=np.asarray([row for u,pool in zip(users,pools) for row in feature_rows(snap,u,pool,cats)],dtype=np.float32)
model=lgb.Booster(model_file=str(modelpath));assert model.feature_name()==list(FEATURES) and model.num_trees()==100
pred=model.predict(x,num_threads=4).reshape(500,50)
with (R/'predictions.csv').open('w',newline='',encoding='utf-8') as f:
 w=csv.writer(f);w.writerow(['method','user_id','rank','ISIN'])
 for i,(u,pool) in enumerate(zip(users,pools)):
  ranking=rank_values(pool,pred[i])[:10];assert len(set(ranking))==10
  w.writerows(('frozen_lgbm',u,j,a) for j,a in enumerate(ranking,1))
predict_seconds=time.monotonic()-started
freeze={'predictions_sha256':sha(R/'predictions.csv'),'rows':5000,'users':500,'eligible':785,'features_sha256':b.sha(x.tobytes()),'pools_sha256':b.sha(b.canonical(pools)),'before_label_scoring':True,'prediction_seconds_including_historical_build':predict_seconds}
(R/'PREDICTION-FREEZE.json').write_bytes(b.canonical(freeze))
cmd=[sys.executable,'-B',str(P/'fkn_final_evaluate.py'),'--data-dir',str(ROOT/'data/final-official-lf-20261128'),'--predictions',str(R/'predictions.csv')]
(R/'command.json').write_bytes(b.canonical({'argv':cmd,'scope':'single official evaluator call for historical check'}))
t=time.monotonic();done=subprocess.run(cmd,capture_output=True,timeout=120)
(R/'evaluator.stdout.json').write_bytes(done.stdout);(R/'evaluator.stderr.txt').write_bytes(done.stderr)
assert done.returncode==0,done.stderr.decode(errors='replace')
evaluated=json.loads(done.stdout);assert evaluated['predictions_sha256']==freeze['predictions_sha256'] and evaluated['protocol_sha256']==plan['protocol_sha256']
assert evaluated['metrics']['users']==500 and evaluated['metrics']['nonempty_truth_users']==71
references={}
for name in ['encoder','ranker']:
 references[name]=json.loads((P/'reference_metrics'/ (name+'.json')).read_bytes())
result={'schema':'frozen-september500-historical-cpu-result-v1','metrics':evaluated['metrics'],'prediction_seconds':predict_seconds,'evaluator_seconds':time.monotonic()-t,'model_sha256':sha(modelpath),'protocol_sha256':plan['protocol_sha256'],'predictions_sha256':freeze['predictions_sha256'],'evaluator_sha256':sha(P/'fkn_final_evaluate.py'),'teacher_reference_files':references,'official_evaluator_calls':1,'fits':0,'llm_calls':0,'historical_exposed_not_new_official':True,'total_seconds':time.monotonic()-started}
(R/'RESULT.json').write_bytes(b.canonical(result));print(json.dumps(result,indent=2))
