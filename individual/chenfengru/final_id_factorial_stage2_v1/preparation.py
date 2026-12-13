"""Stage 2 seals the frozen Stage 1 route and token identities."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

from individual.chenfengru.final_id_factorial_v1 import intake
from individual.chenfengru.final_id_factorial_v1.preparation import (
    BATCH_ENDS, CONFIG, CONFIG_SHA256, PILOT, TOTAL_SECONDS, WORKER_SECONDS, MessageView,
    check_profiles, plan, profile, require_offline, stats,
)
from individual.chenfengru.final_executor_v1.inputs import OfflineTokenizerRenderer
from individual.chenfengru.final_executor_v1.producer import verify_runtime_packages
from individual.chenfengru.final_executor_v1.storage import read, write_json
from individual.chenfengru.final_llm_constrained_v1.runner import verify_runtime
from individual.chenfengru.final_llm_v1.prompt_contract import digest
from individual.chenfengru.final_llm_v1.synthetic_stress import DEFAULT_MODEL
from individual.chenfengru.final_native_v1.native import require, sha, strict_json

BASE = '4335be2212ee8f2b1bf5a42ff082a884430a7ea3'
STAGE1_INVENTORY = 'e854149d806664cba30c544594c928bbcf1febcf259241696ad40d09898001ee'
STAGE1_PLAN = '61c0e3a7acc0704fb03cdb18fa8ce63da51036f6dc46bd57001677fef387ddc2'
STAGE1_ROWS = 'd813e0878cffb295c9b33a72a4538d9394c9f427e4917e8cb1ac51361daee38f'
CONSTRAINT = 'individual/chenfengru/final_llm_constrained_v1/constraint.py'
STRATEGY = dict(arm='constrained', policy=CONFIG['constraint_policy'],
                constraint_sha256=CONFIG['method_source_sha256'][CONSTRAINT])
PREFLIGHT = 'g2-stage2-preflight-v1'


def source_digest():
    path=Path(__file__).resolve().parent
    repo=path.parents[2]
    outside=subprocess.check_output(['git','diff','--name-only',BASE,'--','.',
                                     f':(exclude){path.relative_to(repo)}'],cwd=repo)
    require(not outside,'frozen Stage 1 source drift')
    require(sha(read(repo/CONSTRAINT))==STRATEGY['constraint_sha256'],'constraint source drift')
    return digest(dict(base=BASE,files={f.name:sha(read(f)) for f in path.glob('*.py')}))


def stage1_evidence(checkout, run):
    """Use only the original verifier at the original checkout and source pin."""
    checkout=checkout.resolve()
    require(checkout!=Path(__file__).resolve().parents[3] and
            subprocess.check_output(['git','rev-parse','HEAD'],cwd=checkout,text=True).strip()==BASE and
            not subprocess.check_output(['git','status','--porcelain'],cwd=checkout),
            'Stage 1 checkout must be clean at the frozen revision')
    env=os.environ.copy()
    env.pop('PYTHONPATH',None)
    subprocess.run([sys.executable,'-E','-B','-m','individual.chenfengru.final_id_factorial_v1.execution',
                    'verify','--run',str(run.resolve()),'--phase','full','--inventory-sha256',STAGE1_INVENTORY],
                   cwd=checkout,env=env,check=True,stdout=subprocess.DEVNULL)
    seal=run/'seals/full'
    raw=read(seal/'INVENTORY.json')
    require(sha(raw)==STAGE1_INVENTORY,'Stage 1 inventory drift')
    inventory=strict_json(raw)
    def member(name):
        data=read(seal/name)
        require(inventory[name]==dict(bytes=len(data),sha256=sha(data)),'Stage 1 member drift')
        return strict_json(data)
    state=member('ledger.json')
    require(state['completion']['kind']=='completed','Stage 1 full completion required')
    return member('PLAN.json'),member('PROFILES.json')['profiles'],state


def check_parity(slots, profiles):
    require(digest(slots)==STAGE1_PLAN and digest(profiles)==STAGE1_ROWS,
            'Stage 2 plan or profile rows differ from Stage 1')


def envelope(slots, profiles):
    return dict(schema=PREFLIGHT,input_pins=intake.PINS,source_sha256=source_digest(),
                config=CONFIG,config_sha256=CONFIG_SHA256,plan_sha256=digest(slots),
                profiles=profiles,strategy=STRATEGY,stage1_inventory_sha256=STAGE1_INVENTORY)


def prepare(may50, may200, checkout, stage1, output):
    require_offline()
    prior_plan,prior_profiles,_=stage1_evidence(checkout,stage1)
    routes,slots=plan(intake.load(may50,may200))
    verify_runtime()
    packages=verify_runtime_packages()
    renderer=OfflineTokenizerRenderer(DEFAULT_MODEL)
    profiles=[profile(route,renderer)[0] for route in routes]
    check_profiles(routes,profiles)
    check_parity(slots,profiles)
    require(slots==prior_plan and profiles==prior_profiles,'Stage 1 and Stage 2 profile parity failure')
    output.mkdir(mode=0o700,parents=False,exist_ok=False)
    write_json(output/'PLAN.json',slots)
    write_json(output/'PROFILES.json',envelope(slots,profiles))
    receipt=dict(stage1_inventory_sha256=STAGE1_INVENTORY,source_sha256=source_digest(),
        config_sha256=CONFIG_SHA256, input_sha256=intake.PINS['archive'],strategy=STRATEGY,packages=packages,
        plan_sha256=digest(slots),profiles_sha256=sha(read(output/'PROFILES.json')),
        profile_rows_sha256=digest(profiles), exact_prompt_and_token_matches=210,repeat_matches=10,
        tokens=stats([p['input_tokens'] for p in profiles]),context_overflows=0,model_calls=0)
    write_json(output/'TOKENIZER-RECEIPT.json',receipt)
    for path in output.iterdir():
        path.chmod(0o400)
    return receipt


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('may50','may200','stage1-checkout','stage1-run','output'):
        parser.add_argument('--'+name,type=Path,required=True)
    a=parser.parse_args()
    os.umask(0o077)
    print(prepare(a.may50,a.may200,a.stage1_checkout,a.stage1_run,a.output))


if __name__=='__main__':
    main()
