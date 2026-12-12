"""Predeclared 4×4×2 factorial, fresh independent per-case PRNG streams."""
from collections import Counter
from datetime import datetime,timedelta
import hashlib
import json
from pathlib import Path
import random
from individual.chenfengru.final_llm_v1 import prompt_contract as contract
from individual.chenfengru.final_llm_v1.test_prompt_contract import seal
from individual.chenfengru.final_llm_v2.prompt_variant import verify_v1_source

SEED=2026120701
DISTINCT=(4,8,10,20)
EVENTS=(20,60,100,300)


def cases():
    verify_v1_source()
    result=[]
    for distinct in DISTINCT:
        for total in EVENTS:
            for replicate in range(2):
                identity=f'INVENTED-INDEPENDENT-D{distinct}-N{total}-R{replicate}'
                seed=int(hashlib.sha256(contract.canonical(['independent-suite-v1',SEED,identity])).hexdigest(),16)
                rng=random.Random(seed)
                assets=[f'INVENTED-INDEPENDENT-{distinct}-{total}-{replicate}-ASSET-{i:02}' for i in range(50)]
                purchased=rng.sample(assets,distinct)
                visible=distinct if total==20 or replicate==0 else distinct//2
                visible_assets=rng.sample(purchased,visible)
                # Cover all full-history assets before the last20, then varied draws.
                before=[] if total==20 else purchased+[rng.choice(purchased) for _ in range(total-20-distinct)]
                rng.shuffle(before)
                tail=visible_assets+[rng.choices(visible_assets,weights=list(range(1,visible+1)),k=1)[0] for _ in range(20-visible)]
                rng.shuffle(tail)
                selected=tail if total==20 else before+tail
                moments=sorted(rng.sample(range(1,120*86400),total))
                sequence=[dict(asset_id=asset,timestamp=(datetime(2021,1,1)+timedelta(seconds=second)).isoformat(timespec='microseconds'))
                          for asset,second in zip(selected,moments)]
                counts=Counter(selected);last={e['asset_id']:e['timestamp'][:10] for e in sequence}
                buyers={a:rng.randint(1 if counts[a] else 0,500) for a in assets}
                recent=sorted(purchased,key=lambda a:(-contract.as_day(last[a]).toordinal(),a))
                fill=sorted((a for a in assets if a not in counts),key=lambda a:(-buyers[a],a))
                pool=recent+fill
                features=[dict(asset_id=a,historical_buy_count=counts[a],latest_buy_day=last.get(a),
                    buy_age_days=(contract.as_day(contract.CUTOFF)-contract.as_day(last[a])).days if counts[a] else None,
                    distinct_buyers=buyers[a]) for a in pool]
                record=seal(dict(user_id=identity,ordered_candidates=pool,features=features,candidate_buy_sequence=sequence))
                prepared=contract.prepare_prompt(record)
                metadata=dict(case_index=len(result),case_id=identity,distinct_purchased=distinct,total_events=total,
                    replicate=replicate,visible_distinct=len(set(selected[-20:])),generation_seed=str(seed),
                    record_sha256=record['sha256'],prompt_sha256=prepared.prompt_sha256,
                    features_sha256=record['features_sha256'],sequence_sha256=record['sequence_sha256'],
                    alias_sha256=prepared.alias_assignment_sha256,display_sha256=prepared.display_sha256)
                assert len(set(selected))==distinct and metadata['visible_distinct']==visible
                result.append((metadata,prepared))
    return result


def manifest():
    return dict(schema='independent-synthetic-suite-v1',seed=SEED,case_count=32,
                generator_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                cases=[m for m,_ in cases()])


def verify_manifest():
    saved=json.loads((Path(__file__).parent/'fixture-manifest.json').read_text())
    if saved!=manifest():raise ValueError('frozen fixture manifest differs')
    return saved


def schedule():
    verify_manifest()
    output=[]
    for m,p in cases():
        i=m['case_index'];arms=['free','constrained'] if i%2==0 else ['constrained','free']
        output.extend((i,m['total_events'],arm,p) for arm in arms)
    return output
