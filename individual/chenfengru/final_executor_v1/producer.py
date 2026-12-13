"""Actual stream-to-native producer; fake engine exercises it without inference."""
from datetime import datetime, timezone
import json
import time
from types import SimpleNamespace

from individual.chenfengru.final_llm_v1 import prompt_contract as p
from individual.chenfengru.final_native_v1 import native as base
from individual.chenfengru.final_llm_constrained_v1.constraint import State
from .inputs import FakeRenderer, require_real_authorization, token_hash
from .storage import Store, write_json


def verify_runtime_packages():
    import importlib.metadata
    expected=json.loads(base.CONFIG_BYTES)['packages']
    actual={name:importlib.metadata.version(name) for name in expected}
    base.require(actual==expected,'worker package identity drift')
    return actual


class FakeEngine(FakeRenderer):
    kind='invented_fake_worker_no_model'
    def __init__(self, faults=None):self.faults=faults or {};self.constraint=None
    def load(self):
        if self.faults.get('load'):raise RuntimeError('invented load failure')
    def stream(self, prepared, ids, arm, index):
        import os
        self.constraint=None
        fault=self.faults.get(str(index))
        if fault=='abnormal':os._exit(23)  # Only in explicit fake subprocess tests.
        if fault=='sleep':time.sleep(2)
        if fault=='generation_error':
            yield SimpleNamespace(text='["C01"',token=34,generation_tokens=2,finish_reason=None)
            raise RuntimeError('invented partial generation failure')
        aliases=list(dict(prepared.alias_to_asset))[:10]
        if fault=='invalid' and arm=='free':aliases=aliases[:8]+aliases[:2]
        raw=json.dumps(aliases,separators=(',',':'))
        self.constraint=dict(policy=base.POLICY,final_phase='done',final_text=raw,eos_enforced=True) if arm=='constrained' else None
        yield SimpleNamespace(text=raw,token=151645,generation_tokens=42,finish_reason='stop')
    def final_constraint(self):return self.constraint
    def metrics(self):return dict(kind=self.kind,allocator_memory=None,simulated_token_metadata=True)
    def synchronize(self):pass


class MlxEngine:
    """Prepared pinned MLX implementation. Authorization gate is deliberately shut.

    Not exposed by the fake-worker CLI. No constructor/model call is used here.
    Real identifiers also remain blocked independently by published Native V2.
    """
    kind='actual_mlx_native'
    def _authorize(self):
        require_real_authorization()
    def __init__(self, model_path):
        self._authorize()  # Default real path remains closed; explicit scoped subclasses must validate their permit.
        self.model_path=model_path
    def load(self):
        self._authorize()
        from individual.chenfengru.final_llm_constrained_v1.runner import verify_runtime,snapshot
        from mlx_lm import load
        import mlx.core as mx
        verify_runtime();path=snapshot(self.model_path,True)
        verify_runtime_packages()
        self.model,self.tokenizer=load(str(path),tokenizer_config={'trust_remote_code':False});mx.synchronize()
        base.require(set(self.tokenizer.eos_token_ids)=={151645},'worker EOS identity drift')
        self.template_sha256=base.sha(self.tokenizer.chat_template.encode())
        from individual.chenfengru.final_llm_constrained_v1.constraint import Vocabulary
        self.vocabulary=Vocabulary.from_tokenizer(self.tokenizer,{151645})
        self.processor=None
    def render(self, prepared):
        from individual.chenfengru.final_llm_v1.preflight import rendered_ids
        return rendered_ids(self.tokenizer,prepared.to_messages())
    def stream(self, prepared, ids, arm, index):
        self._authorize()
        import mlx.core as mx
        from mlx_lm import stream_generate
        from mlx_lm.models.cache import make_prompt_cache
        from mlx_lm.sample_utils import make_sampler
        from individual.chenfengru.final_llm_constrained_v1.constraint import Processor
        mx.random.seed(0)
        self.processor=Processor(self.vocabulary,budget=256,prompt_tail=ids[-1:]) if arm=='constrained' else None
        kwargs=dict(max_tokens=256,sampler=make_sampler(temp=0.0),prompt_cache=make_prompt_cache(self.model),
                    kv_bits=None,max_kv_size=None,prefill_step_size=2048)
        if self.processor is not None:kwargs['logits_processors']=[self.processor]
        return stream_generate(self.model,self.tokenizer,ids,**kwargs)
    def final_constraint(self):
        if self.processor is None:return None
        s=self.processor.state
        return dict(policy=base.POLICY,final_phase=s.phase,final_text=s.text,eos_enforced=s.phase=='done')
    def metrics(self):
        import mlx.core as mx
        mx.synchronize()
        return dict(kind='actual_mlx_native',allocator_memory=dict(active=mx.get_active_memory(),cache=mx.get_cache_memory(),
            peak_since_worker_start=mx.get_peak_memory()),constraint=self.processor.telemetry() if self.processor else None)
    def synchronize(self):
        import mlx.core as mx
        mx.synchronize()


def raw_valid(text, prepared):
    if text is None:return None
    try:p.decode_alias_top10(text,prepared);return True
    except ValueError:return False


def produce(store, worker_id, engine):
    """One writer while parent waits. Errors stop immediately, never retry/fill."""
    ctx,manifest=store.context();ledger=store.load();_,profiles,prompts=base.materials(ctx)
    worker_directory=store.root/'workers'/worker_id
    began_load=time.monotonic()
    engine.load()
    # Independently render all worker inputs before its first generation.
    rendered={}
    for a in ledger['attempts']:
        if a['worker_id']!=worker_id:continue
        prepared=prompts[a['user_id']];ids=engine.render(prepared);profile=profiles[a['user_id']]
        base.require(engine.template_sha256==profile['chat_template_sha256'] and len(ids)==profile['input_tokens'] and
                     token_hash(ids)==profile['rendered_token_ids_sha256'],'worker rendered-token/config binding mismatch')
        base.require(a['binding']==base._binding(ctx,prepared,profile),'worker prompt/mapping/config binding mismatch')
        rendered[a['attempt_id']]=ids
    load_seconds=time.monotonic()-began_load
    for index,a in enumerate(ledger['attempts']):
        if a['worker_id']!=worker_id:continue
        base.require(a['status']=='not_started','attempt already consumed; retry forbidden')
        prepared=prompts[a['user_id']];ids=rendered[a['attempt_id']]
        a.update(status='generating',raw_text='',raw_valid=False,started_at=datetime.now(timezone.utc).isoformat(),
                 elapsed_seconds=0.0,input_tokens=len(ids),failure_reason=None)
        store.event(ledger,'attempt_start',worker_id,a['attempt_id'])
        start=time.monotonic();stream=None;original=None;last=None
        try:
            stream=engine.stream(prepared,ids,a['arm'],index)
            for event in stream:
                last=event;a['raw_text']+=event.text
                a.update(output_tokens=int(event.generation_tokens),last_token_id=int(event.token),
                    eos_observed=int(event.token)==151645,finish_reason=event.finish_reason,
                    elapsed_seconds=time.monotonic()-start)
                store.save(ledger)  # Available intermediate raw/native evidence, unaccepted.
        except BaseException as exc:original=exc
        finally:
            if stream is not None:
                try:stream.close()
                except BaseException as exc:
                    if original is None:original=exc
                    else:
                        try:write_json(worker_directory/'cleanup-error.json',dict(error=type(exc).__name__))
                        except Exception:pass  # Never replace the primary generation exception.
            try:engine.synchronize()
            except BaseException as exc:
                if original is None:original=exc
            a['elapsed_seconds']=time.monotonic()-start
        a['raw_valid']=raw_valid(a['raw_text'],prepared)
        a['eos_kind']=('constraint_enforced' if a['arm']=='constrained' else 'free_form_observed') if a['eos_observed'] else None
        try:a['constraint']=engine.final_constraint() if a['arm']=='constrained' else None
        except BaseException as exc:
            a['constraint']=None
            if original is None:original=exc
        complete=a['eos_observed'] is True and a['finish_reason']=='stop'
        if original is None:
            try:
                base.require(last is not None and type(a['output_tokens']) is int and 1<=a['output_tokens']<=256 and
                    a['finish_reason'] in {'stop','length'},'missing/contradictory terminal generation metadata')
                base.require(not (a['raw_text'] and a['eos_observed']) or a['output_tokens']>=2,
                             'nonempty generated content and EOS token count contradiction')
            except BaseException as exc:original=exc
        if a['arm']=='constrained' and original is None:
            try:
                base.require(complete and State().advance(a['raw_text']).phase=='done' and
                    a['constraint']==dict(policy=base.POLICY,final_phase='done',final_text=a['raw_text'],eos_enforced=True),
                    'constraint completion/native evidence mismatch')
            except BaseException as exc:original=exc
        try:metrics=engine.metrics()
        except BaseException as exc:
            metrics=dict(unavailable=type(exc).__name__)
            if original is None:original=exc
        a.update(status='generation_error' if original else 'completed',
                 failure_reason=type(original).__name__ if original else None)
        store.event(ledger,'attempt_end',worker_id,a['attempt_id'])
        try:write_json(worker_directory/'metrics.json',metrics)
        except Exception:
            if original is not None:raise original
            raise
        if original is not None:raise original
    return dict(status='completed',load_and_binding_seconds=load_seconds,kind=engine.kind,
                token_count_semantics='n+1_including_terminal_eos',simulated=isinstance(engine,FakeEngine))
