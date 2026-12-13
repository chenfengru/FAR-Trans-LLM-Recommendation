"""One-shot pilot, explicit linked continuation, global stop and process deadlines.

No real CLI: fake-only execution is the only reachable infrastructure mode here.
No restart/resume after crash/abort, no retries, no model authorization flag.
"""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from individual.chenfengru.final_llm_v1 import prompt_contract as p
from individual.chenfengru.final_native_v1 import native as base
from individual.chenfengru.final_native_v2 import native as native
from .producer import FakeEngine, produce, raw_valid
from .storage import Store, read, write_json

EXECUTOR_REVISION = 'executor-v1.1-startup-and-blocked-latch'


@contextmanager
def operator_lock(store):
    path=store.root/'OPERATOR.lock'
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        os.write(fd,b'no automatic stale-lock recovery\n');os.fsync(fd);os.close(fd);fd=None
        yield
    finally:
        if fd is not None:os.close(fd)
        path.unlink()  # A killed parent leaves the lock; no automatic recovery.


class InlineFakeDriver:
    """Deterministic injected fake worker; no process/model memory claims."""
    def __init__(self,faults=None,engine_factory=None):
        self.faults=faults or {};self.factory=engine_factory or (lambda:FakeEngine(self.faults));self.calls=[]
    def execute(self,store,wid,deadline):
        self.calls.append(wid);start=time.monotonic()
        try:
            response=produce(store,wid,self.factory());code=0;reason=None
        except Exception as exc:
            response=dict(status='error',reason=type(exc).__name__);code=1;reason=type(exc).__name__
        write_json(store.root/'workers'/wid/'response.json',response)
        return dict(exitcode=code,termination_confirmed=True,reason=reason,timed_out=False,
                    worker_seconds=time.monotonic()-start,cleanup_seconds=0.0)


class ProcessFakeDriver:
    """Actual isolated OS process, hard wait deadline and terminate/kill escalation."""
    backend='fake'
    worker_module='individual.chenfengru.final_executor_v1.worker'
    def __init__(self,faults=None,*,fake_deadline=None,popen=subprocess.Popen,preflight=None):
        self.faults=faults or {};self.fake_deadline=fake_deadline;self.popen=popen;self.preflight=preflight;self.calls=[]
    def execute(self,store,wid,deadline):
        self.calls.append(wid);directory=store.root/'workers'/wid
        request=dict(root=str(store.root.resolve()),worker=wid,faults=self.faults,
                     run_sha256=base.sha(read(store.root/'RUN.json')),backend=self.backend)
        write_json(directory/'request.json',request)
        command=[sys.executable,'-B','-m',self.worker_module,'--request',str(directory/'request.json')]
        child=None;reason=None;timed=False;actions=[];began=time.monotonic();cleanup=0.0;factory_entered=False
        limit=min(deadline,self.fake_deadline) if self.fake_deadline is not None else deadline
        with (directory/'stdout').open('xb') as stdout,(directory/'stderr').open('xb') as stderr:
            try:
                # Controlled, side-effect-free checks occur BEFORE the launch
                # factory is entered. An exception from that factory is never
                # itself proof that no process was created.
                if self.preflight is not None:self.preflight()
                factory_entered=True
                child=self.popen(command,stdout=stdout,stderr=stderr,env=os.environ.copy())
                child.wait(timeout=max(0.001,limit-(time.monotonic()-began)))
            except subprocess.TimeoutExpired:timed=True;reason='hard_worker_deadline'
            except BaseException as exc:reason='startup_or_wait_'+type(exc).__name__
            finally:
                cleanup_start=time.monotonic()
                if child is not None:
                    for action in ['terminate','kill']:
                        if child.poll() is not None:break
                        actions.append(action)
                        try:getattr(child,action)();child.wait(timeout=2)
                        except Exception:pass
                cleanup=time.monotonic()-cleanup_start
        confirmed=(not factory_entered) if child is None else child.poll() is not None
        result=dict(exitcode=child.returncode if child else None,termination_confirmed=confirmed,
            reason=reason,timed_out=timed,worker_seconds=time.monotonic()-began,
            cleanup_seconds=cleanup,termination_actions=actions,executor_revision=EXECUTOR_REVISION,
            startup_state='pre_start_refused' if not factory_entered else 'handle_obtained' if child is not None else 'ambiguous_no_handle',
            known_pid=getattr(child,'pid',None),launch_factory_entered=factory_entered)
        write_json(directory/'supervision.json',result)
        return result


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
        response=directory/'response.json'
        response_ok=response.is_file() and json.loads(read(response)).get('status')=='completed'
        successful=result['exitcode']==0 and response_ok and not result['timed_out'] and result['reason'] is None and all(
            a['status']=='completed' for a in ledger['attempts'] if a['worker_id']==wid)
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
        base.accept_evidence(ctx,raw,expected_sha256=base.sha(raw),run_id=manifest['run_id'])
        native._validate_journal(checked,native.plan(ctx,manifest['run_id']),dict(permitted_slots=start+40,phase='full'))
        if not successful:
            first_failure=prefix_failure
            break  # Global latch: no later worker, including after confirmed error.
    ledger['completion']=dict(kind='operational_abort' if first_failure is not None else 'pilot_boundary' if phase=='pilot' else 'completed',
                              first_failure_event=first_failure)
    store.save(ledger)
    directory,pin,accepted=store.seal(phase)
    return dict(status=accepted['execution_outcome'],sealed=True,inventory_sha256=pin,
                started=accepted['started_attempts'],not_started=accepted['not_started_attempts'],seal=str(directory))


def _blocked_persistence(store,exc):
    try:write_json(store.root/'FAILURE.json',dict(status='blocked',failure=type(exc).__name__,no_retry=True))
    except Exception:pass
    raise exc


def pilot(root,context,*,expected_prepared_pin,driver,run_id='INVENTED-EXECUTOR-RUN'):
    store=Store.create(root,context,expected_prepared_pin=expected_prepared_pin,run_id=run_id)
    with operator_lock(store):
        try:return execute_phase(store,'pilot',driver)
        except Exception as exc:_blocked_persistence(store,exc)


def continue_pilot(root,*,expected_pilot_inventory_sha256,driver):
    store=Store(root)
    with operator_lock(store):
        base.require(not any((store.root/name).exists() or (store.root/name).is_symlink()
                             for name in ['FAILURE.json','BLOCKED.json']),
                     'recorded failure/blocked latch forbids continuation; no automatic recovery')
        base.require(not (store.root/'CONTINUATION.json').exists(),'continuation already consumed; retry forbidden')
        prior=store.verify_seal('pilot',expected_pilot_inventory_sha256)
        base.require(prior['completion']['kind']=='pilot_boundary','operational abort cannot continue')
        base.require(read(store.root/'CHECKPOINT.json')==read(store.root/'seals/pilot/ledger.json') and
                     read(store.root/'BUDGET.json')==read(store.root/'seals/pilot/BUDGET.json'),
                     'checkpoint/budget differs from sealed pilot; no recovery/retry')
        # Both full/pilot specs were pinned before the first call. This explicit
        # fake-only continuation consumes its authorization exactly once.
        write_json(store.root/'CONTINUATION.json',dict(kind='invented_fake_only',pilot_inventory_sha256=expected_pilot_inventory_sha256,
            prefix_attempts_sha256=p.digest(prior['attempts'][:40]),prefix_events_sha256=p.digest(prior['events'])))
        try:
            result=execute_phase(store,'full',driver)
            now=store.load()
            base.require(now['attempts'][:40]==prior['attempts'][:40] and now['events'][:len(prior['events'])]==prior['events'],
                         'pilot prefix was modified or repeated')
            return result
        except Exception as exc:_blocked_persistence(store,exc)
