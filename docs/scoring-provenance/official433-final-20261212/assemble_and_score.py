"""One fixed H3 assembly/freeze and one authorized official score, no search."""
import csv,hashlib,io,json,math,pathlib,subprocess,sys,time
ROOT=pathlib.Path.cwd();R=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from individual.xiayuqi.cpu_track_a import fusion
CPU=ROOT/'outputs/official433-frozen-cpu-20261211/run'
NATIVE=ROOT/'outputs/official433-full-acceptance-20261212'
P=ROOT/'outputs/final-official433-intake-20261211/FAR_Trans_GSB_FKN_Final_433_v2'
DATA=ROOT/'data/final-official-lf-20261128'
METHOD='lgbm_qwen3_constrained_h3'
sha=lambda p:hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
load=lambda p:json.loads(pathlib.Path(p).read_bytes())
def canonical(v):return (json.dumps(v,sort_keys=True,ensure_ascii=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def write(name,value):
 with (R/name).open('xb') as f:f.write(canonical(value))


def main():
 started=time.monotonic()
 acceptance_pin='6538e7e8224f74cc521ad0a58f8f6d49049b20f816c240278778981dc837d028'
 assert sha(NATIVE/'ACCEPTANCE.json')==acceptance_pin
 accepted=load(NATIVE/'ACCEPTANCE.json')
 assert accepted['decision']=='accept_full_recorded_native_evidence' and accepted['stats']['accepted']==433
 assert accepted['stats']['operational_failures']==accepted['stats']['unserved']==0
 assert sha(NATIVE/'extracted/rankings.json')==accepted['rankings_sha256']=='a3f2b3f72794e0437066d07290d2654a14948cf9442e6958fd74d4d32903131b'
 # Frozen source must match the published reviewed Git blob, not merely a local declaration.
 source=pathlib.Path(fusion.__file__).read_bytes()
 assert hashlib.sha1(b'blob '+str(len(source)).encode()+b'\0'+source).hexdigest()=='8f2ce2b750f80faf1ff8ea402d9c54a89b35533f'
 assert sha(CPU/'rankings.full50.jsonl')=='cb3fb208997d181def4c771466b4267660e50337128de165fdf5a213ef01f4e4'
 assert sha('outputs/temporal-cpu-20261208-v1/run/lightgbm-model.txt')=='2d211d778b6da1d8209825a1e00d76156b79f9250e8f5a13027fbaeff9875d7e'
 assert sha(CPU/'INPUT-INVENTORY.json')=='a970cfabb483e0b80731139e925f8bfaf0f03461deec2ec6b421fef386f26b3c'
 original=CPU.parent
 for name,pin in load(original/'AUDIT-INVENTORY.json').items():
  file=original/name;assert dict(bytes=file.stat().st_size,sha256=sha(file))==pin
 for name,pin in load(P.parent/'PACKAGE-INVENTORY.json').items():
  file=P/name;assert dict(bytes=file.stat().st_size,sha256=sha(file))==pin
 assert sha(P/'protocol.json')=='6bd2b7ef52c4e213f82537c73247e8d920ffcaa8430bff7153015ec23ea764a9'
 assert sha(P/'users.txt')=='eaf915bb84a1c9753164745544a62c3e555fbf45f992a9d002f6b4e84a8a000a'
 assert sha(P/'fkn_final_evaluate.py')=='f1d0db35c230da6630ed66a3005d1c8efd47f5bc0c5c2a2b41cbace205f76e1e'
 protocol=load(P/'protocol.json')
 assert (protocol['users'],protocol['eligible_assets'],protocol['cutoff'],protocol['end_exclusive'],protocol['repeat_allowed'],protocol['k'])==(433,785,'2021-09-01','2021-10-31',True,10)
 for name,pin in protocol['source_sha256'].items():assert sha(DATA/name)==pin
 plan=dict(schema='official433-fixed-h3-evaluation-plan-v1',method=METHOD,source_revision='715ca9ad4f23c8bab118b670ea2a6518ad99f824',llm_source_revision=accepted['source_revision'],authorization='https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/53#issuecomment-7633582789',user_authorization='Yuqi current chat executes independent native acceptance, one frozen H3 assembly and one official evaluation',native_acceptance_sha256=acceptance_pin,fusion_source_sha256=hashlib.sha256(source).hexdigest(),fusion_git_blob='8f2ce2b750f80faf1ff8ea402d9c54a89b35533f',runner_sha256=sha(__file__),cpu_full50_sha256=sha(CPU/'rankings.full50.jsonl'),llm_rankings_sha256=accepted['rankings_sha256'],protocol_sha256=sha(P/'protocol.json'),users_sha256=sha(P/'users.txt'),evaluator_sha256=sha(P/'fkn_final_evaluate.py'),starter_sha256=sha(P/'far_trans_starter/starter.py'),raw_dataset_sha256=protocol['source_sha256'],rule='protected CPU top3 then exact-rational B+0.5L; ties CPU rank then ISIN',variants=1,model_calls=0,fits=0,official_evaluator_calls_planned=1,other_methods_scored=0,retries=0,official_score_used_for_selection=False,method_retained_regardless_of_score=True)
 write('FROZEN-PLAN.json',plan)
 assembly_start=time.monotonic()
 users=(P/'users.txt').read_text(encoding='utf-8-sig').splitlines()
 cpu=[json.loads(line) for line in (CPU/'rankings.full50.jsonl').read_bytes().splitlines()]
 llm=load(NATIVE/'extracted/rankings.json')
 inputs=load(CPU/'inputs.json')['records'];eligible=set(load(CPU/'eligible.json'))
 assert len(users)==len(set(users))==len(cpu)==len(llm)==len(inputs)==433 and len(eligible)==785
 orders=[];private_changes=[];common=math.lcm(*range(11,61),*(2*i for i in range(11,21)))
 for uid,c,l,record in zip(users,cpu,llm,inputs):
  assert c['user_id']==l['user_id']==record['user_id']==uid
  pool=record['ordered_candidates'];order=c['ranking'];llm10=l['ranking']
  assert hashlib.sha256(canonical(pool)).hexdigest()==l['pool_sha256']
  assert len(order)==len(set(order))==50 and set(order)==set(pool)<=eligible
  assert len(llm10)==len(set(llm10))==10 and set(llm10)<=set(pool)
  h3=fusion.fuse(order,llm10,variant='H3')
  # Independent integer common-denominator construction, no float rounding.
  cr={a:i for i,a in enumerate(order,1)};lr={a:i for i,a in enumerate(llm10,1)}
  rest=sorted(order[3:],key=lambda a:(-(common//(10+cr[a])+(common//(2*(10+lr[a])) if a in lr else 0)),cr[a],a))
  assert h3==order[:3]+rest[:7] and h3[:3]==order[:3] and len(set(h3))==10
  private_changes.append(dict(user_id=uid,order_changed=h3!=order[:10],membership_changed=set(h3)!=set(order[:10]),new_members=len(set(h3)-set(order[:10])),cpu_overlap=len(set(h3)&set(order[:10])),llm_overlap=len(set(h3)&set(llm10))))
  orders.append(h3)
 csvpath=R/'predictions.csv'
 with csvpath.open('x',encoding='utf-8',newline='') as f:
  writer=csv.writer(f,lineterminator='\n');writer.writerow(['method','user_id','rank','ISIN'])
  for uid,order in zip(users,orders):writer.writerows((METHOD,uid,rank,asset) for rank,asset in enumerate(order,1))
 with csvpath.open(encoding='utf-8',newline='') as f:
  reader=csv.DictReader(f);assert reader.fieldnames==['method','user_id','rank','ISIN'];rows=list(reader)
 assert len(rows)==4330
 for i,uid in enumerate(users):
  group=rows[i*10:(i+1)*10]
  assert all(row['method']==METHOD and row['user_id']==uid for row in group)
  assert [row['rank'] for row in group]==[str(r) for r in range(1,11)]
  assert [row['ISIN'] for row in group]==orders[i] and len({row['ISIN'] for row in group})==10 and set(orders[i])<=eligible
 changes=dict(users=433,order_changed_users=sum(v['order_changed'] for v in private_changes),membership_changed_users=sum(v['membership_changed'] for v in private_changes),new_members_total=sum(v['new_members'] for v in private_changes),mean_cpu_top10_overlap=sum(v['cpu_overlap'] for v in private_changes)/433,mean_llm_top10_overlap=sum(v['llm_overlap'] for v in private_changes)/433,protected_top3_unchanged_users=433,integer_h3_crosschecks=433,fallbacks=0)
 write('private-order-changes.json',private_changes)
 assembly_seconds=time.monotonic()-assembly_start
 freeze=dict(schema='official433-fixed-h3-prediction-freeze-v1',method=METHOD,users=433,rows=4330,predictions_sha256=sha(csvpath),native_acceptance_sha256=acceptance_pin,cpu_full50_sha256=plan['cpu_full50_sha256'],llm_rankings_sha256=plan['llm_rankings_sha256'],protocol_sha256=plan['protocol_sha256'],users_sha256=plan['users_sha256'],fusion_source_sha256=plan['fusion_source_sha256'],plan_sha256=sha(R/'FROZEN-PLAN.json'),strict_csv_acceptance=True,freeze_before_official_evaluator=True,labels_parsed_by_assembly=False,changes=changes,assembly_and_validation_seconds=assembly_seconds)
 write('PREDICTION-FREEZE.json',freeze)
 # Exclusive marker: failure never causes an automatic repeated score call.
 cmd=[sys.executable,'-B',str(P/'fkn_final_evaluate.py'),'--data-dir',str(DATA),'--predictions',str(csvpath)]
 write('SCORING-STARTED.json',dict(official_evaluator_calls=1,prediction_freeze_sha256=sha(R/'PREDICTION-FREEZE.json'),prediction_sha256=sha(csvpath),evaluator_sha256=plan['evaluator_sha256'],command='python -B <official433-package>/fkn_final_evaluate.py --data-dir <pinned-LF-data> --predictions <frozen-H3-predictions.csv>',timeout_seconds=120,retry=False))
 began=time.monotonic();done=subprocess.run(cmd,capture_output=True,timeout=120)
 with (R/'evaluator.stdout.json').open('xb') as f:f.write(done.stdout)
 with (R/'evaluator.stderr.txt').open('xb') as f:f.write(done.stderr)
 evaluator_seconds=time.monotonic()-began
 assert done.returncode==0,done.stderr.decode(errors='replace')
 evaluated=json.loads(done.stdout);metrics=evaluated['metrics']
 assert evaluated['method']==METHOD and evaluated['protocol_sha256']==plan['protocol_sha256'] and evaluated['predictions_sha256']==freeze['predictions_sha256']
 assert metrics['users']==metrics['nonempty_truth_users']==433 and metrics['empty_truth_users']==0 and metrics['ndcg_at_10']==metrics['ndcg_at_10_nonempty']
 baseline=load(CPU/'RESULT.json');teacher=load(P/'reference_metrics/result.json')
 assert teacher['protocol_sha256']==plan['protocol_sha256'] and teacher['users_sha256']==plan['users_sha256']
 controls={'frozen_cpu':dict(ndcg_at_10=baseline['metrics']['ndcg_at_10'],provenance='previous single official CPU evaluation; unchanged archived predictions')}|{n:dict(ndcg_at_10=m['ndcg_at_10'],provenance='same433 teacher-supplied aggregate; not independently reproduced inference/reference scoring') for n,m in teacher['metrics'].items()}
 for entry in controls.values():
  entry['h3_minus_reference']=metrics['ndcg_at_10']-entry['ndcg_at_10'];entry['relative_difference']=entry['h3_minus_reference']/entry['ndcg_at_10']
 result=dict(schema='official433-fixed-h3-final-result-v1',method=METHOD,status='complete',metrics=metrics,comparisons=controls,changes=changes,predictions_sha256=freeze['predictions_sha256'],native_acceptance_sha256=acceptance_pin,prediction_freeze_sha256=sha(R/'PREDICTION-FREEZE.json'),fusion_source_sha256=plan['fusion_source_sha256'],runner_sha256=sha(__file__),source_revision=plan['source_revision'],llm_source_revision=accepted['source_revision'],protocol_sha256=plan['protocol_sha256'],evaluator_sha256=plan['evaluator_sha256'],starter_sha256=plan['starter_sha256'],official_evaluator_calls=1,other_methods_scored=0,model_calls=0,fits=0,retries=0,method_retained_regardless_of_score=True,official_score_used_for_selection=False,predictions_submitted=False,truth_only_used_inside_official_evaluator=True,per_user_truth_or_scores_exported=False,timing=dict(assembly_and_validation_seconds=assembly_seconds,evaluator_seconds=evaluator_seconds,local_preflight_assembly_evaluation_wall_seconds=time.monotonic()-started,native_worker_seconds=accepted['stats']['worker_seconds'],native_generation_seconds=accepted['stats']['generation_seconds'],scope='separate delivered-native worker/generation and local assembly/evaluation measurements; not a teacher-standard common end-to-end tie-break timing'),environment=dict(python=sys.version,platform=sys.platform))
 assert sha(csvpath)==freeze['predictions_sha256']
 write('RESULT.json',result)
 write('INVENTORY.json',{f.name:dict(bytes=f.stat().st_size,sha256=sha(f)) for f in R.iterdir() if f.is_file()})
 print(json.dumps(result,indent=2))


if __name__=='__main__':
 try:main()
 except BaseException as exc:
  if not (R/'FAILURE.json').exists():write('FAILURE.json',dict(error=type(exc).__name__,retry=False,scoring_marker_exists=(R/'SCORING-STARTED.json').exists()))
  raise
