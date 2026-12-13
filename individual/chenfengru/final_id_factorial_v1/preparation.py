"""Fixed G2 route bindings and offline tokenizer-only preflight."""
import argparse
import json
import math
import os
from pathlib import Path
import statistics
import subprocess

from individual.chenfengru.final_executor_v1.inputs import OfflineTokenizerRenderer, token_hash
from individual.chenfengru.final_executor_v1.producer import verify_runtime_packages
from individual.chenfengru.final_executor_v1.storage import write_json
from individual.chenfengru.final_llm_constrained_v1.runner import verify_runtime
from individual.chenfengru.final_llm_v1.synthetic_stress import DEFAULT_MODEL
from individual.chenfengru.final_llm_v1.prompt_contract import digest
from individual.chenfengru.final_native_v1.native import CONFIG_BYTES, CONFIG_SHA256, require
from . import design, intake

BASE = '52fa1e32559fcee02b826852b2ef4f78fee29380'
CONFIG = json.loads(CONFIG_BYTES)
BATCH_ENDS = (25, 50, 70, 90, 110, 130, 150, 170, 190, 210)
PILOT = BATCH_ENDS[0]
WORKER_SECONDS = 600
TOTAL_SECONDS = 6000


def source_digest():
    path = Path(__file__).resolve().parent
    repo = path.parents[2]
    outside = subprocess.check_output(['git','diff','--name-only',BASE,'--','.',
                                       f':(exclude){path.relative_to(repo)}'],cwd=repo)
    core = subprocess.check_output(['git','diff','--name-only',BASE,'--',
                                    str(path/'design.py'),str(path/'analysis.py')],cwd=repo)
    require(not outside and not core,'frozen source drift')
    from individual.chenfengru.final_native_v1.native import sha
    return digest({f.name:sha(f.read_bytes()) for f in path.glob('*.py')})


def require_offline():
    require(all(os.environ.get(key)=='1' for key in ('HF_HUB_OFFLINE','TRANSFORMERS_OFFLINE')),
            'offline flags required')


def plan(cases):
    routes = design.schedule(cases)
    slots = []
    for i, route in enumerate(routes):
        condition = route.condition
        case = cases[route.user_index]
        rows = json.loads(condition.user_message)['candidate_rows']
        inverse = dict(condition.alias_to_asset)
        require(len(inverse)==50 and set(inverse.values())==set(case.canonical_assets) and
                tuple(inverse[row['alias']] for row in rows)==condition.display and
                all({k:v for k,v in row.items() if k!='alias'}==case.features[inverse[row['alias']]]
                    for row in rows), 'rendered mapping, display or feature drift')
        slots.append(dict(attempt_id=route.route_id,
                          worker_id=f'batch-{next(j for j,end in enumerate(BATCH_ENDS) if i<end):03d}',
                          user_index=route.user_index, condition=condition.name, repeat=route.repeat,
                          pool_sha256=digest(case.canonical_assets), feature_sha256=digest(case.features),
                          mapping_sha256=digest(condition.alias_to_asset), display_sha256=digest(condition.display),
                          prompt_sha256=condition.prompt_sha256))
    return routes, slots


def profile(route, renderer):
    template = CONFIG['chat_template_sha256']
    require(renderer.template_sha256==template,'chat template drift')
    ids = renderer.render(MessageView(route))
    require(0 < len(ids) <= 8192-256,'total context budget exceeded')
    return dict(attempt_id=route.route_id,prompt_sha256=route.condition.prompt_sha256,
                template_sha256=template,input_tokens=len(ids),tokens_sha256=token_hash(ids)), ids


class MessageView:
    """Adapt the pure condition to the frozen engine renderer interface."""
    def __init__(self, route):
        self.route = route

    def to_messages(self):
        return self.route.condition.messages()


def check_profiles(routes, profiles):
    require(type(profiles) is list and len(profiles)==len(routes)==210,'profile count mismatch')
    from individual.chenfengru.final_llm_v1.prompt_contract import valid_sha
    from individual.chenfengru.final_native_v1.native import keys
    originals = {}
    for route, row in zip(routes,profiles):
        keys(row,'attempt_id prompt_sha256 template_sha256 input_tokens tokens_sha256','profile schema')
        valid_sha(row['tokens_sha256'])
        require(row['attempt_id']==route.route_id and row['prompt_sha256']==route.condition.prompt_sha256
                and row['template_sha256']==CONFIG['chat_template_sha256']
                and type(row['input_tokens']) is int and 0<row['input_tokens']<=8192-256,'profile binding mismatch')
        if route.condition.name=='I0':
            values = {k:v for k,v in row.items() if k!='attempt_id'}
            if route.repeat:
                require(values==originals[route.user_index],'repeat token identity mismatch')
            else:
                originals[route.user_index]=values


def stats(vals):
    nums = sorted(vals)
    return dict(min=nums[0],median=statistics.median(nums),p95=nums[math.ceil(.95*len(nums))-1],
                max=nums[-1],total=sum(nums),count=len(nums))


def prepare(may50, may200, output):
    require_offline()
    cases = intake.load(may50,may200)
    routes, slots = plan(cases)
    src = source_digest()
    verify_runtime()
    packages = verify_runtime_packages()
    renderer = OfflineTokenizerRenderer(DEFAULT_MODEL)
    profiles = [profile(route,renderer)[0] for route in routes]
    check_profiles(routes,profiles)
    os.umask(0o077)
    output.mkdir(mode=0o700,parents=False,exist_ok=False)
    from individual.chenfengru.final_native_v1.native import sha
    from individual.chenfengru.final_llm_v1.prompt_contract import canonical
    envelope = dict(schema='g2-stage1-preflight-v1', input_pins=intake.PINS, source_sha256=src,
                    config=CONFIG, config_sha256=CONFIG_SHA256, plan_sha256=digest(slots), profiles=profiles)
    report = dict(schema='g2-input-authentication-v1', pins=intake.PINS, selected_users=50, aligned_rows=2500,
                  recipient_checks=['archive/member/manifest seals','frozen May200 first50 and ordered pools',
                      'feature alignment and precision','counts and normalized popularity against May200'],
                  provenance='new historical reconstruction, not recovered archived rows',
                  sender_reported_decimal_checks=2500, category_affinity_recomputed=False, raw_sources_read=False)
    write_json(output/'INPUT-AUTHENTICATION.json',report)
    write_json(output/'PLAN.json',slots)
    write_json(output/'PROFILES.json',envelope)
    arms = {}
    indexed = {}
    for route,row in zip(routes,profiles):
        name='I0-repeat' if route.repeat else route.condition.name
        arms.setdefault(name,[]).append(row['input_tokens'])
        if not route.repeat:
            indexed.setdefault(route.user_index,{})[name]=row['input_tokens']
    summary = dict(source_sha256=src,config_sha256=CONFIG_SHA256,plan_sha256=digest(slots),
        profiles_sha256=sha(canonical(envelope)),packages=packages,model_revision=CONFIG['resolved_revision'],
        tokenizer_sha256=CONFIG['tokenizer_sha256'],template_sha256=CONFIG['chat_template_sha256'],
        overall=stats([r['input_tokens'] for r in profiles]), per_arm={n:stats(v) for n,v in arms.items()},
        within_user_differences={f'{a}-{b}':stats([v[a]-v[b] for v in indexed.values()])
            for a,b in [('I1','I0'),('I2','I0'),('I3','I0'),('I3','I2'),('I3','I1')]},
        exact_repeat_token_identities=10,context_overflows=0,reserved_output_tokens=256,model_calls=0)
    write_json(output/'TOKENIZER-RECEIPT.json',summary)
    for artifact in output.iterdir():
        artifact.chmod(0o400)
    return summary


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('may50','may200','output'):
        parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args()
    print(json.dumps(prepare(args.may50,args.may200,args.output),sort_keys=True))


if __name__=='__main__':
    main()
