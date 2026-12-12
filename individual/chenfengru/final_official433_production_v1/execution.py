"""Private serial execution and evidence verification for the fixed Official433 constrained plan."""
import argparse
import math
from datetime import datetime, timezone
import os
from pathlib import Path
import time

from individual.chenfengru.final_executor_v1 import runner
from individual.chenfengru.final_executor_v1.producer import verify_runtime_packages
from individual.chenfengru.final_executor_v1.storage import atomic, read, write_json
from individual.chenfengru.final_llm_v1.prompt_contract import digest
from individual.chenfengru.final_native_v1.native import keys, require, sha, strict_json
from individual.chenfengru.final_native_v2.native import _validate_journal
from individual.chenfengru.final_executor_v1.producer import MlxEngine
from individual.chenfengru.final_llm_constrained_v1.constraint import State
from individual.chenfengru.final_llm_v1.synthetic_stress import DEFAULT_MODEL
from individual.chenfengru.final_llm_v1.prompt_contract import decode_alias_top10
import math
from . import intake, preparation as prep

ACTUAL = 'actual_mlx_native'
SYNTHETIC = 'synthetic_test_only'
TOKEN_SEMANTICS = 'n+1_including_terminal_eos'
SCHEMA = 'official433-native-v1'


class Engine(MlxEngine):
    def __init__(self, check):
        self.check=check
        super().__init__(DEFAULT_MODEL)

    def _authorize(self):
        self.check()

    def load(self):
        super().load()
        self.loaded_runtime=dict(model_revision=Path(self.model_path).expanduser().resolve().name,
            model_class=type(self.model).__module__+'.'+type(self.model).__qualname__,
            packages=verify_runtime_packages(), eos_token_ids=sorted(self.tokenizer.eos_token_ids),
            template_sha256=self.template_sha256)


def runtime(source, engine):
    actual=type(engine) is Engine
    return dict(kind=ACTUAL if actual else SYNTHETIC, config_sha256=prep.CONFIG_SHA256,
                source_sha256=source, loaded=engine.loaded_runtime if actual else None,
                token_count_semantics=TOKEN_SEMANTICS if actual else None)


def nonnegative_number(value):
    return type(value) in (int,float) and math.isfinite(value) and value>=0


def attest_response(response, kind):
    require(response['status']=='completed' and response['kind']==kind and
            response['token_count_semantics']==(TOKEN_SEMANTICS if kind==ACTUAL else None) and
            nonnegative_number(response['load_and_binding_seconds']),'worker terminal response mismatch')


def batch_indices(slots,worker):
    return [i for i,slot in enumerate(slots) if slot['worker_id']==worker]


class Driver(runner.ProcessFakeDriver):
    backend = 'official433-constrained-v1'
    worker_module = 'individual.chenfengru.final_official433_production_v1.execution'


class Run:
    def __init__(self, root, *, synthetic=False):
        require(not root.is_symlink(),'unsafe run path')
        self.root=root
        self.kind=SYNTHETIC if synthetic else ACTUAL

    def json(self,name):
        return strict_json(read(self.root/name))

    def event(self,state,kind,worker,attempt=None):
        state['events'].append(dict(sequence=len(state['events']),kind=kind,worker_id=worker,attempt_id=attempt))
        write_json(self.root/'CHECKPOINT.json',state)

    def clear(self):
        require(not any((self.root/n).exists() or (self.root/n).is_symlink()
                        for n in ('BLOCKED.json','FAILURE.json')), 'run blocked')

    def reconstruct(self):
        manifest = self.json('RUN.json')
        require(manifest['source_sha256']==prep.source_digest() and manifest['config_sha256']==prep.CONFIG_SHA256
                and manifest['input_sha256']==intake.PINS['archive'] and
                manifest['run_directory']==str(self.root.resolve()) and manifest['backend_kind']==self.kind
                and manifest['worker_ends']==list(prep.BATCH_ENDS) and manifest['maximum_calls']==433
                and manifest['strategy']==prep.STRATEGY,
                'frozen run identity mismatch')
        routes, slots = prep.plan(intake.load(Path(manifest['archive'])))
        require(digest(slots)==manifest['plan_sha256'] and self.json('PLAN.json')==slots,'frozen route drift')
        profiles = load_profiles(read(self.root/'PROFILES.json'), manifest['profiles_sha256'], routes, slots)
        return manifest,routes,slots,profiles


def load_profiles(raw, pin, routes, slots):
    require(sha(raw)==pin,'external profile hash mismatch')
    envelope = strict_json(raw)
    profiles = envelope['profiles']
    require(envelope==prep.envelope(slots,profiles),'Official433 preflight scope mismatch')
    prep.check_profiles(slots,profiles)
    return profiles


def permit(raw, pin, scope):
    require(sha(raw)==pin,'external permit hash mismatch')
    doc=strict_json(raw)
    keys(doc,'schema scope owner_reference review_reference input_access_reference','permit fields')
    require(doc['schema']=='official433-one-use-permit-v1' and doc['scope']==scope,'permit scope mismatch')
    require(all(type(doc[k]) is str and doc[k].strip()
                for k in ('owner_reference','review_reference','input_access_reference')),'authenticated references required')


def scope_of(manifest):
    return {k:manifest[k] for k in ('run_directory','source_sha256','input_sha256','plan_sha256',
                                    'config_sha256','profiles_sha256','strategy')}


def start(root, archive, profiles_path, raw, pin, *, synthetic=False):
    # Reject a missing/wrong permit before any private inputs are opened.
    require(sha(raw)==pin,'external permit hash mismatch')
    claimed = strict_json(raw)['scope']
    require(claimed['run_directory']==str(root.resolve()) and claimed['source_sha256']==prep.source_digest()
            and claimed['input_sha256']==intake.PINS['archive'] and
            claimed['config_sha256']==prep.CONFIG_SHA256 and claimed['strategy']==prep.STRATEGY
             ,'permit boundary mismatch')
    permit(raw,pin,claimed)
    routes, slots = prep.plan(intake.load(archive))
    profiles_raw = read(profiles_path)
    full_scope = dict(run_directory=str(root.resolve()),source_sha256=prep.source_digest(),
                      input_sha256=intake.PINS['archive'],plan_sha256=digest(slots),
                      config_sha256=prep.CONFIG_SHA256,profiles_sha256=sha(profiles_raw),
                      strategy=prep.STRATEGY)
    permit(raw,pin,full_scope)
    load_profiles(profiles_raw,full_scope['profiles_sha256'],routes,slots)
    require(not root.is_symlink(),'unsafe run directory')
    root.mkdir(mode=0o700,parents=False,exist_ok=False)
    for name in ('workers','seals'):
        (root/name).mkdir(mode=0o700)
    atomic(root/'PERMIT.json',raw)
    atomic(root/'PROFILES.json',profiles_raw)
    write_json(root/'RUN.json',dict(**full_scope,archive=str(archive.resolve()),
               permit_sha256=pin,backend_kind=SYNTHETIC if synthetic else ACTUAL,worker_ends=list(prep.BATCH_ENDS),maximum_calls=433))
    write_json(root/'PLAN.json',slots)
    write_json(root/'BUDGET.json',dict(worker_seconds=0.0,worker_count=0))
    write_json(root/'CHECKPOINT.json',dict(schema=SCHEMA,events=[],completion=None,
        workers={s['worker_id']:dict(status='not_started',termination_confirmed=True) for s in slots},
        attempts=[dict(attempt_id=s['attempt_id'],worker_id=s['worker_id'],status='not_started',
            raw=None,eos=None,last_token_id=None,finish_reason=None,input_tokens=None,output_tokens=None,
            started_at=None,elapsed_seconds=None,failure=None) for s in slots]))
    return Run(root,synthetic=synthetic)


def produce(run, worker, state, routes, slots, profiles, engine):
    directory = run.root/'workers'/worker
    began = time.monotonic()
    engine.load()
    indices = batch_indices(slots,worker)
    rendered = {}
    for i in indices:
        measured, ids = prep.profile(routes[i],slots[i],engine)
        require(measured==profiles[i],'worker rendered profile mismatch')
        rendered[i] = ids
    write_json(directory/'binding.json',[dict(slot=slots[i],profile=profiles[i]) for i in indices])
    backend = runtime(run.json('RUN.json')['source_sha256'], engine)
    require(backend['kind']==run.kind,'worker backend kind mismatch')
    write_json(directory/'runtime.json',backend)
    terminal = {k:backend[k] for k in ('kind','token_count_semantics')}
    load_seconds = time.monotonic()-began
    for i in indices:
        a = state['attempts'][i]
        require(a['status']=='not_started','worker attempt already consumed')
        a.update(status='generating',raw='',started_at=datetime.now(timezone.utc).isoformat(),
                 input_tokens=len(rendered[i]),elapsed_seconds=0.0)
        run.event(state,'attempt_start',worker,a['attempt_id'])
        began = time.monotonic()
        try:
            from contextlib import closing
            with closing(engine.stream(routes[i],rendered[i],'constrained',i)) as stream:
                for chunk in stream:
                    a['raw'] += chunk.text
                    a.update(output_tokens=int(chunk.generation_tokens),last_token_id=int(chunk.token),
                             eos=int(chunk.token)==151645,finish_reason=chunk.finish_reason,
                             elapsed_seconds=time.monotonic()-began)
                    write_json(run.root/'CHECKPOINT.json',state)
            engine.synchronize()
            require(a['finish_reason'] in {'stop','length'} and type(a['output_tokens']) is int
                    and (2 if a['raw'] and a['eos'] else 1)<=a['output_tokens']<=256,
                    'native terminal token evidence invalid')
            require(a['eos'] is True and a['finish_reason']=='stop','constrained terminal EOS required')
            observed=engine.final_constraint()
            validate_constraint(a,observed)
            decode_alias_top10(a['raw'],routes[i])
            telemetry=engine.metrics()
            validate_telemetry(telemetry['constraint'],a)
            require(nonnegative_number(telemetry['constraint']['processor_seconds']) and
                    telemetry['constraint']['processor_seconds']<=time.monotonic()-began,'processor time exceeds attempt')
            a.update(status='completed',elapsed_seconds=time.monotonic()-began)
            write_json(directory/f'metrics-{a["attempt_id"]}.json',dict(
                kind=backend['kind'], route_sha256=digest(slots[i]), profile_sha256=digest(profiles[i]),
                attempt_sha256=digest(a), constraint_state=observed, telemetry=telemetry))
        except BaseException as exc:
            a.update(status='generation_error',failure=type(exc).__name__,elapsed_seconds=time.monotonic()-began)
        run.event(state,'attempt_end',worker,a['attempt_id'])
        if a['status']!='completed':
            return dict(status='error',load_and_binding_seconds=load_seconds)
    return dict(status='completed',load_and_binding_seconds=load_seconds,**terminal)


def worker(request_path):
    prep.require_offline()
    req=strict_json(read(request_path))
    root=Path(req['root'])
    run=Run(root)
    wid=req['worker']
    require(wid in {f'batch-{i:03d}' for i in range(len(prep.BATCH_ENDS))},'unknown worker')
    directory=root/'workers'/wid
    require(req['backend']==Driver.backend and req['faults']=={} and request_path.resolve()==directory/'request.json'
            and (root/'OPERATOR.lock').is_file() and req['run_sha256']==sha(read(root/'RUN.json')),'worker request binding')
    run.clear()
    manifest,routes,slots,profiles=run.reconstruct()
    permit(read(root/'PERMIT.json'),manifest['permit_sha256'],scope_of(manifest))
    state=run.json('CHECKPOINT.json')
    indices=batch_indices(slots,wid)
    validate_routes(state,slots,profiles,allow_generating=False)
    require(state['workers'][wid]['status']=='running' and state['events'][-1]==dict(
            sequence=len(state['events'])-1,kind='worker_start',worker_id=wid,attempt_id=None)
            and all(a['status']==('completed' if i<indices[0] else 'not_started')
                    for i,a in enumerate(state['attempts'])),'worker phase or attempt prefix mismatch')
    claim=directory/'CLAIM.json'
    with claim.open('xb') as f:
        f.write(str(os.getpid()).encode())
        f.flush()
        os.fsync(f.fileno())
    def check():
        run.clear()
        require((root/'OPERATOR.lock').is_file() and read(claim)==str(os.getpid()).encode(),'worker claim lost')
    try:
        verify_runtime_packages()
        response=produce(run,wid,state,routes,slots,profiles,Engine(check))
    except Exception as exc:
        response=dict(status='error',failure=type(exc).__name__)
    write_json(directory/'response.json',response)
    return 0 if response['status']=='completed' else 1


def validate_routes(state, slots, profiles, *, allow_generating=False):
    require(state['schema']==SCHEMA and len(state['attempts'])==433 and
            set(state['workers'])=={s['worker_id'] for s in slots},'native route coverage')
    for a,s,row in zip(state['attempts'],slots,profiles):
        keys(a,'attempt_id worker_id status raw eos last_token_id finish_reason input_tokens output_tokens started_at elapsed_seconds failure',
             'native attempt fields')
        require(a['attempt_id']==s['attempt_id'] and a['worker_id']==s['worker_id'],'native route identity')
        status=a['status']
        if status=='not_started':
            require(all(a[k] is None for k in a if k not in ('status','attempt_id','worker_id')),
                    'unstarted route has evidence')
            continue
        require(status in {'completed','generation_error'} or (allow_generating and status=='generating'),
                'invalid native status')
        require(type(a['raw']) is str and a['input_tokens']==row['input_tokens'] and
                isinstance(a['elapsed_seconds'],(int,float)) and a['elapsed_seconds']>=0 and
                datetime.fromisoformat(a['started_at']).tzinfo is not None, 'native input/time mismatch')
        if a['output_tokens'] is not None:
            require(type(a['output_tokens']) is int and 1<=a['output_tokens']<=256 and
                    type(a['last_token_id']) is int and type(a['eos']) is bool and
                    a['eos']==(a['last_token_id']==151645),'native token evidence mismatch')
        else:
            require(all(a[k] is None for k in ('last_token_id','eos','finish_reason')),'missing token metadata')
        if status=='completed':
            require(a['failure'] is None and a['finish_reason'] in {'stop','length'} and
                    a['output_tokens'] is not None and
                    a['output_tokens'] >= (2 if a['raw'] and a['eos'] else 1),'completion metadata mismatch')
        if status=='generation_error':
            require(type(a['failure']) is str and a['failure'],'operational failure reason required')


def validate_constraint(attempt, observed):
    raw=attempt['raw']
    require(attempt['eos'] is True and attempt['last_token_id']==151645 and attempt['finish_reason']=='stop',
            'constrained terminal EOS required')
    state=State().advance(raw)
    require(state.phase=='done' and observed==dict(policy=prep.STRATEGY['constraint_policy'],
            final_phase='done',final_text=raw,eos_enforced=True),'constrained state/raw mismatch')


def validate_telemetry(data, attempt):
    keys(data,'policy callback_calls processor_seconds masked_argmax_interventions forced_steps terminal_eos_is_constraint_enforced',
         'constraint telemetry fields')
    calls=data['callback_calls']
    require(data['policy']==prep.STRATEGY['constraint_policy'] and data['terminal_eos_is_constraint_enforced'] is True
            and type(calls) is int and calls==attempt['output_tokens']+1
            and nonnegative_number(data['processor_seconds'])
            and all(type(data[k]) is int and 0<=data[k]<=calls
                    for k in ('masked_argmax_interventions','forced_steps'))
            and data['forced_steps']>=1,'invalid constraint telemetry')


def attest_worker(directory, source, slots, profiles, attempts, wid, kind):
    indices=batch_indices(slots,wid)
    completed=[i for i in indices if attempts[i]['status']=='completed']
    expected={f'metrics-{slots[i]["attempt_id"]}.json' for i in completed}
    require({p.name for p in directory.glob('metrics-*')}==expected, 'worker metrics coverage mismatch')
    if not completed:
        return
    receipt=strict_json(read(directory/'runtime.json'))
    keys(receipt,'kind config_sha256 source_sha256 loaded token_count_semantics','worker runtime fields')
    require(receipt['kind']==kind and receipt['config_sha256']==prep.CONFIG_SHA256 and
            receipt['source_sha256']==source, 'worker runtime mismatch')
    observed=receipt['loaded']
    if kind==ACTUAL:
        keys(observed,'model_revision model_class packages eos_token_ids template_sha256','loaded runtime fields')
        require(observed['model_revision']==prep.CONFIG['resolved_revision'] and
                isinstance(observed['model_class'],str) and observed['model_class'].startswith('mlx_lm.models.') and
                observed['packages']==prep.CONFIG['packages'] and observed['eos_token_ids']==[151645] and
                observed['template_sha256']==prep.CONFIG['chat_template_sha256'] and
                receipt['token_count_semantics']==TOKEN_SEMANTICS,'actual MLX runtime mismatch')
    else:
        require(observed is None and receipt['token_count_semantics'] is None,'synthetic runtime mismatch')
    require(strict_json(read(directory/'binding.json'))==[dict(slot=slots[i],profile=profiles[i]) for i in indices],
            'worker binding mismatch')
    for i in completed:
        row=strict_json(read(directory/f'metrics-{slots[i]["attempt_id"]}.json'))
        keys(row,'kind route_sha256 profile_sha256 attempt_sha256 constraint_state telemetry','worker metrics fields')
        require(row['kind']==kind and row['route_sha256']==digest(slots[i]) and
                row['profile_sha256']==digest(profiles[i]) and row['attempt_sha256']==digest(attempts[i]),
                'worker metrics route binding mismatch')
        telemetry=row['telemetry']
        validate_constraint(attempts[i],row['constraint_state'])
        validate_telemetry(telemetry['constraint'],attempts[i])
        require(telemetry['constraint']['processor_seconds']<=attempts[i]['elapsed_seconds'],
                'processor time exceeds attempt')
        if kind==ACTUAL:
            keys(telemetry,'kind allocator_memory constraint','MLX metrics fields')
            memory=telemetry['allocator_memory']
            keys(memory,'active cache peak_since_worker_start','MLX allocator fields')
            require(telemetry['kind']==ACTUAL and
                    all(type(v) is int and v>=0 for v in memory.values()) and
                    memory['peak_since_worker_start']>=memory['active'],'invalid MLX telemetry')
        else:
            require(set(telemetry)=={'mock','constraint'} and telemetry['mock'] is True,'invalid synthetic telemetry')


def account_worker(budget, process):
    elapsed, cleanup = process['worker_seconds'], process['cleanup_seconds']
    remaining=prep.TOTAL_SECONDS-budget['worker_seconds']
    deadline=min(prep.WORKER_SECONDS,remaining)
    require(nonnegative_number(elapsed) and nonnegative_number(cleanup) and
            cleanup<=elapsed and deadline>0 and type(process['timed_out']) is bool,
            'invalid worker timing evidence')
    # Timeout cleanup and scheduler delay can carry an aborted worker past its
    # deadline. Such a receipt cannot stand for a normally completed worker.
    if process['timed_out']:
        require(process['reason']=='hard_worker_deadline' and type(process['exitcode']) is int
                and elapsed-cleanup>=deadline,
                'timeout evidence mismatch')
    else:
        require(elapsed-cleanup<=deadline,'worker deadline exceeded')
    budget['worker_count']+=1
    budget['worker_seconds']+=elapsed


def attest_process(directory, wid, manifest, run_hash, exitcode, *, completed, result=None):
    process=strict_json(read(directory/'supervision.json'))
    request=strict_json(read(directory/'request.json'))
    require(process['termination_confirmed'] is True and process['exitcode']==exitcode
            and request['worker']==wid and request['backend']==Driver.backend and request['faults']=={}
            and request['root']==manifest['run_directory'] and request['run_sha256']==run_hash
            and (result is None or process==result), 'supervised process binding mismatch')
    if completed:
        require(type(process['known_pid']) is int and
                str(process['known_pid']).encode()==read(directory/'CLAIM.json'),
                'worker claim does not match supervised PID')
    return process


def _terminal(state, slots, profiles, permitted, phase):
    validate_routes(state,slots,profiles)
    return _validate_journal(state,slots,dict(permitted_slots=permitted,phase=phase))


def execute_full(run, driver):
    manifest,routes,slots,profiles=run.reconstruct()
    permitted=433
    state=run.json('CHECKPOINT.json')
    budget=run.json('BUDGET.json')
    end=0
    failure=None
    for i, stop in enumerate(prep.BATCH_ENDS):
        if stop>permitted: break
        wid=f'batch-{i:03d}'
        end=stop
        run.clear()
        remaining=prep.TOTAL_SECONDS-budget['worker_seconds']
        require(remaining>0 and state['workers'][wid]['status']=='not_started','worker budget or phase consumed')
        directory=run.root/'workers'/wid
        directory.mkdir(mode=0o700)
        state['completion']=None
        state['workers'][wid]=dict(status='running',termination_confirmed=False)
        run.event(state,'worker_start',wid)
        deadline=min(prep.WORKER_SECONDS,remaining)
        result=driver.execute(run,wid,deadline)
        if not result['termination_confirmed']:
            budget['worker_count']+=1
            budget['worker_seconds']+=result['worker_seconds']
            write_json(run.root/'BUDGET.json',budget)
            write_json(run.root/'BLOCKED.json',dict(reason='termination_unconfirmed',worker=wid,supervision=result))
            return dict(status='blocked_termination_unconfirmed',sealed=False)
        state=run.json('CHECKPOINT.json')
        current=[state['attempts'][j] for j in batch_indices(slots,wid)]
        try:
            validate_routes(state,slots,profiles,allow_generating=True)
            completed=any(a['status']=='completed' for a in current)
            attest_process(directory,wid,manifest,sha(read(run.root/'RUN.json')),result['exitcode'],
                           completed=completed,result=result)
            account_worker(budget,result)
            write_json(run.root/'BUDGET.json',budget)
            attest_worker(directory,manifest['source_sha256'],slots,profiles,state['attempts'],wid,run.kind)
            if result['exitcode']==0:
                attest_response(strict_json(read(directory/'response.json')),run.kind)
        except (ValueError,TypeError,KeyError,OSError) as exc:
            write_json(run.root/'BLOCKED.json',dict(reason='worker_authentication_failed',worker=wid,
                       diagnostic=type(exc).__name__,supervision=result))
            return dict(status='blocked_worker_authentication',sealed=False)
        ok=(result['exitcode']==0 and not result['timed_out'] and result['reason'] is None
            and budget['worker_seconds']<=prep.TOTAL_SECONDS and all(a['status']=='completed' for a in current))
        if not ok:
            active=[a for a in current if a['status']=='generating']
            require(len(active)<=1,'multiple live slots')
            if active:
                active[0].update(status='generation_error',failure=result['reason'] or 'worker_failed')
                run.event(state,'attempt_end',wid,active[0]['attempt_id'])
        state['workers'][wid]=dict(status='completed' if ok else 'error',termination_confirmed=True,
                                    exitcode=result['exitcode'])
        run.event(state,'worker_end',wid)
        if not ok:
            failed={a['attempt_id'] for a in current if a['status']=='generation_error'}
            failure=next((e['sequence'] for e in state['events']
                          if e['kind']=='attempt_end' and e['attempt_id'] in failed),len(state['events'])-1)
        state['completion']=dict(kind='operational_abort' if failure is not None else 'completed',
                                  first_failure_event=failure)
        _terminal(state,slots,profiles,end,'full')
        if failure is not None: break
    _terminal(state,slots,profiles,permitted,'full')
    write_json(run.root/'CHECKPOINT.json',state)
    return seal(run,state,routes,slots)


def seal(run,state,routes,slots):
    directory=run.root/'seals/full'
    directory.mkdir(mode=0o700,exist_ok=False)
    write_json(directory/'ledger.json',state)
    if state['completion']['kind']=='completed':
        write_json(directory/'rankings.json',rankings(state,routes))
    names=['RUN.json','BUDGET.json','PLAN.json','PROFILES.json','PERMIT.json']
    worker_files={'request.json','response.json','CLAIM.json','supervision.json','stdout','stderr','binding.json','runtime.json'}
    for wid,w in state['workers'].items():
        if w['status']=='not_started': continue
        worker_dir=run.root/'workers'/wid
        require(not worker_dir.is_symlink(),'unsafe worker directory')
        allowed=worker_files|{f'metrics-{slots[j]["attempt_id"]}.json' for j in batch_indices(slots,wid)}
        for path in worker_dir.iterdir():
            require(path.name in allowed and not path.is_symlink() and path.is_file(),'unlisted worker evidence')
            names.append(str(path.relative_to(run.root)))
    for name in names:
        target=directory/name
        target.parent.mkdir(parents=True,exist_ok=True)
        atomic(target,read(run.root/name))
    payload=sorted(str(f.relative_to(directory)) for f in directory.rglob('*') if f.is_file())
    inventory={name:dict(bytes=len(raw),sha256=sha(raw)) for name in payload
               for raw in [read(directory/name)]}
    write_json(directory/'INVENTORY.json',inventory)
    pin=sha(read(directory/'INVENTORY.json'))
    _,checked=_verify(run,pin)
    for f in directory.rglob('*'):
        if f.is_file(): f.chmod(0o400)
    for d,_,_ in os.walk(directory,topdown=False):
        Path(d).chmod(0o500)
    return dict(status=state['completion']['kind'],sealed=True,inventory_sha256=pin,
                started=checked['started_attempts'],not_started=checked['not_started_attempts'],
                experiment_complete=state['completion']['kind']=='completed')


def verify(run,pin):
    run.clear()
    completion=run.json('CHECKPOINT.json')['completion']
    require(not completion or completion['kind']!='operational_abort','failed run cannot be accepted')
    state,checked=_verify(run,pin)
    run.clear()
    require(state['completion']['kind'] =='completed','failed seal cannot be accepted')
    return state,checked


def _verify(run,pin):
    run.clear()
    directory=run.root/'seals/full'
    require(not directory.is_symlink(),'invalid seal path')
    raw=read(directory/'INVENTORY.json')
    require(sha(raw)==pin,'external inventory pin mismatch')
    inventory=strict_json(raw)
    paths=list(directory.rglob('*'))
    require(all(not f.is_symlink() for f in paths) and
            {str(f.relative_to(directory)) for f in paths if f.is_file()}==set(inventory)|{'INVENTORY.json'},
            'seal member mismatch')
    for name,binding in inventory.items():
        require(not Path(name).is_absolute() and '..' not in Path(name).parts,'unsafe seal member')
        payload=read(directory/name)
        require(binding==dict(bytes=len(payload),sha256=sha(payload)),'sealed payload hash mismatch')
    manifest,routes,slots,profiles=run.reconstruct()
    for name in ('RUN.json','PLAN.json','PROFILES.json','PERMIT.json'):
        require(read(directory/name)==read(run.root/name),'sealed plan or permit mismatch')
    permit(read(directory/'PERMIT.json'),manifest['permit_sha256'],scope_of(manifest))
    state=strict_json(read(directory/'ledger.json'))
    checked=_terminal(state,slots,profiles,433,'full')
    budget=dict(worker_seconds=0.0,worker_count=0)
    started_workers=[e['worker_id'] for e in state['events'] if e['kind']=='worker_start']
    require({p.name for p in (directory/'workers').iterdir()}==set(started_workers),
            'sealed worker coverage mismatch')
    for wid in started_workers:
        w=state['workers'][wid]
        require(w['termination_confirmed'] is True,'worker termination unconfirmed')
        worker_dir=directory/'workers'/wid
        completed=any(a['worker_id']==wid and a['status']=='completed' for a in state['attempts'])
        process=attest_process(worker_dir,wid,manifest,sha(read(directory/'RUN.json')),w['exitcode'],
                               completed=completed)
        account_worker(budget,process)
        if w['status']=='completed':
            require(process['exitcode']==0 and not process['timed_out'] and process['reason'] is None
                    and budget['worker_seconds']<=prep.TOTAL_SECONDS,
                    'normal worker completion mismatch')
            attest_response(strict_json(read(worker_dir/'response.json')),run.kind)
        attest_worker(worker_dir,manifest['source_sha256'],slots,profiles,state['attempts'],wid,run.kind)
    saved_budget=strict_json(read(directory/'BUDGET.json'))
    require(type(saved_budget.get('worker_count')) is int and nonnegative_number(saved_budget.get('worker_seconds'))
            and saved_budget==budget,'sealed worker budget mismatch')
    if state['completion']['kind']=='completed':
        require(strict_json(read(directory/'rankings.json'))==rankings(state,routes),'original ranking projection drift')
    else:
        require(not (directory/'rankings.json').exists(),'failed run must not export rankings')
    return state,checked


def rankings(state,prompts):
    require(len(state['attempts'])==len(prompts)==433 and
            all(a['status']=='completed' for a in state['attempts']),'incomplete Official433 rankings')
    return [dict(user_id=p.user_id, pool_sha256=p.canonical_pool_sha256,
                 ranking=decode_alias_top10(a['raw'],p))
            for a,p in zip(state['attempts'],prompts)]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--request',type=Path,help=argparse.SUPPRESS)
    subs=parser.add_subparsers(dest='operation')
    full=subs.add_parser('full')
    for name in ('run','archive','profiles','permit'):
        full.add_argument('--'+name,type=Path,required=True)
    full.add_argument('--permit-sha256',required=True)
    verifier=subs.add_parser('verify')
    verifier.add_argument('--run',type=Path,required=True)
    verifier.add_argument('--inventory-sha256',required=True)
    a=parser.parse_args()
    os.umask(0o077)
    if a.request:
        return worker(a.request)
    if a.operation=='verify':
        _,verified=verify(Run(a.run),a.inventory_sha256)
        print(verified)
        return 0
    if a.operation!='full':
        parser.error('specify full or verify')
    prep.require_offline()
    run=start(a.run,a.archive,a.profiles,read(a.permit),a.permit_sha256)
    with runner.operator_lock(run):
        try:
            result=execute_full(run,Driver())
        except Exception as exc:
            runner._blocked_persistence(run,exc)
    print(result)
    return 0 if result['experiment_complete'] else 2


if __name__=='__main__':
    raise SystemExit(main())
