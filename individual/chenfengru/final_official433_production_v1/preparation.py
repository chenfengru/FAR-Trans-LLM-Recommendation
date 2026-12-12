"""Offline-only Official433 prompt/token preparation."""
import argparse
import json
import math
import os
from pathlib import Path
import statistics
import subprocess

from individual.chenfengru.final_executor_v1.inputs import OfflineTokenizerRenderer, token_hash
from individual.chenfengru.final_executor_v1.producer import verify_runtime_packages
from individual.chenfengru.final_executor_v1.storage import read, write_json
from individual.chenfengru.final_llm_constrained_v1.runner import verify_runtime
from individual.chenfengru.final_llm_v1.synthetic_stress import DEFAULT_MODEL
from individual.chenfengru.final_llm_v1.prompt_contract import digest, valid_sha
from individual.chenfengru.final_native_v1.native import CONFIG_BYTES, CONFIG_SHA256, keys, require, sha
from . import intake

BASE='c72cfa2c8a6a2ece65398e3d7b853ba09330974c'
CONFIG=json.loads(CONFIG_BYTES)
BATCH_ENDS=tuple(range(20,421,20))+(433,)
WORKER_SECONDS=600
TOTAL_SECONDS=6000
STRATEGY=dict(schema='official433-configuration-v1',method='lgbm_qwen3_constrained_h3',
    arm='constrained', cutoff='2021-09-01', constraint_policy=CONFIG['constraint_policy'],
    worker_ends=list(BATCH_ENDS),worker_seconds=WORKER_SECONDS,total_seconds=TOTAL_SECONDS,
    runtime_sha256=CONFIG_SHA256,method_source_sha256=CONFIG['method_source_sha256'])


def source_digest():
    path=Path(__file__).resolve().parent
    repo=path.parents[2]
    outside=subprocess.check_output(['git','diff','--name-only',BASE,'--','.',
                                     f':(exclude){path.relative_to(repo)}'],cwd=repo)
    require(not outside,'frozen July source drift')
    for name,pin in CONFIG['method_source_sha256'].items():
        require(sha(read(repo/name))==pin,'frozen method source drift')
    return digest(dict(base=BASE,files={f.name:sha(read(f)) for f in path.glob('*.py')}))


def require_offline():
    require(all(os.environ.get(k)=='1' for k in ('HF_HUB_OFFLINE','TRANSFORMERS_OFFLINE')),
            'offline flags required')


def plan(prompts):
    require(len(prompts)==len({p.user_id for p in prompts})==433,'Official433 distinct routes required')
    slots=[dict(attempt_id=f'route-{i:03d}',worker_id=f'batch-{i//20:03d}',user_index=i,
        user_sha256=digest(p.user_id),pool_sha256=p.canonical_pool_sha256,
        mapping_sha256=p.alias_assignment_sha256,display_sha256=p.display_sha256,
        prompt_sha256=p.prompt_sha256,record_sha256=p.source_record_sha256)
        for i,p in enumerate(prompts)]
    return prompts,slots


def profile(prompt, slot, renderer, *, enforce_budget=True):
    template=CONFIG['chat_template_sha256']
    require(renderer.template_sha256==template,'chat template drift')
    ids=renderer.render(prompt)
    require(len(ids)>0,'empty token profile')
    if enforce_budget:
        require(len(ids)<=8192-256,'total context budget exceeded')
    return dict(attempt_id=slot['attempt_id'],prompt_sha256=prompt.prompt_sha256,
                template_sha256=template,input_tokens=len(ids),tokens_sha256=token_hash(ids)),ids


def check_profiles(slots, profiles):
    require(type(profiles) is list and len(slots)==len(profiles)==433,'Official433 profile coverage')
    for slot,row in zip(slots,profiles):
        keys(row,'attempt_id prompt_sha256 template_sha256 input_tokens tokens_sha256','profile fields')
        valid_sha(row['tokens_sha256'])
        require(row['attempt_id']==slot['attempt_id'] and row['prompt_sha256']==slot['prompt_sha256']
                and row['template_sha256']==CONFIG['chat_template_sha256']
                and type(row['input_tokens']) is int and 0<row['input_tokens']<=8192-256,'profile binding mismatch')


def envelope(slots, profiles):
    return dict(schema='official433-preflight-v1',input_pins=intake.PINS,source_sha256=source_digest(),
                config=CONFIG,strategy=STRATEGY,config_sha256=CONFIG_SHA256,
                plan_sha256=digest(slots),profiles=profiles)


def prepare(archive, output):
    require_offline()
    prompts,slots=plan(intake.load(archive))
    verify_runtime()
    packages=verify_runtime_packages()
    renderer=OfflineTokenizerRenderer(DEFAULT_MODEL)
    profiles=[profile(p,s,renderer,enforce_budget=False)[0] for p,s in zip(prompts,slots)]
    counts=sorted(row['input_tokens'] for row in profiles)
    overflows=[row['attempt_id'] for row in profiles if row['input_tokens']>8192-256]
    output.mkdir(mode=0o700,parents=False,exist_ok=False)
    write_json(output/'INPUT-AUTHENTICATION.json',dict(schema='official433-input-authentication-v1',
        pins=intake.PINS,handoff_commit='647f03586d4c614f5b834112030dbabfb166e0f0',
        source_sha256=source_digest(),ordered_pools_sha256=intake.CPU_POOLS,
        users=433,eligible_assets=785,feature_rows=21650,candidates_per_user=50,
        historical_checks='strict cutoff, chronology, daily age, counts, last Buy and aligned features',
        raw_source_reconstruction_performed=False,model_calls=0))
    write_json(output/'PLAN.json',slots)
    if not overflows:
        check_profiles(slots,profiles)
        write_json(output/'PROFILES.json',envelope(slots,profiles))
    receipt=dict(schema='official433-tokenizer-receipt-v1',input_pins=intake.PINS,source_sha256=source_digest(),
        config_sha256=CONFIG_SHA256,strategy_sha256=digest(STRATEGY),plan_sha256=digest(slots),
        profiles_sha256=None if overflows else sha(read(output/'PROFILES.json')),packages=packages,users=433,
        eligible_assets=785,feature_rows=21650,min=counts[0],median=statistics.median(counts),
        p95_nearest_rank=counts[math.ceil(.95*len(counts))-1],max=counts[-1],total=sum(counts),
        context_overflows=len(overflows),overflow_route_ids=overflows,reserved_output_tokens=256,model_calls=0)
    write_json(output/'TOKENIZER-RECEIPT.json',receipt)
    for path in output.iterdir():
        path.chmod(0o400)
    return receipt


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('archive','output'):
        parser.add_argument('--'+name,type=Path,required=True)
    a=parser.parse_args()
    os.umask(0o077)
    receipt=prepare(a.archive,a.output)
    print(receipt)
    return 2 if receipt['context_overflows'] else 0


if __name__=='__main__':
    raise SystemExit(main())
