"""Frozen 32-case independent synthetic validation; no automatic execution."""
import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
import subprocess
import sys
import time
from individual.chenfengru.final_llm_v1 import preflight,synthetic_stress as stress
from individual.chenfengru.final_llm_v2.prompt_variant import verify_v1_source
from individual.chenfengru.final_llm_v2.diagnosis import describe
from individual.chenfengru.final_llm_v2.paired_stress import token_profiles,supervise,suite_pin
from individual.chenfengru.final_llm_constrained_v1.constraint import Vocabulary,Processor,POLICY,ALIASES

TOKENIZER_SHA='aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4'
EOS={151645}
from . import suite as fixtures

GENERATION_SHA='270778ad53eaca55a8533d82e6752660fe5d2605c4aa0879b48a50a91f69345f'


def verify_runtime():
    if importlib.metadata.version('mlx-lm')!='0.31.3':raise ValueError('unsupported MLX-LM version')
    path=Path(importlib.metadata.distribution('mlx-lm').locate_file('mlx_lm/generate.py'))
    if hashlib.sha256(path.read_bytes()).hexdigest()!=GENERATION_SHA:
        raise ValueError('installed generation callback semantics changed')



def schedule():
    return fixtures.schedule()


def source_pins():
    root=Path(__file__).resolve().parents[3]
    files=[]
    for directory in ['final_llm_v1','final_llm_v2','final_llm_constrained_v1','final_llm_independent_v1']:
        files+=list((Path(__file__).parent.parent/directory).glob('*.py'))
    files.append(root/'hw2/inference/output_validation.py')
    return {str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(files)}


def snapshot(value,weights=False):
    p=stress._model_snapshot(value,need_weights=weights)
    if hashlib.sha256((p/'tokenizer.json').read_bytes()).hexdigest()!=TOKENIZER_SHA:
        raise ValueError('pinned tokenizer bytes changed')
    return p


def first_divergence(left,right):
    try:a=json.loads(left);b=json.loads(right)
    except (ValueError,TypeError):return None
    if not isinstance(a,list) or not isinstance(b,list):return None
    for i,(x,y) in enumerate(zip(a,b),1):
        if x!=y:return i
    return None if len(a)==len(b) else min(len(a),len(b))+1


def worker(args):
    path=args.output/'worker.json'
    state=dict(status='starting',synthetic_only=True,attempts=[],fallback_used=False,
        policy=POLICY,model_revision=stress.PINNED_REVISION,model_config_sha256=stress.EXPECTED_CONFIG_SHA256)
    preflight._write_json(path,state)
    try:
        verify_runtime()
        model_path=snapshot(args.model,True)
        import mlx.core as mx
        from mlx_lm import load,stream_generate
        from mlx_lm.models.cache import make_prompt_cache
        from mlx_lm.sample_utils import make_sampler
        began=time.perf_counter()
        model,tokenizer=load(str(model_path),tokenizer_config={'trust_remote_code':False});mx.synchronize()
        state['load_seconds']=time.perf_counter()-began
        if set(tokenizer.eos_token_ids)!=EOS:raise ValueError('EOS identity drift')
        vocab=Vocabulary.from_tokenizer(tokenizer,EOS)
        suite=schedule();profiles,tokens=token_profiles(tokenizer,suite,8192)
        if stress._suite_digest(profiles)!=args.expected_tokens or suite_pin(suite)!=args.expected_suite:
            raise ValueError('parent/child token or prompt drift')
        state.update(status='generating',token_profiles=profiles,eos_token_ids=sorted(EOS),
            packages={p:preflight._package_version(p) for p in ['mlx','mlx-lm','transformers','tokenizers']})
        for (i,n,arm,prompt),ids in zip(suite,tokens):
            if set(prompt.aliases_in_display)!=ALIASES:raise ValueError('supplied alias pool differs')
            proc=Processor(vocab,prompt_tail=ids[-1:]) if arm=='constrained' else None
            a=dict(case_index=i,events=n,arm=arm,raw='',status='generating',accepted=False,fallback_used=False)
            state['attempts'].append(a);preflight._write_json(path,state)
            chunks=[];last=None;stream=None;error=None;mx.random.seed(0);began=time.perf_counter()
            try:
                kwargs=dict(max_tokens=256,sampler=make_sampler(temp=0.0),prompt_cache=make_prompt_cache(model),
                            kv_bits=None,max_kv_size=None,prefill_step_size=2048)
                if proc is not None:kwargs['logits_processors']=[proc]
                stream=stream_generate(model,tokenizer,ids,**kwargs)
                for event in stream:chunks.append(event.text);last=event
            except BaseException as exc:error=exc;raise
            finally:
                a.update(raw=''.join(chunks),input_tokens=len(ids),output_tokens=int(last.generation_tokens) if last else None,
                         native_eos=bool(last and last.token in EOS),finish_reason=last.finish_reason if last else None,
                         generation_seconds=time.perf_counter()-began)
                if proc is not None:a['constraint']=proc.telemetry()
                if stream is not None:
                    try:stream.close()
                    except Exception as exc:
                        if error is None:raise
                        a['cleanup_error']=str(exc)
                preflight._write_json(path,state)
            mx.synchronize()
            a['generation_seconds']=time.perf_counter()-began
            a.update(describe(a['raw'],prompt))
            complete=bool(last and a['native_eos'] and last.finish_reason=='stop')
            if proc is not None:proc.validate_final(a['raw'],complete)
            a.update(status='completed',accepted=bool(complete and a['strict_raw_valid']),memory=stress._memory(mx),
                     eos_completion='constraint_enforced' if proc else 'free_form_observed')
            preflight._write_json(path,state)
        state['status']='completed';preflight._write_json(path,state)
        return 0
    except BaseException as exc:
        state.update(status='error',error=type(exc).__name__+': '+str(exc));preflight._write_json(path,state)
        return 1


def validate(evidence,profiles):
    if (evidence.get('policy')!=POLICY or evidence.get('model_revision')!=stress.PINNED_REVISION
            or evidence.get('model_config_sha256')!=stress.EXPECTED_CONFIG_SHA256):
        raise ValueError('worker policy or model identity mismatch')
    if evidence.get('status')!='completed' or evidence.get('token_profiles')!=profiles:
        raise ValueError('incomplete or mismatched evidence')
    if len(evidence['attempts'])!=64:raise ValueError('missing attempts')
    for a,(i,n,arm,p) in zip(evidence['attempts'],schedule()):
        if (a['case_index'],a['events'],a['arm'])!=(i,n,arm) or a['fallback_used'] is not False:
            raise ValueError('attempt identity mismatch')
        d=describe(a['raw'],p)
        if any(a.get(k)!=v for k,v in d.items()):raise ValueError('raw statistics disagree')
        accepted=bool(d['strict_raw_valid'] and a['native_eos'] and a['finish_reason']=='stop')
        if a['accepted']!=accepted:raise ValueError('acceptance mismatch')
        if arm=='constrained':
            from individual.chenfengru.final_llm_constrained_v1.constraint import State
            if State().advance(a['raw']).phase!='done' or a.get('eos_completion')!='constraint_enforced':
                raise ValueError('constrained completion mismatch')
    pairs=[]
    for i in range(32):
        arms={a['arm']:a for a in evidence['attempts'] if a['case_index']==i}
        pairs.append(dict(case_index=i,first_divergence_rank=first_divergence(arms['free']['raw'],arms['constrained']['raw'])))
    selected=[a for a in evidence['attempts'] if a['arm']=='constrained']
    times=sorted(a['generation_seconds'] for a in selected)
    runtime_ok=sum(times)/32<=8 and times[30]<=12
    return dict(pairs=pairs,counts={arm:sum(a['accepted'] for a in evidence['attempts'] if a['arm']==arm)
                                  for arm in ['free','constrained']},
        runtime_gate=runtime_ok,constrained_mean_seconds=sum(times)/32,
        constrained_p95_nearest_rank_seconds=times[30],
        constrained_eos=sum(a['native_eos'] for a in selected),
        constrained_duplicates=sum(a['duplicate_count'] for a in selected),
        constrained_out_of_pool=sum(a['unknown_alias_slots'] for a in selected))


def report(result):
    lines=['# Frozen V1 free-form versus constrained decoding', '',
        'Synthetic-only. Constraint-enforced EOS is not spontaneous instruction compliance. '
        'No fallback, retry or output repair. Processor time includes Python/Metal synchronization and telemetry; '
        'it is not isolated CPU overhead. MLX peaks are cumulative worker allocator high-water marks.', '',
        '| Case | Full/visible distinct | Events | Arm | Accepted | Unique | Duplicates | Bought/unbought unique | EOS | Input/output tokens | Gen seconds | Processor seconds | Masked argmax count | MLX peak bytes |',
        '|---|---|---:|---|---|---:|---:|---|---|---|---:|---:|---:|---:|']
    for a in result.get('evidence',{}).get('attempts',[]):
        c=a.get('constraint',{})
        case=result['fixture_manifest']['cases'][a['case_index']]
        lines.append(f"| {case['case_id']} | {case['distinct_purchased']}/{case['visible_distinct']} | {a['events']} | {a['arm']} | {a['accepted']} | {a.get('unique_alias_count')} | {a.get('duplicate_count')} | {a.get('historically_purchased_unique_recommended')}/{a.get('unpurchased_unique_recommended')} | {a.get('native_eos')} | {a.get('input_tokens')}/{a.get('output_tokens')} | {a.get('generation_seconds')} | {c.get('processor_seconds')} | {c.get('masked_argmax_interventions')} | {a.get('memory',{}).get('mlx_peak_bytes_since_worker_start')} |")
    lines+=['','## Raw synthetic rankings','']
    for a in result.get('evidence',{}).get('attempts',[]):
        lines.append(f"- case {a['case_index']} events {a['events']} {a['arm']}: `{a['raw']}`")
    lines+=['','First divergence uses one-based alias rank; null means identical parsed lists, or unavailable for malformed JSON (inspect raw evidence).',
            json.dumps(result.get('summary',{}),indent=2),'',
            'Operational status: '+result['status']+'; engineering gate: '+str(result.get('engineering_gate_pass')),
            '32 accepted constrained outputs and the prespecified runtime gate establish only synthetic engineering compliance, not ranking quality.']
    return '\n'.join(lines)+'\n'


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--phase',choices=['contract','tokens','mlx','_worker'],default='contract')
    parser.add_argument('--model',default=stress.DEFAULT_MODEL)
    parser.add_argument('--output',type=Path)
    parser.add_argument('--expected-tokens',help=argparse.SUPPRESS);parser.add_argument('--expected-suite',help=argparse.SUPPRESS)
    args=parser.parse_args(argv);preflight.offline_environment()
    if args.phase=='_worker':
        if not(args.output and args.expected_tokens and args.expected_suite):parser.error('worker pins missing')
        return worker(args)
    suite=schedule()
    frozen=fixtures.verify_manifest()
    root=Path(__file__).resolve().parents[3]
    r=dict(policy=POLICY,synthetic_only=True,source_sha256=source_pins(),suite_sha256=suite_pin(suite),
           fixture_manifest=frozen,fixture_manifest_sha256=hashlib.sha256((Path(__file__).parent/'fixture-manifest.json').read_bytes()).hexdigest(),
           runtime_limits=dict(mean_constrained_seconds=8,p95_nearest_rank_seconds=12,whole_worker_deadline_seconds=600),
           execution_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip(),
           tokenizer_sha256=TOKENIZER_SHA,generation_source_sha256=GENERATION_SHA,
           frozen_settings=dict(temperature=0.0,seed=0,max_input_tokens=8192,max_output_tokens=256,
             enable_thinking=False,model_revision=stress.PINNED_REVISION,timeout_seconds=600,
             prefill_step_size=2048,kv_bits=None,max_kv_size=None),
           model_calls_executed=False,status='prepared')
    if args.phase=='contract':print(json.dumps(r,indent=2));return 0
    verify_runtime()
    p=snapshot(args.model,args.phase=='mlx')
    from transformers import AutoTokenizer
    tokenizer=AutoTokenizer.from_pretrained(str(p),local_files_only=True,trust_remote_code=False)
    vocab=Vocabulary.from_tokenizer(tokenizer,EOS)
    profiles,_=token_profiles(tokenizer,suite,8192)
    r.update(token_profiles=profiles,token_fragments=len(vocab.fragments),completion_token_bound=62)
    if args.phase=='tokens':print(json.dumps(r,indent=2));return 0
    if args.output is None:parser.error('new --output required')
    args.output=args.output.expanduser().absolute();args.output.mkdir(mode=0o700,parents=True,exist_ok=False)
    preflight._write_json(args.output/'comparison.json',r)
    command=[sys.executable,'-B','-m','individual.chenfengru.final_llm_independent_v1.runner',
        '--phase','_worker','--model',str(p),'--output',str(args.output),
        '--expected-tokens',stress._suite_digest(profiles),'--expected-suite',r['suite_sha256']]
    r['model_calls_executed']=None  # Unknown until returned evidence is validated.
    worker_began=time.perf_counter()
    supervision=supervise(command,args.output,600);r['supervised_wall_seconds']=time.perf_counter()-worker_began;r['supervision']=supervision;r['status']=supervision['status']
    w=args.output/'worker.json'
    if supervision['termination_confirmed'] and w.exists():r['evidence']=json.loads(w.read_text())
    gate=False
    if supervision['status']=='completed':
        try:
            r['summary']=validate(r['evidence'],profiles);gate=(r['summary']['counts']['constrained']==32 and r['summary']['constrained_eos']==32
                and r['summary']['constrained_duplicates']==0 and r['summary']['constrained_out_of_pool']==0
                and r['summary']['runtime_gate'])
            r['model_calls_executed']=True
        except (ValueError,KeyError,TypeError) as exc:r.update(status='invalid_evidence',error=str(exc))
    r['operational_failure']=r['status']!='completed'
    r['engineering_gate_pass']=gate;preflight._write_json(args.output/'comparison.json',r)
    with (args.output/'REPORT.md').open('x') as f:f.write(report(r))
    print(json.dumps(dict(output=str(args.output),status=r['status'],engineering_gate_pass=gate)))
    return 0 if gate else 2


if __name__=='__main__':raise SystemExit(main())
