import pathlib,sys,json,random,hashlib
ROOT=pathlib.Path('.').resolve();sys.path.insert(0,str(ROOT))
from individual.xiayuqi.cpu_track_a import input_bridge as b
from individual.xiayuqi.cpu_track_a.fusion import fuse
from individual.xiayuqi.cpu_track_a.matched_scoring import binary_ndcg10
from individual.xiayuqi.cpu_track_a.development_comparison import percentile
R=ROOT/'outputs/july-full-independent-evaluation-20261209';C=ROOT/'outputs/temporal-cpu-20261208-v1/run'
assert json.loads((R/'ACCEPTANCE.json').read_bytes())['status']=='PASS'
assert not (R/'SCORING.json').exists()
inv=json.loads((C/'INVENTORY.json').read_bytes())
for n in ['truth-2.json','july-cpu-full50.jsonl','july200-sample.json']:
 assert b.sha((C/n).read_bytes())==inv[n]['sha256']
users=json.loads((C/'july200-sample.json').read_bytes())['users'];selected=set(users)
truth=json.loads((C/'truth-2.json').read_bytes())
cpu={r['user_id']:r for l in (C/'july-cpu-full50.jsonl').open() if (r:=json.loads(l))['user_id'] in selected}
out=json.loads((R/'extracted/outcomes.json').read_bytes());assert [o['user_id'] for o in out]==users
scores={m:[] for m in ['latest_buy','lightgbm','constrained','protected_H3']};ranks={}
for u,o in zip(users,out):
 pool=cpu[u]['full_rankings']['restricted_latest_buy'];assert b.sha(b.canonical(pool))==o['pool_sha256']
 assert o['accepted'] and len(set(o['ranking']))==10 and set(o['ranking'])<=set(pool)
 orders={'latest_buy':pool[:10],'lightgbm':cpu[u]['full_rankings']['lightgbm'][:10],'constrained':o['ranking'],'protected_H3':fuse(cpu[u]['full_rankings']['lightgbm'],o['ranking'],variant='H3')}
 ranks[u]=orders
 for m,rank in orders.items():scores[m].append(binary_ndcg10(rank,set(truth[u])))
nonempty=[i for i,u in enumerate(users) if truth[u]]
metrics={m:dict(users=200,nonempty_users=len(nonempty),mean=sum(v)/200,nonempty_mean=sum(v[i] for i in nonempty)/len(nonempty)) for m,v in scores.items()}
pairs={'H3_minus_latest_buy':('protected_H3','latest_buy'),'H3_minus_CPU':('protected_H3','lightgbm'),'LLM_minus_CPU':('constrained','lightgbm')}
diff={k:[a-c for a,c in zip(scores[m],scores[ref])] for k,(m,ref) in pairs.items()}
draws={k:[] for k in pairs};rng=random.Random(20261209)
for _ in range(10000):
 ix=[rng.randrange(200) for _ in users]
 for k,v in diff.items():draws[k].append(sum(v[i] for i in ix)/200)
summary={'schema':'frozen-july200-protected-H3-comparison-v1','scope':'exposed July development, not official final; no selection correction','metrics':metrics,'paired':{k:dict(mean=sum(v)/200,ci95=[percentile(draws[k],.025),percentile(draws[k],.975)]) for k,v in diff.items()},'H3_order_changed_vs_CPU':sum(ranks[u]['protected_H3']!=ranks[u]['lightgbm'] for u in users),'H3_membership_changed_vs_CPU':sum(set(ranks[u]['protected_H3'])!=set(ranks[u]['lightgbm']) for u in users),'bootstrap':{'draws':10000,'seed':20261209,'engine':'Python Random','unit':'paired user'},'acceptance_sha256':b.sha((R/'ACCEPTANCE.json').read_bytes()),'cpu_inventory_sha256':b.sha((C/'INVENTORY.json').read_bytes()),'native_inventory_sha256':'ea97f740296d82e90bcca292ce166bdd917ec8b6bdce4be826d1a53c85b2b97d','model_calls':0,'fits':0,'teacher_encoder_comparison':'pending teacher artifacts'}
(R/'SCORING.json').write_bytes(b.canonical(summary));(R/'PRIVATE-SCORES.json').write_bytes(b.canonical({'users':users,'scores':scores,'rankings':ranks}))
print(json.dumps(summary,indent=2))
