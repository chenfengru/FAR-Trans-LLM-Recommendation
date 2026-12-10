"""Receipt/arithmetic audit only. No fit, prediction, ranking score or bootstrap rerun."""
import hashlib,json,math,pathlib
root=pathlib.Path(__file__).resolve().parent;run=root/'run';old=pathlib.Path('outputs/temporal-cpu-20261208-v1/run')
sha=lambda p:hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
load=lambda p:json.loads(pathlib.Path(p).read_bytes())
result=load(run/'RESULT.json');supervision=load(root/'SUPERVISION.json');pre=load(root/'PRE-RUN.json')
assert supervision['exit_code']==0 and supervision['stop_reason'] is None and supervision['termination_confirmed']
assert result['new_fits']==result['prediction_passes']==result['scoring_passes']==1
assert result['old_model_refits']==result['llm_calls']==result['september_score_calls']==result['final_refits']==0
assert result['protocol_sha256']==pre['protocol_sha256']=='54e7dbc91e98675e0d4bcd6ea0c139f1a3abcd3be5cdc638ddfc04b4046d9262'
assert sha('individual/xiayuqi/cpu_track_a/temporal_expansion.py')==pre['worker_sha256']
for name,pin in pre['source_pins'].items():assert sha('individual/xiayuqi/cpu_track_a/'+name)==pin
assert sha(old/'INVENTORY.json')=='065c723bc1bbba04da6865affc92e79897a600f1470af8f94ef128a40a3a3746'
for name,pin in load(old/'INVENTORY.json').items():assert dict(bytes=(old/name).stat().st_size,sha256=sha(old/name))==pin
inventory=load(run/'INVENTORY.json')
assert set(inventory)=={p.name for p in run.iterdir() if p.is_file()}-{'INVENTORY.json'}
for name,pin in inventory.items():assert dict(bytes=(run/name).stat().st_size,sha256=sha(run/name))==pin
assert result['model_sha256']==sha(run/'lightgbm-four-window.txt')
model=(run/'lightgbm-four-window.txt').read_text(encoding='utf-8')
assert [int(line[5:]) for line in model.splitlines() if line.startswith('Tree=')]==list(range(100))
assert result['original_model_sha256']==sha(old/'lightgbm-model.txt')=='2d211d778b6da1d8209825a1e00d76156b79f9250e8f5a13027fbaeff9875d7e'
freeze=load(run/'PREDICTION-FREEZE.json')
assert freeze['prediction_sha256']==sha(run/'july-new-full50.jsonl') and freeze['model_sha256']==result['model_sha256']
assert freeze['truth_parsed_for_comparison'] is False
prior=load(old/'PRIVATE-PER-USER.json');current=load(run/'PRIVATE-PER-USER.json')
assert current['users']==prior['users'] and len(current['users'])==10604
assert current['scores']['original_march_may']==prior['scores']['lightgbm']
assert current['scores']['restricted_latest_buy']==prior['scores']['restricted_latest_buy']
for name,values in current['scores'].items():
 assert len(values)==10604 and all(math.isfinite(x) and 0<=x<=1 for x in values)
 assert sum(values)/10604==result['full_july_metrics'][name]['all_user_mean']
 assert result['full_july_metrics'][name]['users']==10604 and result['full_july_metrics'][name]['nonempty_truth_users']==1587
sample=load(old/'july200-sample.json')['users'];index={u:i for i,u in enumerate(current['users'])}
for name,values in current['scores'].items():
 assert sum(values[index[u]] for u in sample)/200==result['july200_descriptive_slice'][name]['all_user_mean']
 assert result['july200_descriptive_slice'][name]['users']==200 and result['july200_descriptive_slice'][name]['nonempty_truth_users']==38
deltas=[a-b for a,b in zip(current['scores']['four_window'],current['scores']['original_march_may'])]
assert result['paired_new_minus_old']['mean']==sum(deltas)/10604
assert result['advance']==(result['paired_new_minus_old']['mean']>1e-12 and result['paired_new_minus_old']['ci95'][0]>0)
assert [(r['cutoff'],r['end_exclusive']) for r in result['training']]==[('2021-02-01','2021-04-02'),('2021-03-01','2021-04-30'),('2021-04-01','2021-05-31'),('2021-05-01','2021-06-30')]
assert [r['reused_authenticated_cache'] for r in result['training']]==[False,True,False,True]
assert all(r['rows']==r['users']*50 for r in result['training'])
assert result['teacher_formula_exact_checks']==10604 and result['cost']['peak_rss_bytes']<=4*2**30 and supervision['observed_peak_rss_bytes']<=4*2**30
assert result['cost']['build_seconds']<=900 and result['cost']['fit_seconds']<=900 and result['cost']['validation_seconds']<=300 and result['cost']['bootstrap_seconds']<=300
assert sum(1 for line in (run/'july-new-full50.jsonl').open(encoding='utf-8'))==10604
tests=load(root/'SYNTHETIC-TESTS.json')
assert tests['status']=='PASS' and tests['tests']==15
for name,pin in tests['source_sha256'].items():assert sha('individual/xiayuqi/cpu_track_a/'+name)==pin
receipt=dict(schema='four-window-post-run-audit-v1',status='PASS',result_sha256=sha(run/'RESULT.json'),run_inventory_sha256=sha(run/'INVENTORY.json'),model_sha256=result['model_sha256'],protocol_sha256=result['protocol_sha256'],source_sha256=pre['worker_sha256'],old_inventory_unchanged=True,old_model_unchanged=True,full10604_order_and_denominator=True,july200_direct_same_pass_slice=True,synthetic_tests=15,teacher_formula_exact_checks=10604,additional_fits=0,additional_prediction_passes=0,additional_ranking_scoring=0,additional_bootstrap_passes=0,stderr_warning='sklearn NumPy feature-name warning; frozen10-feature order/bytes checked, no change or rerun',statistical_scope='exposed July development; overlap changes temporal weighting, not a pure sample-size causal estimate; no selection-adjusted or official-new-cohort inference')
(root/'POST-RUN-AUDIT.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
print(json.dumps(dict(receipt,full_july=result['full_july_metrics'],paired=result['paired_new_minus_old'],advance=result['advance'],cost=result['cost'],training_groups=sum(r['users'] for r in result['training']),training_rows=sum(r['rows'] for r in result['training'])),indent=2))
