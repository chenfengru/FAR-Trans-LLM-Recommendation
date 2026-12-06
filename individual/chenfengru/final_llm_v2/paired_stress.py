"""Synthetic-only paired V1/V2 executor. Model calls require explicit --phase mlx."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time

from individual.chenfengru.final_llm_v1 import preflight, synthetic_stress as stress
from . import prompt_variant as variant
from .diagnosis import describe, diagnose_receipt


def suite_pin(suite):
    return preflight.sha_bytes(preflight.json_bytes([[i,n,v,p.prompt_sha256] for i,n,v,p in suite]))


def token_profiles(tokenizer,suite,limit):
    profiles=[];tokens=[]
    for i,n,v,p in suite:
        item=preflight.token_summary(tokenizer,p.to_messages(),limit=limit)
        profiles.append(dict(case_index=i,events=n,variant=v,prompt_sha256=p.prompt_sha256,
            input_tokens=item['input_tokens'],rendered_token_ids_sha256=item['rendered_token_ids_sha256'],
            chat_template_sha256=item['chat_template_sha256']))
        tokens.append(preflight.rendered_ids(tokenizer,p.to_messages()))
    if len({x['chat_template_sha256'] for x in profiles})!=1:
        raise ValueError('Chat template drift')
    return profiles,tokens


def source_pins():
    root=Path(__file__).resolve().parents[3]
    files=list(Path(__file__).parent.glob('*.py'))
    files += list((Path(__file__).parent.parent/'final_llm_v1').glob('*.py'))
    files.append(root/'hw2/inference/output_validation.py')
    return {str(p.relative_to(root)):preflight.sha_bytes(p.read_bytes()) for p in sorted(files)}


def contract_summary():
    pairs=variant.pairs()
    return dict(synthetic_only=True,model_loaded=False,case_event_counts=list(stress.CASE_COUNTS),
        original_v1_commit=variant.V1_SOURCE_COMMIT, mapping_namespace=stress.contract.SCHEMA,
        prompt_variants=dict(v1=stress.contract.SCHEMA,v2=variant.VARIANT),
        model_revision=stress.PINNED_REVISION,model_config_sha256=stress.EXPECTED_CONFIG_SHA256,
        mapping_namespace_unchanged=True,system_v2_sha256=variant.SYSTEM_SHA256,
        v1_system_sha256=hashlib.sha256(stress.contract.SYSTEM_MESSAGE.encode()).hexdigest(),
        paired_suite_sha256=suite_pin(variant.schedule()),source_sha256=source_pins(),
        cases=[dict(events=n,v1_prompt_sha256=a.prompt_sha256,v2_prompt_sha256=b.prompt_sha256,
                    alias_assignment_sha256=a.alias_assignment_sha256,display_sha256=a.display_sha256,
                    feature_sha256=a.feature_sha256,sequence_sha256=a.sequence_sha256,
                    source_record_sha256=a.source_record_sha256,
                    user_message_sha256=hashlib.sha256(a.user_message.encode()).hexdigest()) for n,a,b in pairs],
        interpretation='Only system text changes; schema/prompt hashes are variant metadata. No V2 model result exists until explicit execution.')


def worker(args):
    preflight.offline_environment()
    suite=variant.schedule()
    if suite_pin(suite)!=args.expected_suite:
        raise ValueError('Parent/child prompt suite drift')
    path=Path(args.output)/'paired_worker.json'
    state=dict(status='starting',synthetic_only=True,attempts=[],fallback_used=False,
               expected_calls=16,model_revision=stress.PINNED_REVISION)
    preflight._write_json(path,state)
    try:
        snapshot=stress._model_snapshot(args.model,need_weights=True)
        began=time.perf_counter()
        import mlx.core as mx
        from mlx_lm import load,stream_generate
        from mlx_lm.models.cache import make_prompt_cache
        from mlx_lm.sample_utils import make_sampler
        model,tokenizer=load(str(snapshot),tokenizer_config={'trust_remote_code':False})
        mx.synchronize()
        state['model_load_seconds']=time.perf_counter()-began
        profiles,tokens=token_profiles(tokenizer,suite,args.max_input_tokens)
        if stress._suite_digest(profiles)!=args.expected_tokens:
            raise ValueError('Parent/child rendered token profile drift')
        state.update(status='generating',token_profiles=profiles,eos_token_ids=sorted(tokenizer.eos_token_ids),
            tokenizer_identity=str(getattr(tokenizer,'name_or_path','unknown')),
            package_versions={p:preflight._package_version(p) for p in ('mlx','mlx-lm','transformers','tokenizers')},
            model_config_sha256=stress.EXPECTED_CONFIG_SHA256)
        preflight._write_json(path,state)
        for (i,n,v,p),ids in zip(suite,tokens):
            attempt=dict(case_index=i,events=n,variant=v,status='generating',raw_synthetic_output='',
                input_tokens=len(ids),output_tokens=None,native_eos=None,finish_reason=None,
                generation_seconds=None,fallback_used=False,strict_raw_valid=None,method_accepted=False)
            state['attempts'].append(attempt);preflight._write_json(path,state)
            mx.random.seed(0)
            chunks=[];last=None;stream=None;original_error=None;began=time.perf_counter()
            try:
                stream=stream_generate(model,tokenizer,ids,max_tokens=args.max_output_tokens,
                    sampler=make_sampler(temp=0.0),prompt_cache=make_prompt_cache(model),
                    kv_bits=None,max_kv_size=None,prefill_step_size=2048)
                for event in stream:
                    chunks.append(event.text);last=event
            except BaseException as exc:
                original_error=exc
                raise
            finally:
                attempt.update(raw_synthetic_output=''.join(chunks),
                    output_tokens=int(last.generation_tokens) if last else None,
                    native_eos=bool(last.token in tokenizer.eos_token_ids) if last else None,
                    finish_reason=last.finish_reason if last else None,
                    generation_seconds=time.perf_counter()-began)
                if stream is not None:
                    try:
                        stream.close()
                    except Exception as exc:
                        if original_error is None:
                            raise
                        attempt['cleanup_error']=type(exc).__name__+': '+str(exc)
                preflight._write_json(path,state)
            mx.synchronize()
            attempt.update(describe(attempt['raw_synthetic_output'],p))
            complete=bool(last and last.finish_reason=='stop' and attempt['native_eos'])
            attempt.update(status='completed',method_accepted=bool(complete and attempt['strict_raw_valid']),
                           memory=stress._memory(mx))
            preflight._write_json(path,state)
        state['status']='completed';preflight._write_json(path,state)
        return 0
    except BaseException as exc:
        state.update(status='error',error=type(exc).__name__+': '+str(exc))
        preflight._write_json(path,state)
        return 1


def supervise(command,output,timeout):
    """One worker only. Bound execution, stop it, verify exit; never retry."""
    process=None;actions=[];error=None;status='error'
    with (output/'worker.stdout').open('x') as stdout,(output/'worker.stderr').open('x') as stderr:
        try:
            process=subprocess.Popen(command,stdout=stdout,stderr=stderr,env=os.environ.copy())
            try:
                process.wait(timeout=timeout)
                status='completed' if process.returncode==0 else 'worker_error'
            except subprocess.TimeoutExpired:
                status='timeout'
        except BaseException as exc:
            error=type(exc).__name__+': '+str(exc)
        finally:
            if process is not None:
                for action in ('terminate','kill'):
                    if process.poll() is not None:
                        break
                    actions.append(action)
                    try:
                        getattr(process,action)();process.wait(timeout=2)
                    except Exception as exc:
                        actions.append(action+'_error: '+type(exc).__name__)
    confirmed=process is None or process.poll() is not None
    if not confirmed:status='termination_unconfirmed'
    return dict(status=status,termination_confirmed=confirmed,termination_actions=actions,
                worker_exitcode=process.returncode if process else None,error=error)


def validate_evidence(evidence, expected_profiles=None):
    if (evidence.get('synthetic_only') is not True or evidence.get('fallback_used') is not False
            or evidence.get('model_revision') != stress.PINNED_REVISION
            or evidence.get('model_config_sha256') != stress.EXPECTED_CONFIG_SHA256):
        raise ValueError('Worker model/config/synthetic identity differs')
    if expected_profiles is not None and evidence.get('token_profiles') != expected_profiles:
        raise ValueError('Worker token profiles differ from parent')
    if evidence.get('status')!='completed' or len(evidence.get('attempts',[]))!=16:
        raise ValueError('Incomplete paired evidence')
    for a,(i,n,v,p) in zip(evidence['attempts'],variant.schedule()):
        if (a['case_index'],a['events'],a['variant'])!=(i,n,v) or a.get('fallback_used') is not False:
            raise ValueError('Paired identity/fallback mismatch')
        metrics=describe(a['raw_synthetic_output'],p)
        if any(a.get(k)!=value for k,value in metrics.items()):
            raise ValueError('Saved metrics differ from independent parsing')
        accepted=bool(metrics['strict_raw_valid'] and a['finish_reason']=='stop' and a['native_eos'] is True)
        if a['method_accepted'] is not accepted:
            raise ValueError('Acceptance differs')
    return {v:dict(strict_raw_valid=sum(a['strict_raw_valid'] for a in evidence['attempts'] if a['variant']==v),
                   accepted=sum(a['method_accepted'] for a in evidence['attempts'] if a['variant']==v),
                   native_eos=sum(a['native_eos'] is True for a in evidence['attempts'] if a['variant']==v),total=8)
            for v in ('v1','v2')}


def report(result):
    lines=['# Synthetic system-wording V1/V2 comparison','',
        'Same eight invented cases; no real records, labels, scoring, fallback, repair or retries. Unique historical/unpurchased counts refer to distinct supplied aliases; duplicate count is list length minus distinct strings. Diagnostic parsing does not repair or accept raw output.','']
    if 'baseline' in result:
        lines+=['Saved V1 receipt (historical synthetic observation, not a contemporaneous paired run):','',
                '| Events | Valid | Unique | Duplicates | EOS | Purchased unique | Unpurchased unique | Input/output tokens | Seconds | MLX allocator peak bytes |',
                '|---:|---|---:|---:|---|---:|---:|---|---:|---:|']
        for a in result['baseline']['cases']:
            lines.append(f"| {a['events']} | {a['strict_raw_valid']} | {a['unique_alias_count']} | {a['duplicate_count']} | {a['native_eos']} | {a['historically_purchased_unique_recommended']} | {a['unpurchased_unique_recommended']} | {a['input_tokens']}/{a['output_tokens']} | {a['generation_seconds']:.4f} | {a['mlx_allocator_peak_bytes']} |")
    evidence=result.get('paired_evidence')
    if evidence:
        lines+=['','Fresh paired attempts:','',
                '| Events | Version | Valid | Unique | Duplicates | EOS | Purchased unique | Unpurchased unique | Input/output tokens | Seconds | MLX peak bytes |',
                '|---:|---|---|---:|---:|---|---:|---:|---|---:|---:|']
        for a in evidence.get('attempts',[]):
            lines.append('| '+' | '.join(str(a.get(k)) for k in ['events','variant','strict_raw_valid','unique_alias_count','duplicate_count','native_eos','historically_purchased_unique_recommended','unpurchased_unique_recommended'])+f" | {a.get('input_tokens')}/{a.get('output_tokens')} | {a.get('generation_seconds')} | {a.get('memory',{}).get('mlx_peak_bytes_since_worker_start')} |")
    else:
        lines+=['','V2 model acceptance, tokens, latency and allocator observations: **NOT RUN**.']
    lines+=['', 'Confirmed: failed original cases 20, 21 and 60 each selected exactly the eight purchased aliases and then repeated the first two. Causal interpretation remains a hypothesis; V1 already required uniqueness, and cases 19/300 also had eight purchased assets yet passed.', '',
        'V2 changes system wording only. The user JSON (including repeat_buys_allowed=true), feature values, alias/display namespace, original fixtures and history trimming are unchanged. Extra system text changes token count; the token budgets remain fixed. Balanced pair execution and fresh KV caches reduce order effects but do not prove determinism.', '',
        '8/8 strict accepted EOS completions for V2 is a minimum engineering gate for these eight fixed invented cases only, not evidence of recommendation quality or real-cohort readiness. MLX peaks are cumulative worker high-water marks; they are not isolated per-case peaks or total macOS memory. V1 historical latency and a fresh paired latency are different measurements.','']
    return '\n'.join(lines)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--phase',choices=('contract','diagnose','tokens','mlx','_worker'),default='contract')
    parser.add_argument('--model',default=stress.DEFAULT_MODEL)
    parser.add_argument('--baseline-receipt',type=Path)
    parser.add_argument('--output',type=Path)
    parser.add_argument('--max-input-tokens',type=int,default=8192)
    parser.add_argument('--max-output-tokens',type=int,default=256)
    parser.add_argument('--timeout-seconds',type=float,default=600)
    parser.add_argument('--expected-suite',help=argparse.SUPPRESS)
    parser.add_argument('--expected-tokens',help=argparse.SUPPRESS)
    args=parser.parse_args(argv)
    if not 1<=args.max_input_tokens<=32768 or not 1<=args.max_output_tokens<=512 or not 30<=args.timeout_seconds<=900:
        parser.error('Invalid token/deadline limits')
    preflight.offline_environment()
    if args.phase=='_worker':
        if not(args.output and args.expected_suite and args.expected_tokens):parser.error('Worker pins missing')
        return worker(args)
    result=contract_summary()
    if args.baseline_receipt:
        if args.baseline_receipt.is_symlink():raise ValueError('Receipt symlink rejected')
        result['baseline']=diagnose_receipt(args.baseline_receipt.read_bytes())
    if args.phase=='diagnose' and 'baseline' not in result:parser.error('Diagnosis requires original receipt')
    if args.phase in ('tokens','mlx'):
        snapshot=stress._model_snapshot(args.model,need_weights=args.phase=='mlx')
        from transformers import AutoTokenizer
        tokenizer=AutoTokenizer.from_pretrained(str(snapshot),trust_remote_code=False,local_files_only=True)
        profiles,_=token_profiles(tokenizer,variant.schedule(),args.max_input_tokens)
        result.update(token_profiles=profiles,token_profiles_sha256=stress._suite_digest(profiles))
    if args.phase=='mlx' and args.output is None:parser.error('MLX requires a new --output directory')
    if args.output:
        args.output=args.output.expanduser().absolute()
        args.output.mkdir(mode=0o700,parents=True,exist_ok=False)
        result.update(status='diagnosed' if args.phase=='diagnose' else 'prepared',phase=args.phase,
            model_loaded=False,python=platform.python_version(),
            generation_settings=dict(seed=0,temperature=0.0,enable_thinking=False,max_input_tokens=args.max_input_tokens,
                max_output_tokens=args.max_output_tokens,prefill_step_size=2048,kv_bits=None,max_kv_size=None,
                timeout_seconds=args.timeout_seconds))
        preflight._write_json(args.output/'comparison.json',result)
    if args.phase=='mlx':
        command=[sys.executable,'-B','-m','individual.chenfengru.final_llm_v2.paired_stress','--phase','_worker',
            '--model',str(snapshot),'--output',str(args.output),'--expected-suite',result['paired_suite_sha256'],
            '--expected-tokens',result['token_profiles_sha256'],'--max-input-tokens',str(args.max_input_tokens),
            '--max-output-tokens',str(args.max_output_tokens)]
        supervision=supervise(command,args.output,args.timeout_seconds)
        result['supervision']=supervision;result['status']=supervision['status']
        worker_path=args.output/'paired_worker.json'
        if supervision['termination_confirmed'] and worker_path.exists():
            result['paired_evidence']=json.loads(worker_path.read_text())
        if supervision['status']=='completed':
            try:
                result['counts']=validate_evidence(result['paired_evidence'],result['token_profiles'])
                result['model_loaded']=True
                result['v2_engineering_gate_pass']=result['counts']['v2']['accepted']==8
            except (ValueError,KeyError,TypeError) as exc:
                result.update(status='invalid_worker_receipt',error=str(exc),v2_engineering_gate_pass=False)
        else:result['v2_engineering_gate_pass']=False
    if args.output:
        preflight._write_json(args.output/'comparison.json',result)
        with (args.output/'REPORT.md').open('x') as f:f.write(report(result))
        print(json.dumps(dict(output=str(args.output),status=result.get('status'),counts=result.get('counts'),
                              v2_engineering_gate_pass=result.get('v2_engineering_gate_pass')),indent=2))
    else:print(json.dumps(result,indent=2))
    return 2 if args.phase=='mlx' and not result.get('v2_engineering_gate_pass') else 0


if __name__=='__main__':raise SystemExit(main())
