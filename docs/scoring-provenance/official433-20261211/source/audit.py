"""Saved-file/hash/format/reference-order audit only; no fit/predict/label/score rerun."""
import csv,hashlib,json,pathlib,sys
import numpy as np
ROOT=pathlib.Path.cwd();R=pathlib.Path(__file__).resolve().parent;D=R/'run'
P=ROOT/'outputs/final-official433-intake-20261211/FAR_Trans_GSB_FKN_Final_433_v2'
sha=lambda p:hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
load=lambda p:json.loads(pathlib.Path(p).read_bytes())
result=load(D/'RESULT.json');plan=load(D/'FROZEN-PLAN.json');freeze=load(D/'PREDICTION-FREEZE.json');sup=load(R/'SUPERVISION.json')
assert sup['exit_code']==0 and sup['stop_reason'] is None and sup['termination_confirmed'] and sup['retries']==0
assert result['fits']==result['llm_calls']==result['reference_evaluator_calls']==0
assert result['official_evaluator_calls']==result['prediction_passes']==1
assert result['candidate_not_team_final_or_submitted'] and not result['official_score_used_for_model_selection']
assert sha(R/'prepare_and_evaluate.py')==plan['runner_sha256']==load(R/'STARTED.json')['worker_sha256']
assert sha(P/'protocol.json')==plan['protocol_sha256']==result['protocol_sha256']=='6bd2b7ef52c4e213f82537c73247e8d920ffcaa8430bff7153015ec23ea764a9'
assert sha(P/'users.txt')==sha(D/'users.txt')==result['users_sha256']=='eaf915bb84a1c9753164745544a62c3e555fbf45f992a9d002f6b4e84a8a000a'
assert sha(D/'predictions.csv')==freeze['predictions_sha256']==result['predictions_sha256']=='4145ffe4dfe9e2e57f11ba524af541ee3c2dfa7b0a8401655fbb2400810c1d0a'
assert sha('outputs/temporal-cpu-20261208-v1/run/lightgbm-model.txt')==plan['model_sha256']==result['model_sha256']=='2d211d778b6da1d8209825a1e00d76156b79f9250e8f5a13027fbaeff9875d7e'
for name,pin in plan['source_pins'].items():assert sha(ROOT/'individual/xiayuqi/cpu_track_a'/name)==pin
for name,pin in load(P.parent/'PACKAGE-INVENTORY.json').items():assert dict(bytes=(P/name).stat().st_size,sha256=sha(P/name))==pin
for manifest in ('INVENTORY.json','INPUT-INVENTORY.json'):
 inventory=load(D/manifest)
 for name,pin in inventory.items():assert dict(bytes=(D/name).stat().st_size,sha256=sha(D/name))==pin
assert set(load(D/'INVENTORY.json'))=={p.name for p in D.iterdir() if p.is_file()}-{'INVENTORY.json'}
users=(D/'users.txt').read_text(encoding='utf-8-sig').splitlines();eligible=set(load(D/'eligible.json'));inputs=load(D/'inputs.json')
assert len(users)==len(set(users))==433 and len(eligible)==785 and set(inputs)=={'schema','records'}
records=inputs['records'];assert [r['user_id'] for r in records]==users
matrix=np.load(D/'features.npy',allow_pickle=False)
assert matrix.dtype==np.float32 and matrix.shape==(21650,10)
assert np.array_equal(matrix,np.asarray([row for r in records for row in r['feature_rows']],dtype=np.float32))
assert all(set(r)=={'user_id','ordered_candidates','feature_rows'} and len(r['ordered_candidates'])==len(set(r['ordered_candidates']))==len(r['feature_rows'])==50 and set(r['ordered_candidates'])<=eligible for r in records)
manifest=load(D/'INPUT-MANIFEST.json')
assert manifest['cutoff']=='2021-09-01' and not manifest['labels_parsed'] and not manifest['purchase_truth_fields_included']
assert sha(D/'features.npy')==manifest['feature_matrix_sha256'] and hashlib.sha256(matrix.tobytes()).hexdigest()==manifest['feature_value_bytes_sha256']
assert sha(D/'inputs.json')==manifest['input_records_sha256'] and sha(D/'INPUT-INVENTORY.json')==result['input_inventory_sha256']
rankings=[json.loads(line) for line in (D/'rankings.full50.jsonl').read_text(encoding='utf-8').splitlines()]
assert [r['user_id'] for r in rankings]==users and all(len(r['ranking'])==len(set(r['ranking']))==50 and set(r['ranking'])==set(i['ordered_candidates']) for r,i in zip(rankings,records))
with (D/'predictions.csv').open(encoding='utf-8',newline='') as f:
 reader=csv.DictReader(f);assert reader.fieldnames==['method','user_id','rank','ISIN'];rows=list(reader)
assert len(rows)==4330
for i,uid in enumerate(users):
 group=rows[i*10:(i+1)*10];assert all(set(g)=={'method','user_id','rank','ISIN'} and g['user_id']==uid and g['method']=='frozen_lgbm' for g in group)
 assert [g['rank'] for g in group]==[str(r) for r in range(1,11)] and [g['ISIN'] for g in group]==rankings[i]['ranking'][:10]
 assert len({g['ISIN'] for g in group})==10 and {g['ISIN'] for g in group}<=eligible
evaluated=load(D/'evaluator.stdout.json')
assert evaluated['metrics']==result['metrics'] and evaluated['protocol_sha256']==result['protocol_sha256'] and evaluated['predictions_sha256']==result['predictions_sha256']
assert (D/'evaluator.stderr.txt').read_bytes()==b'' and (R/'stderr.log').read_bytes()==b''
assert result['metrics']['users']==result['metrics']['nonempty_truth_users']==433 and result['metrics']['empty_truth_users']==0
supplied=load(P/'reference_metrics/result.json')
assert supplied['protocol_sha256']==result['protocol_sha256'] and supplied['users_sha256']==result['users_sha256']
# Reference recommendations are not purchase labels or per-user scores.
assert sha(P/'reference_metrics/predictions.csv')==supplied['prediction_sha256']
reference={}
with (P/'reference_metrics/predictions.csv').open(encoding='utf-8-sig',newline='') as f:
 reader=csv.DictReader(f);assert reader.fieldnames==['method','user_id','rank','ISIN']
 for row in reader:
  assert set(row)=={'method','user_id','rank','ISIN'} and row['user_id'] in set(users) and row['ISIN'] in eligible and row['rank'] in {str(i) for i in range(1,11)}
  group=reference.setdefault(row['method'],{}).setdefault(row['user_id'],{});rank=int(row['rank']);assert rank not in group;group[rank]=row['ISIN']
assert set(reference)==set(supplied['metrics'])
assert all(set(byuser)==set(users) and all(set(ranks)==set(range(1,11)) and len(set(ranks.values()))==10 for ranks in byuser.values()) for byuser in reference.values())
control_matches=sum([reference['latest_buy'][r['user_id']][rank] for rank in range(1,11)]==r['ordered_candidates'][:10] for r in records)
for name,entry in result['reference_comparison'].items():assert entry['ndcg_at_10']==supplied['metrics'][name]['ndcg_at_10'] and entry['cpu_minus_reference']==result['metrics']['ndcg_at_10']-entry['ndcg_at_10']
receipt=dict(schema='official433-frozen-cpu-post-run-audit-v1',status='PASS',protocol_sha256=result['protocol_sha256'],model_sha256=result['model_sha256'],predictions_sha256=result['predictions_sha256'],input_inventory_sha256=result['input_inventory_sha256'],run_inventory_sha256=sha(D/'INVENTORY.json'),result_sha256=sha(D/'RESULT.json'),source_sha256=plan['runner_sha256'],official_users=433,rows=4330,eligible_assets=785,feature_rows=21650,labels_in_input=False,one_official_evaluator_call=True,additional_evaluator_calls=0,additional_prediction_calls=0,additional_fits=0,reference_structural_validation=dict(methods=len(reference),rows=6*4330,ground_truth=False),same_pool_control=dict(teacher_latest_buy_matches_initial_top10_users=control_matches,total_users=433,exact_all_users=control_matches==433),raw_truth_or_per_user_scores_read_by_audit=False,teacher_inference_reproduced=False,official_score_used_for_model_selection=False,scope='one fixed CPU candidate, not team final-method selection or submission; no paired significance/CI claim')
(R/'POST-RUN-AUDIT.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
print(json.dumps(receipt,indent=2))
