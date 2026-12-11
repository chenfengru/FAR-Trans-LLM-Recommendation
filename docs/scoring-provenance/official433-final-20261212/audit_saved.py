"""Post-run saved-file audit only; zero evaluator/fusion/model calls."""
import csv,hashlib,json,pathlib
R=pathlib.Path(__file__).resolve().parent
sha=lambda p:hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
load=lambda p:json.loads(pathlib.Path(p).read_bytes())
inventory=load(R/'INVENTORY.json')
for name,pin in inventory.items():
 file=R/name;assert dict(bytes=file.stat().st_size,sha256=sha(file))==pin
result=load(R/'RESULT.json');freeze=load(R/'PREDICTION-FREEZE.json');plan=load(R/'FROZEN-PLAN.json');evaluated=load(R/'evaluator.stdout.json')
assert result['official_evaluator_calls']==1 and result['other_methods_scored']==result['model_calls']==result['fits']==result['retries']==0
assert result['method']==freeze['method']==plan['method']==evaluated['method']=='lgbm_qwen3_constrained_h3'
assert result['predictions_sha256']==freeze['predictions_sha256']==evaluated['predictions_sha256']==sha(R/'predictions.csv')=='847c202a71e7270baa0fd2fb8b30cd78b38cdf73f3c55eb507f49686b2bd6eac'
assert sha(R/'assemble_and_score.py')==result['runner_sha256']==plan['runner_sha256']
assert sha(R/'PREDICTION-FREEZE.json')==result['prediction_freeze_sha256']==load(R/'SCORING-STARTED.json')['prediction_freeze_sha256']
assert result['metrics']==evaluated['metrics'] and result['metrics']['users']==result['metrics']['nonempty_truth_users']==433 and result['metrics']['empty_truth_users']==0
assert (R/'evaluator.stderr.txt').read_bytes()==b'' and not (R/'FAILURE.json').exists()
with (R/'predictions.csv').open(encoding='utf-8',newline='') as f:
 reader=csv.DictReader(f);assert reader.fieldnames==['method','user_id','rank','ISIN'];rows=list(reader)
assert len(rows)==4330 and {row['method'] for row in rows}=={result['method']}
changes=load(R/'private-order-changes.json')
assert len(changes)==433 and sum(r['order_changed'] for r in changes)==result['changes']['order_changed_users']==427
assert sum(r['membership_changed'] for r in changes)==result['changes']['membership_changed_users']==390
assert sum(r['new_members'] for r in changes)==result['changes']['new_members_total']==769
original=pathlib.Path('outputs/official433-frozen-cpu-20261211')
for name,pin in load(original/'AUDIT-INVENTORY.json').items():
 file=original/name;assert dict(bytes=file.stat().st_size,sha256=sha(file))==pin
receipt=dict(schema='official433-final-post-run-audit-v1',status='PASS',method=result['method'],rows=4330,users=433,predictions_sha256=sha(R/'predictions.csv'),result_sha256=sha(R/'RESULT.json'),run_inventory_sha256=sha(R/'INVENTORY.json'),prediction_freeze_sha256=sha(R/'PREDICTION-FREEZE.json'),native_acceptance_sha256=result['native_acceptance_sha256'],evaluator_sha256=result['evaluator_sha256'],fusion_source_sha256=result['fusion_source_sha256'],runner_sha256=result['runner_sha256'],original_cpu_seal_unchanged=True,official_evaluator_calls_in_run=1,additional_evaluator_calls=0,additional_model_calls=0,additional_fusion_calls=0,truth_parsed_by_post_audit=False,score_selection=False,method_retained=True,predictions_submitted=False)
with (R/'POST-RUN-AUDIT.json').open('xb') as f:f.write((json.dumps(receipt,sort_keys=True,separators=(',',':'))+'\n').encode())
print(json.dumps(dict(receipt,audit_sha256=sha(R/'POST-RUN-AUDIT.json')),indent=2))
