"""Executor V1.1 phase loop with May acceptance. Uses the original supervisor."""
import json
from individual.chenfengru.final_llm_v1 import prompt_contract as p
from individual.chenfengru.final_executor_v1.producer import raw_valid
from individual.chenfengru.final_executor_v1.storage import read, write_json
from . import native as base
native = base


def _failure_attempt(store,ledger,status,reason):
    # Parent takes write ownership only after confirmed worker exit.
    events=ledger['events']
    if events and events[-1]['kind']=='attempt_start':
        aid=events[-1]['attempt_id'];a=next(a for a in ledger['attempts'] if a['attempt_id']==aid)
        _,_,prompts=base.materials(store.context()[0])
        a.update(status=status,failure_reason=reason,elapsed_seconds=a['elapsed_seconds'] or 0.0,
                 raw_valid=raw_valid(a['raw_text'],prompts[a['user_id']]))
        store.event(ledger,'attempt_end',a['worker_id'],aid)


def execute_phase(store,phase,driver):
    ctx,manifest=store.context();ledger=store.load();budget=json.loads(read(store.root/'BUDGET.json'))
    ledger['execution_spec']=manifest['specs'][phase];ledger['completion']=None;store.save(ledger)
    limit=40 if phase=='pilot' else 400
    first_failure=None
    for batch in range(10):
        start=batch*40
        if start>=limit:break
        wid=f'batch-{batch:03}'
        if ledger['workers'][wid]['status']=='completed':continue  # Only verified sealed pilot prefix.
        base.require(ledger['workers'][wid]['status']=='not_started','worker already consumed; retry forbidden')
        remaining=6000-budget['worker_seconds'];base.require(remaining>0,'cumulative worker budget exhausted')
        directory=store.root/'workers'/wid;directory.mkdir(mode=0o700,exist_ok=False)
        ledger['workers'][wid].update(status='running',termination_confirmed=False,failure_reason=None)
        store.event(ledger,'worker_start',wid)  # Atomic before launch, including Popen failure.
        result=driver.execute(store,wid,min(600.0,remaining))
        if (result['worker_seconds']-result['cleanup_seconds']>min(600.0,remaining)) and not result['timed_out']:
            result['reason']='worker_budget_overrun'
        budget['worker_seconds']+=result['worker_seconds'];budget['cleanup_seconds']+=result['cleanup_seconds'];budget['workers']+=1
        write_json(store.root/'BUDGET.json',budget)
        if not result['termination_confirmed']:
            # Child may still mutate checkpoints: never forge/finalize/seal it.
            write_json(store.root/'BLOCKED.json',dict(status='termination_unconfirmed',worker=wid,
                no_replacement=True,no_final_prediction_seal=True))
            return dict(status='blocked_termination_unconfirmed',sealed=False)
        ledger=store.load()
        attempts = [a for a in ledger['attempts'] if a['worker_id'] == wid]
        has_completed = any(a['status'] == 'completed' for a in attempts)
        normal_exit = result['exitcode'] == 0 and not result['timed_out'] and result['reason'] is None
        if getattr(driver, 'actual', False) and has_completed:
            try:
                # The pre-generation receipts authenticate completed work even
                # if the worker exits before writing its terminal response.
                store.verify_worker(wid, require_completion_response=normal_exit)
            except (ValueError, KeyError, TypeError, OSError) as exc:
                write_json(store.root/'BLOCKED.json', dict(
                    status='actual_worker_evidence_mismatch', worker=wid,
                    diagnostic=str(exc), supervision=result,
                    completed_attempts=sum(a['status'] == 'completed' for a in attempts),
                    no_replacement=True, no_final_prediction_seal=True))
                return dict(status='blocked_actual_worker_evidence_mismatch', sealed=False)
        response=directory/'response.json'
        response_ok=normal_exit and response.is_file() and json.loads(read(response)).get('status')=='completed'
        successful=response_ok and all(a['status']=='completed' for a in attempts)
        if not successful:
            reason=result['reason'] or 'abnormal_exit_or_missing_response'
            _failure_attempt(store,ledger,'timeout' if result['timed_out'] else 'abnormal_exit',reason)
        ledger['workers'][wid]=dict(status='completed' if successful else 'timeout' if result['timed_out'] else 'error',
            exitcode=result['exitcode'],termination_confirmed=True,failure_reason=None if successful else result['reason'] or 'worker_failure')
        store.event(ledger,'worker_end',wid)
        # Independently validate the completed prefix BEFORE another worker may
        # launch. This local prefix check is not exported as a full-cohort score.
        prefix_failure=next((e['sequence'] for e in ledger['events'] if e['kind']=='attempt_end' and
            next(a for a in ledger['attempts'] if a['attempt_id']==e['attempt_id'])['status']!='completed'),None)
        if not successful and prefix_failure is None:prefix_failure=len(ledger['events'])-1
        checked=dict(ledger,completion=dict(kind='operational_abort' if prefix_failure is not None else 'completed',
                                           first_failure_event=prefix_failure))
        projected={k:ledger[k] for k in native.ORIGINAL_KEYS};projected['schema']='native-paired-terminal-ledger-v1-proposed'
        raw=p.canonical(projected)
        base.accept_structure(ctx,raw,expected_sha256=base.sha(raw),run_id=manifest['run_id'])
        native._validate_journal(checked,native.plan(ctx,manifest['run_id']),dict(permitted_slots=start+40,phase='full'))
        for a in ledger['attempts'][:start+40]:
            if a['status']=='completed':
                base.require(type(a['output_tokens']) is int and
                             a['output_tokens'] >= (2 if a['raw_text'] and a['eos_observed'] else 1),
                             'completed token evidence contradiction')
        if not successful:
            first_failure=prefix_failure
            break  # Global latch: no later worker, including after confirmed error.
    ledger['completion']=dict(kind='operational_abort' if first_failure is not None else 'pilot_boundary' if phase=='pilot' else 'completed',
                              first_failure_event=first_failure)
    store.save(ledger)
    directory,pin,accepted=store.seal(phase)
    return dict(status=accepted['execution_outcome'],sealed=True,inventory_sha256=pin,
                started=accepted['started_attempts'],not_started=accepted['not_started_attempts'],seal=str(directory))
