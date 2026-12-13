"""Independent saved-list/count reconciliation; no fusion, score or bootstrap."""
import hashlib,json,math,pathlib,sys
ROOT=pathlib.Path.cwd();sys.path.insert(0,str(ROOT))
from individual.xiayuqi.july_weak_fusion_v1 import runner,core
R=pathlib.Path(__file__).resolve().parent;OUT=R/'run'
H=lambda p:hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
load=lambda p:json.loads(pathlib.Path(p).read_bytes())
pin='5073248d3e4178350b4bc9ee2d5ebdfdb6aacc4a8759aefa8628d7b05ceafb7a'
verified=runner.verify_saved(OUT,pin)
parent=load(R/'PARENT-RECEIPT.json');assert parent['returncode']==0 and parent['retries']==0
bindings=load(pathlib.Path('outputs/july200-weak-fusion-implementation-20261212/INPUT-BINDINGS.json'))['files']
truth=load(pathlib.Path(bindings['truth']['path']));cache=load(pathlib.Path(bindings['cache']['path']))
private=load(OUT/'PRIVATE.json');report=load(OUT/'REPORT.json');users=private['users']
empty=[i for i,u in enumerate(users) if not truth[u]];nonempty=[i for i,u in enumerate(users) if truth[u]]
assert len(empty)==162 and len(nonempty)==38 and users==cache['users']
assert all(v[i]==0 for v in cache['scores'].values() for i in empty)
selected=set(users)
cpu={r['user_id']:r['full_rankings']['lightgbm'] for line in pathlib.Path(bindings['cpu_full50']['path']).read_bytes().splitlines() if (r:=json.loads(line))['user_id'] in selected}
reconciled=[];tolerance=1e-12
for row,(name,k,n,d) in zip(report['cells'],core.CELLS):
 scores=private['scores'][name];orders=private['predictions'][name]
 assert all(scores[i]==0 for i in empty)
 assert abs(sum(scores)/200-row['mean'])<=tolerance
 assert abs(sum(scores[i] for i in nonempty)/38-row['nonempty_mean'])<=tolerance
 change_order=change_set=new_members=overlap=0
 for uid,order in zip(users,orders):
  base=cpu[uid];assert len(set(order))==10 and set(order)<=set(base) and order[:k]==base[:k]
  change_order+=order!=base[:10];change_set+=set(order)!=set(base[:10])
  new_members+=len(set(order)-set(base[:10]));overlap+=len(set(order)&set(base[:10]))
 assert row['changed_order']==change_order and row['changed_membership']==change_set and row['new_members']==new_members
 assert abs(row['mean_CPU_overlap']-overlap/200)<=tolerance and row['protected_prefix_valid']==200 and row['fallbacks']==0
 for ref,key in [('CPU','lightgbm'),('H3','protected_H3')]:
  values=[a-b for a,b in zip(scores,cache['scores'][key])]
  assert private['paired_deltas'][name+'/'+ref]==values
  expected=['positive' if v>tolerance else 'negative' if v< -tolerance else 'tie' for v in values]
  assert private['paired_directions'][name+'/'+ref]==expected
  p=row['paired'][ref];assert abs(sum(values)/200-p['mean'])<=tolerance
  assert (p['positive'],p['negative'],p['tie'])==tuple(expected.count(v) for v in ['positive','negative','tie'])
  assert len(p['ci95'])==2 and all(type(v) in (float,int) and math.isfinite(v) and -1<=v<=1 for v in p['ci95'])
 reconciled.append(dict(cell=name,order_changes=change_order,membership_changes=change_set,new_members=new_members,
                        mean_CPU_overlap=overlap/200,protected_prefix_users=200,empty_new_scores_zero=162))
final=pathlib.Path('outputs/official433-h3-final-20261212/predictions.csv')
assert H(final)=='847c202a71e7270baa0fd2fb8b30cd78b38cdf73f3c55eb507f49686b2bd6eac'
original=pathlib.Path('outputs/official433-h3-final-20261212')
for name,binding in load(original/'AUDIT-INVENTORY.json').items():
 f=original/name;assert dict(bytes=f.stat().st_size,sha256=H(f))==binding
receipt=dict(schema='weak-july200-independent-saved-audit-v1',status='PASS',source_revision='dbe1c51e454ec9de46f613e89b4d412905f2f42f',source_digest=runner.source_pin(),run_inventory_sha256=pin,report_sha256=H(OUT/'REPORT.json'),private_sha256=H(OUT/'PRIVATE.json'),permit_sha256=H(OUT/'PERMIT.json'),supervision_sha256=H(OUT/'SUPERVISION.json'),stage_receipt_sha256=H(OUT/'STAGES.json'),saved_verifier=verified,empty_cached_values_zero=648,empty_new_values_zero=972,nonempty_users=38,empty_users=162,independently_reconciled=reconciled,tolerance_absolute=tolerance,bootstrap_intervals_independently_reconstructed=False,intervals='source-generated pointwise unadjusted; no independent interval verification claimed',extra_fusion_calls=0,extra_scoring_calls=0,extra_bootstrap_calls=0,models_run=0,official433_labels_read=False,final433_seal_unchanged=True)
with (R/'POST-RUN-AUDIT.json').open('xb') as f:f.write(runner.canonical(receipt))
print(json.dumps({'audit_sha256':H(R/'POST-RUN-AUDIT.json'),'audit':receipt,'report':report,'supervision':load(OUT/'SUPERVISION.json'),'stages':load(OUT/'STAGES.json')},indent=2))
