"""Operator entrypoint. A reviewed source digest and scoped external permits are required."""
import argparse
import json
import os
from pathlib import Path

from individual.chenfengru.final_executor_v1 import runner
from individual.chenfengru.final_executor_v1.producer import MlxEngine, verify_runtime_packages
from individual.chenfengru.final_executor_v1.storage import atomic, read, write_json
from individual.chenfengru.final_llm_v1.synthetic_stress import DEFAULT_MODEL
from individual.chenfengru.final_llm_v1 import prompt_contract as p
from . import intake, native
from .phase import execute_phase
from .producer import produce
from .store import Store


class Driver(runner.ProcessFakeDriver):
    backend = 'july-development-mlx-v1'
    worker_module = 'individual.chenfengru.final_july_production_v1.cli'
    actual = True


class Engine(MlxEngine):
    def __init__(self, check_authorization, directory, source_sha):
        self._check_authorization = check_authorization
        self.directory = directory
        self.source_sha = source_sha
        super().__init__(DEFAULT_MODEL)

    def load(self):
        super().load()
        write_json(self.directory/'runtime.json',dict(packages=verify_runtime_packages(),
                   config_sha256=native.CONFIG_SHA256,model_revision=Path(self.model_path).name,
                   eos_token_ids=sorted(self.tokenizer.eos_token_ids),adapter_source_sha256=self.source_sha))

    def _authorize(self):
        self._check_authorization()


def refuse_blocked(root):
    native.require(not any((root/n).exists() or (root/n).is_symlink()
                   for n in ('FAILURE.json','BLOCKED.json')), 'July run is blocked')


def pilot(directory, profiles_path, root, raw, pin):
    source = intake.source_digest()
    permit = intake.authorization(raw, pin, 'pilot', root, source)
    native.require(not root.exists() and not root.is_symlink(), 'fresh run directory required')
    files = intake.load_delivery(directory)
    files['profiles.json'] = read(profiles_path)
    ctx = intake.accept_files(files, permit['profiles_sha256'])
    store = Store.create(root, ctx, files, approval=raw, source_sha=source, run_id=root.name)
    with runner.operator_lock(store):
        try:
            return execute_phase(store, 'pilot', Driver())
        except Exception as exc:
            runner._blocked_persistence(store, exc)


def continuation(store, raw, pin, acceptance, pilot_pin, driver):
    with runner.operator_lock(store):
        refuse_blocked(store.root)
        consumed = store.root/'CONTINUATION.json'
        native.require(not consumed.exists() and not consumed.is_symlink(), 'continuation already consumed')
        _, run = store.context()
        permit = intake.authorization(raw, pin, 'continue', store.root, run['adapter_source_sha256'], pilot_pin)
        native.require(permit['profiles_sha256']==run['files']['profiles.json'], 'continuation profile pin mismatch')
        acceptance_pin = permit['pilot_acceptance_sha256']
        native.require(native.sha(acceptance)==acceptance_pin, 'external pilot acceptance byte pin mismatch')
        review = native.strict_json(acceptance)
        native.keys(review, 'schema pilot_inventory_sha256 run_manifest_sha256 decision reviewer_reference',
                    'independent pilot acceptance schema')
        native.require(review['schema']=='july-independent-pilot-acceptance-v1' and
                       review['pilot_inventory_sha256']==pilot_pin and review['decision']=='accept_for_continuation' and
                       type(review['reviewer_reference']) is str and review['reviewer_reference'].strip() and
                       review['run_manifest_sha256']==native.sha(read(store.root/'RUN.json')),
                       'pilot acceptance scope mismatch')
        prior = store.verify_seal('pilot', pilot_pin)
        native.require(prior['completion']['kind']=='pilot_boundary', 'pilot operational abort')
        native.require(read(store.root/'CHECKPOINT.json')==read(store.root/'seals/pilot/ledger.json') and
                       read(store.root/'BUDGET.json')==read(store.root/'seals/pilot/BUDGET.json'),
                       'pilot checkpoint or budget drift')
        try:
            atomic(store.root/'CONTINUATION-AUTHORIZATION.json',raw)
            atomic(store.root/'PILOT-ACCEPTANCE.json',acceptance)
            write_json(consumed, dict(kind='july_production_one_shot', pilot_inventory_sha256=pilot_pin,
                       authorization_sha256=pin, acceptance_sha256=acceptance_pin,
                       prefix_attempts_sha256=p.digest(prior['attempts'][:20]),
                       prefix_events_sha256=p.digest(prior['events'])))
            return execute_phase(store, 'full', driver)
        except Exception as exc:
            runner._blocked_persistence(store, exc)


def worker(request_path):
    require_offline()
    request = native.strict_json(read(request_path))
    native.require(request['backend']==Driver.backend and request['faults']=={}, 'July worker request scope')
    root=Path(request['root'])
    wid=request['worker']
    native.require(wid in {f'batch-{i:03}' for i in range(10)}, 'invalid worker batch')
    directory=root/'workers'/wid
    native.require(request_path.resolve()==directory/'request.json' and (root/'OPERATOR.lock').is_file(),
                   'supervised worker request required')
    store=Store(root)
    refuse_blocked(root)
    native.require(native.sha(read(root/'RUN.json'))==request['run_sha256'], 'worker run seal drift')
    ctx, run=store.context()
    pilot_raw=read(root/'PILOT-AUTHORIZATION.json')
    pilot_permit = intake.authorization(pilot_raw,run['pilot_authorization_sha256'],'pilot',root,run['adapter_source_sha256'])
    native.require(pilot_permit['profiles_sha256']==ctx.trust.profiles_sha256, 'worker pilot profile pin mismatch')
    ledger=store.load()
    phase='pilot' if wid=='batch-000' else 'full'
    slots=native.plan(ctx,run['run_id'])
    offset=int(wid[-3:])*20
    native.require(ledger['execution_spec']==run['specs'][phase] and ledger['completion'] is None and
                   ledger['events'][-1]==dict(sequence=len(ledger['events'])-1,kind='worker_start',
                                            worker_id=wid,attempt_id=None) and
                   len(ledger['attempts'])==200 and ledger['workers'][wid]['status']=='running' and
                   all(all(a[k]==slot[k] for k in slot) for a,slot in zip(ledger['attempts'],slots)) and
                   all(a['status']==('completed' if i<offset else 'not_started')
                       for i,a in enumerate(ledger['attempts'])), 'worker checkpoint scope mismatch')
    if phase=='full':
        cont=native.strict_json(read(root/'CONTINUATION.json'))
        permit=intake.authorization(read(root/'CONTINUATION-AUTHORIZATION.json'),cont['authorization_sha256'],
             'continue',root,run['adapter_source_sha256'],cont['pilot_inventory_sha256'])
        native.require(permit['profiles_sha256']==ctx.trust.profiles_sha256 and
                       native.sha(read(root/'PILOT-ACCEPTANCE.json'))==permit['pilot_acceptance_sha256'],
                       'worker pilot acceptance pin mismatch')
        prior=store.verify_seal('pilot',cont['pilot_inventory_sha256'])
        native.require(prior['completion']['kind']=='pilot_boundary' and
                       prior['attempts'][:20]==ledger['attempts'][:20] and
                       prior['events']==ledger['events'][:len(prior['events'])], 'worker pilot prefix mismatch')
    # A worker request may be consumed only once, even before model load.
    claim=directory/'CLAIM.json'
    with claim.open('xb') as f:
        f.write(p.canonical(dict(pid=os.getpid(),worker=wid,run_sha256=request['run_sha256'])))
        f.flush()
        os.fsync(f.fileno())
    def check_authorization():
        refuse_blocked(root)
        native.require((root/'OPERATOR.lock').is_file() and
                       native.strict_json(read(claim))['pid']==os.getpid(), 'worker claim lost')
    try:
        # Engine retains frozen load, rendering, decoder, sampling and stream settings.
        engine=Engine(check_authorization,directory,run['adapter_source_sha256'])
        response=produce(store,wid,engine)
        native.require(response['simulated'] is False, 'actual backend required')
        code=0
    except Exception as exc:
        response=dict(status='error',reason=type(exc).__name__)
        code=1
    write_json(directory/'response.json',response)
    return code


def require_offline():
    native.require(all(os.environ.get(k)=='1' for k in ('HF_HUB_OFFLINE','TRANSFORMERS_OFFLINE')),
                   'offline runtime required')


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--request',type=Path,help=argparse.SUPPRESS)
    subs=parser.add_subparsers(dest='operation')
    subs.add_parser('source-digest')
    for operation in ('pilot','continue','verify'):
        sub=subs.add_parser(operation)
        sub.add_argument('--run',type=Path,required=True)
        if operation!='verify':
            sub.add_argument('--authorization',type=Path,required=True)
            sub.add_argument('--authorization-sha256',required=True)
        if operation=='pilot':
            sub.add_argument('--handoff',type=Path,required=True)
            sub.add_argument('--profiles',type=Path,required=True)
        if operation=='continue':
            sub.add_argument('--pilot-acceptance',type=Path,required=True)
        if operation!='pilot':
            sub.add_argument('--inventory-sha256',required=True)
        if operation=='verify':
            sub.add_argument('--phase',choices=('pilot','full'),required=True)
    args=parser.parse_args(argv)
    os.umask(0o077)
    if args.request:
        return worker(args.request)
    if args.operation=='source-digest':
        print(intake.source_digest())
        return 0
    if not args.operation:
        parser.error('specify an operation')
    root=args.run.absolute()
    if args.operation=='verify':
        Store(root).verify_seal(args.phase,args.inventory_sha256)
        print(json.dumps(dict(verified=True,phase=args.phase,inventory_sha256=args.inventory_sha256)))
        return 0
    require_offline()
    raw=read(args.authorization)
    if args.operation=='pilot':
        result=pilot(args.handoff,args.profiles,root,raw,args.authorization_sha256)
    else:
        result=continuation(Store(root),raw,args.authorization_sha256,read(args.pilot_acceptance),
                            args.inventory_sha256,Driver())
    print(json.dumps(result,sort_keys=True))
    return 0 if result['status'] in {'pilot_boundary','completed'} else 2


if __name__=='__main__':
    raise SystemExit(main())
