"""Private July archive validation and offline tokenizer-only profiling."""
import argparse
import json
import math
import os
from pathlib import Path
import statistics

from individual.chenfengru.final_executor_v1.inputs import OfflineTokenizerRenderer, token_hash
from individual.chenfengru.final_executor_v1.producer import verify_runtime_packages
from individual.chenfengru.final_executor_v1.storage import atomic, write_json
from individual.chenfengru.final_llm_constrained_v1.runner import verify_runtime
from individual.chenfengru.final_llm_v1.synthetic_stress import DEFAULT_MODEL
from individual.chenfengru.final_llm_v1 import prompt_contract as p
from . import intake
from .cli import require_offline


def render_profiles(prompts, renderer):
    template = json.loads(intake.base.CONFIG_BYTES)['chat_template_sha256']
    intake.base.require(renderer.template_sha256==template, 'tokenizer chat template drift')
    rows = []
    for uid, prepared in prompts.items():
        ids=renderer.render(prepared)
        intake.base.require(1<=len(ids)<=8192, 'July input token budget exceeded')
        rows.append(dict(user_id=uid,prompt_sha256=prepared.prompt_sha256,
                         rendered_token_ids_sha256=token_hash(ids),chat_template_sha256=template,input_tokens=len(ids)))
    return rows


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--handoff',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    require_offline()
    os.umask(0o077)
    args.output.mkdir(mode=0o700,parents=False,exist_ok=False)
    files=intake.load_delivery(args.handoff)
    _, prompts=intake.validate_delivery(files)
    source=intake.source_digest()
    auth=dict(schema='july200-input-authentication-v1',delivery=intake.DELIVERY,
        adapter_source_sha256=source,cpu_source=intake.CPU,cutoff='2021-07-01',
        full_warm_users=10604,eligible_assets=774,selected_users=200,feature_rows=10000,
        sample_seed=20261208,selected_order_sha256=p.digest(list(prompts)),
        pilot_order_sha256=p.digest(list(prompts)[:20]), archive_members=5,
        raw_source_reconstruction_performed=False,model_calls=0)
    write_json(args.output/'INPUT-AUTHENTICATION.json',auth)
    verify_runtime()
    packages=verify_runtime_packages()
    rows=render_profiles(prompts,OfflineTokenizerRenderer(DEFAULT_MODEL))
    cfg=json.loads(intake.base.CONFIG_BYTES)
    raw=p.canonical(dict(schema='july200-token-profiles-v1',delivery=intake.DELIVERY,
              adapter_source_sha256=source,config_sha256=intake.base.CONFIG_SHA256,config=cfg,profiles=rows))
    profile_pin=intake.base.sha(raw)
    intake.accept_files(dict(files,**{'profiles.json':raw}),profile_pin)
    atomic(args.output/'profiles.json',raw)
    counts=sorted(row['input_tokens'] for row in rows)
    receipt=dict(schema='july200-tokenizer-preflight-v1',profiles_sha256=profile_pin,
        adapter_source_sha256=source,config_sha256=intake.base.CONFIG_SHA256,packages=packages,
        model_revision=cfg['resolved_revision'],tokenizer_sha256=cfg['tokenizer_sha256'],
        chat_template_sha256=cfg['chat_template_sha256'],profiles=len(counts),input_token_limit=8192,
        input_tokens_min=counts[0],input_tokens_median=statistics.median(counts),
        input_tokens_p95_nearest_rank=counts[math.ceil(.95*len(counts))-1],input_tokens_max=counts[-1],
        input_tokens_total=sum(counts),budget_violations=0,model_calls=0)
    write_json(args.output/'TOKENIZER-RECEIPT.json',receipt)
    for name in ('profiles.json','INPUT-AUTHENTICATION.json','TOKENIZER-RECEIPT.json'):
        (args.output/name).chmod(0o400)
    print(json.dumps(receipt,sort_keys=True))


if __name__=='__main__':
    main()
