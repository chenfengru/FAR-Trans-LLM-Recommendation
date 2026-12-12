"""Read-only authenticated Stage 1 versus Stage 2 comparison."""
import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import mean

from individual.chenfengru.final_id_factorial_v1 import analysis, design
from individual.chenfengru.final_executor_v1.storage import read
from individual.chenfengru.final_native_v1.native import require, strict_json
from . import execution, preparation


def compare(routes, free, constrained):
    """Apply the unchanged estimands and pair only complete eight-output users."""
    stage1=analysis.analyze(routes,free)
    stage2=analysis.analyze(routes,constrained)
    pairs={}
    transitions={arm:Counter() for arm in (*design.CONDITIONS,'I0-repeat')}
    accepted_transitions={arm:Counter() for arm in transitions}
    for route in routes:
        a,b=[analysis.accept(route,attempts[route.route_id]) for attempts in (free,constrained)]
        arm='I0-repeat' if route.repeat else route.condition.name
        transitions[arm][f'{a[0]}->{b[0]}']+=1
        accepted_transitions[arm][f'{a[2]}->{b[2]}']+=1
        if not route.repeat:
            pairs.setdefault(route.user_index,{})[arm]=(a[3],b[3])

    gains=[]
    for quartet in pairs.values():
        if any(rank is None for pair in quartet.values() for rank in pair):
            continue
        sensitivities=[]
        for i in range(2):
            def dissimilarity(a,b):
                return analysis._pair(quartet[a][i],quartet[b][i])['dissimilarity']
            sensitivities.append(((dissimilarity('I0','I1')+dissimilarity('I2','I3'))/2,
                                  (dissimilarity('I0','I2')+dissimilarity('I1','I3'))/2))
        left,right=sensitivities
        gains.append((left[0]-right[0],left[1]-right[1],0))
    bootstrap=analysis._bootstrap(gains)
    def planned_validity(stage):
        return dict(planned=stage['planned_routes'],
                    raw_valid=sum(a['raw_validity']['valid'] for a in stage['arms'].values()),
                    accepted=sum(a['accepted'] for a in stage['arms'].values()))
    return dict(stage1=stage1,stage2=stage2,
                unconditional_validity=dict(stage1=planned_validity(stage1),stage2=planned_validity(stage2)),
                paired_raw_validity={k:dict(v) for k,v in transitions.items()},
                paired_disposition={k:dict(v) for k,v in accepted_transitions.items()},
                paired=dict(unit='users with all eight main outputs accepted',users=len(gains),
                            G_ID=bootstrap['id_sensitivity'],G_Pos=bootstrap['position_sensitivity'],
                            draws=analysis.DRAWS,seed=analysis.SEED))


def attempts(state):
    return {a['attempt_id']:analysis.Attempt(
        'operational_failure' if a['status']=='generation_error' else a['status'],
        a['raw'],a['eos'],a['finish_reason']) for a in state['attempts']}


def verified_comparison(checkout, stage1, stage2, pin):
    slots1,profiles1,free=preparation.stage1_evidence(checkout,stage1)
    run=execution.Run(stage2)
    constrained,_=execution.verify(run,'full',pin)
    _,routes,slots,profiles=run.reconstruct()
    require(slots==slots1 and profiles==profiles1,'comparison plan/profile parity failure')
    result=compare(routes,attempts(free),attempts(constrained))
    directory=stage2/'seals/full'
    raw_inventory=read(directory/'INVENTORY.json')
    require(execution.sha(raw_inventory)==pin,'Stage 2 inventory drift')
    inventory=strict_json(raw_inventory)
    rows=[]
    for a in constrained['attempts']:
        if a['status']!='completed':
            continue
        name=f'workers/{a["worker_id"]}/metrics-{a["attempt_id"]}.json'
        raw=read(directory/name)
        require(inventory[name]==dict(bytes=len(raw),sha256=execution.sha(raw)),
                'constraint metric inventory mismatch')
        rows.append((a['elapsed_seconds'],strict_json(raw)['telemetry']['constraint']))
    result['constraint_telemetry']=dict(completed_routes=len(rows),
        mean_attempt_seconds=mean(t for t,_ in rows) if rows else None,
        mean_processor_seconds=mean(t['processor_seconds'] for _,t in rows) if rows else None,
        forced_steps=sum(t['forced_steps'] for _,t in rows),
        masked_argmax_interventions=sum(t['masked_argmax_interventions'] for _,t in rows))
    result['stage1_inventory_sha256']=preparation.STAGE1_INVENTORY
    result['stage2_inventory_sha256']=pin
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('stage1-checkout','stage1-run','stage2-run'):
        parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--inventory-sha256',required=True)
    args=parser.parse_args()
    print(json.dumps(verified_comparison(args.stage1_checkout,args.stage1_run,args.stage2_run,
                                         args.inventory_sha256),sort_keys=True))


if __name__=='__main__':
    main()
