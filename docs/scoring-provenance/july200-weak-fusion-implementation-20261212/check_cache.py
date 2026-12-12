"""Compare only already-saved scores/rankings to authenticated aggregates."""
import hashlib,json,math,pathlib
R=pathlib.Path(__file__).resolve().parent
J=pathlib.Path('outputs/july-full-independent-evaluation-20261209')
sha=lambda p:hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
assert sha(J/'PRIVATE-SCORES.json')=='412dbf8f572a97904fd83013b876ddff563bfdbd76e4b45b9c5ba04e521a542c'
assert (J/'PRIVATE-SCORES.json').stat().st_size==146454
assert sha(J/'SCORING.json')=='777d215bea881209a543cef07ddd2f2b31323338b62d7ebe3a869050384ad0db'
cache=json.loads((J/'PRIVATE-SCORES.json').read_bytes());historical=json.loads((J/'SCORING.json').read_bytes())
rows=[];tolerance=1e-12
for name,key in [('latest_buy','latest_buy'),('lightgbm','lightgbm'),('constrained','constrained'),('protected_H3','protected_H3')]:
 values=cache['scores'][name];ref=historical['metrics'][key]
 assert len(cache['users'])==len(set(cache['users']))==len(values)==ref['users']==200
 assert all(type(v) in (float,int) and math.isfinite(v) and 0<=v<=1 for v in values)
 total=sum(values)
 measured={'mean':total/200,'nonempty_mean':total/ref['nonempty_users']}
 differences={k:measured[k]-ref[k] for k in measured}
 assert all(abs(d)<=tolerance for d in differences.values())
 rows.append(dict(method=name,users=200,nonempty_users=ref['nonempty_users'],nonempty_count_provenance='authenticated historical aggregate, not newly inferred from scores/truth',saved_vector_means=measured,reference_means={k:ref[k] for k in measured},differences=differences))
orders=cache['rankings'];users=cache['users']
order_changes=sum(orders[u]['protected_H3']!=orders[u]['lightgbm'] for u in users)
member_changes=sum(set(orders[u]['protected_H3'])!=set(orders[u]['lightgbm']) for u in users)
assert order_changes==historical['H3_order_changed_vs_CPU']==200
assert member_changes==historical['H3_membership_changed_vs_CPU']==195
paired_mean=sum(a-b for a,b in zip(cache['scores']['protected_H3'],cache['scores']['lightgbm']))/200
assert abs(paired_mean-historical['paired']['H3_minus_CPU']['mean'])<=tolerance
overlap=sum(len(set(orders[u]['protected_H3'])&set(orders[u]['lightgbm'])) for u in users)/200
out=dict(schema='weak-july200-cache-consistency-v1',status='PASS',cache_sha256=sha(J/'PRIVATE-SCORES.json'),cache_bytes=146454,historical_summary_sha256=sha(J/'SCORING.json'),implementation_authority='https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/55#issuecomment-7652752991',tolerance_absolute=tolerance,methods=rows,H3_order_changes=order_changes,H3_membership_changes=member_changes,H3_mean_CPU_overlap=overlap,overlap_historical_comparison='no prior sealed overlap aggregate found; measured only from existing cached rankings',paired_H3_minus_CPU_mean=paired_mean,paired_reference_mean=historical['paired']['H3_minus_CPU']['mean'],truth_decoded=False,new_real_fusion_calls=0,new_score_calls=0,bootstrap_calls=0,models_run=0,historical_per_user_authentication=False,interpretation='current limited-provenance cache aggregate consistency only; cannot establish historical per-user integrity')
with (R/'CACHE-CONSISTENCY.json').open('xb') as f:f.write((json.dumps(out,sort_keys=True,separators=(',',':'))+'\n').encode())
print(json.dumps(dict(out,receipt_sha256=sha(R/'CACHE-CONSISTENCY.json')),indent=2))
