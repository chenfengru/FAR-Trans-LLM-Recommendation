"""Reviewed stream producer port, with July context and per-attempt receipts."""
from datetime import datetime, timezone
import time
from individual.chenfengru.final_executor_v1.producer import FakeEngine, raw_valid
from individual.chenfengru.final_executor_v1.inputs import token_hash
from individual.chenfengru.final_executor_v1.storage import write_json
from individual.chenfengru.final_llm_constrained_v1.constraint import State
from . import native as base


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
    write_json(worker_directory/'binding.json', dict(kind=engine.kind,
        config_sha256=base.CONFIG_SHA256, bindings=[
            dict(attempt_id=a['attempt_id'], binding=a['binding'],
                 input_tokens=len(rendered[a['attempt_id']]),
                 chat_template_sha256=engine.template_sha256)
            for a in ledger['attempts'] if a['worker_id']==worker_id]))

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
        try:write_json(worker_directory/f"metrics-{a['attempt_id']}.json",metrics)
        except Exception:
            if original is not None:raise original
            raise
        if original is not None:raise original
    return dict(status='completed',load_and_binding_seconds=load_seconds,kind=engine.kind,
                token_count_semantics='n+1_including_terminal_eos',simulated=isinstance(engine,FakeEngine))
