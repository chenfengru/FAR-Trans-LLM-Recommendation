"""Saved-artifact availability/provenance only; never fuses, scores or bootstraps."""
import hashlib,json,math,pathlib,zipfile
R=pathlib.Path(__file__).resolve().parent
C=pathlib.Path('outputs/temporal-cpu-20261208-v1/run')
J=pathlib.Path('outputs/july-full-independent-evaluation-20261209')
H=lambda p:hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
load=lambda p:json.loads(pathlib.Path(p).read_bytes())
canonical=lambda v:(json.dumps(v,sort_keys=True,ensure_ascii=True,separators=(',',':'),allow_nan=False)+'\n').encode()
pins={};checks=[]
def check(ok,label):
 if not ok:raise AssertionError(label)
 checks.append(label)
check(H(C/'INVENTORY.json')=='065c723bc1bbba04da6865affc92e79897a600f1470af8f94ef128a40a3a3746','external original two-window CPU inventory')
inv=load(C/'INVENTORY.json')
for name in ['lightgbm-model.txt','july-cpu-full50.jsonl','july200-sample.json','july200-inputs.json','snapshot-2-inputs.json','truth-2.json','PRIVATE-PER-USER.json','PROTOCOL.json','SOURCE-PINS.json']:
 p=C/name;check(dict(bytes=p.stat().st_size,sha256=H(p))==inv[name],'original CPU sealed '+name);pins['cpu/'+name]=inv[name]
check(H(C/'lightgbm-model.txt')=='2d211d778b6da1d8209825a1e00d76156b79f9250e8f5a13027fbaeff9875d7e','original March+May Booster, not expanded model')
archive=J/'pilot.zip'
check(H(archive)=='cb7d92c5d980630a4129704725f60aa9d80f12d8a7caf7f50c8834fa3cb07937','external original July full native archive')
check(H(J/'extracted/INVENTORY.json')=='ea97f740296d82e90bcca292ce166bdd917ec8b6bdce4be826d1a53c85b2b97d','external native inventory')
native=load(J/'extracted/INVENTORY.json')
with zipfile.ZipFile(archive) as z:
 check(z.testzip() is None and len(z.namelist())==296,'original296 native archive members/CRC')
 for name,pin in native['files'].items():
  raw=z.read(name);check(dict(size=len(raw),sha256=hashlib.sha256(raw).hexdigest())==pin and raw==(J/'extracted'/name).read_bytes(),'native sealed original '+name)
check(H(J/'ACCEPTANCE.json')=='4befed8de3db0976ebf07846711e2ef0187d99aa98bc2c5df1c03e5f021c84a0' and load(J/'ACCEPTANCE.json')['status']=='PASS','existing independent native acceptance')
prov=J/'yuqi-july200-scoring-provenance-v1.zip'
check(H(prov)=='67a01d1c0363a90e81e4bf55fc39e74ba72ed1e74d508a7fa7554423ae6ded88','external historical scoring provenance ZIP')
with zipfile.ZipFile(prov) as z:
 inv2=json.loads(z.read('INVENTORY.json'))
 for name,pin in inv2.items():
  raw=z.read(name);check(dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())==pin and raw==(J/'shareable-provenance'/name).read_bytes(),'historical provenance sealed '+name)
for n in ['SCORING.json','SCORING-RECEIPT.json','score.py','ACCEPTANCE.json']:
 check((J/n).read_bytes()==(J/'shareable-provenance'/n).read_bytes(),'historical source/receipt unchanged '+n)
pins.update({'july-native.zip':dict(bytes=archive.stat().st_size,sha256=H(archive)),'native-inventory.json':dict(bytes=(J/'extracted/INVENTORY.json').stat().st_size,sha256=H(J/'extracted/INVENTORY.json')),'july-scoring-provenance.zip':dict(bytes=prov.stat().st_size,sha256=H(prov))})
users=load(C/'july200-sample.json')['users'];bundle=load(C/'july200-inputs.json');outputs=load(J/'extracted/outcomes.json')
check(len(users)==len(set(users))==len(outputs)==200 and bundle['manifest']['selected_users']==users and [o['user_id'] for o in outputs]==users,'exact original200 roster/order')
check((J/'extracted/inputs/inputs.json').read_bytes()==(C/'july200-inputs.json').read_bytes(),'native input and CPU historical bridge exact byte equality')
selected=set(users);cpu={r['user_id']:r for line in (C/'july-cpu-full50.jsonl').read_bytes().splitlines() if (r:=json.loads(line))['user_id'] in selected}
cache=load(J/'PRIVATE-SCORES.json');cpu_cache=load(C/'PRIVATE-PER-USER.json');indices={u:i for i,u in enumerate(cpu_cache['users'])}
check(cache['users']==users and set(cache)=={'users','scores','rankings'} and set(cache['rankings'])==selected,'existing private cache exact roster/shape')
check(set(cache['scores'])=={'latest_buy','lightgbm','constrained','protected_H3'} and all(len(v)==200 and all(type(x) in (float,int) and math.isfinite(x) and 0<=x<=1 for x in v) for v in cache['scores'].values()),'all saved private score vector lengths/ranges, no mean recomputation')
check(cache['scores']['lightgbm']==[cpu_cache['scores']['lightgbm'][indices[u]] for u in users] and cache['scores']['latest_buy']==[cpu_cache['scores']['restricted_latest_buy'][indices[u]] for u in users],'cached CPU/LatestBuy vectors equal authenticated original subset without rescoring')
for uid,record,out in zip(users,bundle['records'],outputs):
 pool=record['payload']['ordered_candidates'];original=cpu[uid]['full_rankings']['restricted_latest_buy'];order=cpu[uid]['full_rankings']['lightgbm'];ranks=cache['rankings'][uid]
 check(pool==original and out['pool_sha256']==hashlib.sha256(canonical(pool)).hexdigest() and len(set(order))==50 and set(order)==set(pool),'same ordered candidate pool '+hashlib.sha256(uid.encode()).hexdigest())
 check(out['accepted'] is True and len(set(out['ranking']))==10 and set(out['ranking'])<=set(pool),'existing accepted LLM original-asset Top10 '+hashlib.sha256(uid.encode()).hexdigest())
 check(ranks['lightgbm']==order[:10] and ranks['latest_buy']==pool[:10] and ranks['constrained']==out['ranking'],'existing cached predictions agree with sealed outputs '+hashlib.sha256(uid.encode()).hexdigest())
 check(len(ranks['protected_H3'])==len(set(ranks['protected_H3']))==10 and set(ranks['protected_H3'])<=set(pool) and ranks['protected_H3'][:3]==order[:3],'existing H3 structure/prefix, no regeneration '+hashlib.sha256(uid.encode()).hexdigest())
protocol=load(C/'PROTOCOL.json');scoring=load(J/'shareable-provenance/PROTOCOL.json');summary=load(J/'SCORING.json')
check(protocol['validation']['cutoff']==scoring['cutoff']=='2021-07-01' and protocol['validation']['end_exclusive']==scoring['end_exclusive']=='2021-08-30','original sixty-day July contract')
check(summary['metrics']['lightgbm']['mean']==.08354799588045124 and summary['metrics']['protected_H3']['mean']==.08338273878019246 and summary['metrics']['lightgbm']['users']==200 and summary['metrics']['lightgbm']['nonempty_users']==38,'reuse sealed aggregate references, no scoring')
for name,pin in scoring['source_sha256'].items():check(H(pathlib.Path('individual/xiayuqi/cpu_track_a')/name)==pin,'existing frozen score/fusion helper unchanged '+name)
cache_pin=dict(bytes=(J/'PRIVATE-SCORES.json').stat().st_size,sha256=H(J/'PRIVATE-SCORES.json'))
pins['PRIVATE-SCORES.json']=dict(**cache_pin,trust='current local byte measurement; no pre-existing external pin found in prior inventories/receipts or hash-reference search')
final=pathlib.Path('outputs/official433-h3-final-20261212/predictions.csv')
check(H(final)=='847c202a71e7270baa0fd2fb8b30cd78b38cdf73f3c55eb507f49686b2bd6eac','final433 file remains unchanged, byte hash only')
receipt=dict(schema='july200-weak-fusion-preparation-evidence-v1',status='artifacts_present_conditional_not_execution_ready',users=200,nonempty_users=38,empty_users=162,counts_provenance='existing sealed SCORING aggregates; truth not decoded',cutoff='2021-07-01',end_exclusive='2021-08-30',eligible_assets=774,model='original March+May',pins=pins,checks_passed=len(checks),cpu_cache_vectors_authenticated_by_original_subset=True,private_H3_cache_historical_external_pin_available=False,blockers=['No pre-existing external seal for PRIVATE-SCORES.json incl H3 per-user vector/rankings. Obtain an existing independent historical receipt if available, or have Chen explicitly review/accept the newly measured current cache pin and its limited historical provenance before any experiment. Do not regenerate or rescore references to fill the gap.'],truth_content_parsed=False,raw_datasets_read=False,fusion_calls=0,new_predictions=0,scoring_calls=0,bootstrap_calls=0,model_calls=0,fits=0,official433_labels_read=False,final433_changed=False)
for name,value in [('FEASIBILITY.json',receipt),('CHECKS.json',checks)]:
 with (R/name).open('xb') as f:f.write(canonical(value))
print(json.dumps(dict(receipt,receipt_sha256=H(R/'FEASIBILITY.json')),indent=2))
