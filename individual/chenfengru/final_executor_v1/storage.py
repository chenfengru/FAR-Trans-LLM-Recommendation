"""Private atomic checkpoints and immutable phase seals; one writer at a time."""
import csv
import io
import json
import os
from pathlib import Path
import tempfile

from individual.chenfengru.final_llm_v1 import prompt_contract as p
from individual.chenfengru.final_native_v1 import native as base
from individual.chenfengru.final_native_v2 import native as native
from .inputs import context_files, restore_context


def atomic(path, raw):
    path = Path(path)
    base.require(not path.is_symlink() and path.parent.is_dir(), 'unsafe atomic destination')
    fd, temporary = tempfile.mkstemp(prefix='.'+path.name+'-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(raw);stream.flush();os.fsync(stream.fileno())
        os.replace(temporary, path)
        d = os.open(path.parent, os.O_RDONLY)
        try:os.fsync(d)
        finally:os.close(d)
    finally:
        if os.path.exists(temporary):os.unlink(temporary)


def write_json(path, value):
    atomic(path, p.canonical(value))


def read(path):
    path = Path(path)
    base.require(path.is_file() and not path.is_symlink(), 'missing/unsafe private artifact')
    return path.read_bytes()


def prepared_pin(context):
    return p.digest({name:base.sha(raw) for name,raw in context_files(context).items()})


def source_pins():
    root=Path(__file__).parent
    return {name:base.sha((root/name).read_bytes()) for name in
            ['__init__.py','inputs.py','storage.py','producer.py','runner.py','worker.py']}


class Store:
    def __init__(self, root):
        self.root = Path(root)
        base.require(not self.root.is_symlink(), 'unsafe run directory')

    @classmethod
    def create(cls, root, context, *, expected_prepared_pin, run_id):
        base.require(prepared_pin(context) == expected_prepared_pin, 'independent prepared-input seal mismatch')
        base.require(len(context.trust.selected_users) == 200, 'fixed 200-user plan required')
        directory = Path(root)
        directory.mkdir(mode=0o700, parents=False, exist_ok=False)
        store = cls(directory)
        # Initial receipt precedes environment discovery and child startup.
        write_json(directory/'INITIAL.json', dict(status='preparing', synthetic_only=True, model_calls=0))
        (directory/'inputs').mkdir(mode=0o700);(directory/'workers').mkdir(mode=0o700);(directory/'seals').mkdir(mode=0o700)
        files = context_files(context)
        for name, raw in files.items():atomic(directory/'inputs'/name, raw)
        manifest = dict(schema='invented-executor-run-v1', synthetic_only=True, model_calls=False,
            prepared_pin=expected_prepared_pin, files={name:base.sha(raw) for name,raw in files.items()},
            config_sha256=base.CONFIG_SHA256, run_id=run_id,
            executor_source_sha256=source_pins(),
            specs={phase:native.execution_spec(context,run_id,phase=phase) for phase in ['pilot','full']})
        write_json(directory/'RUN.json', manifest)
        slots = native.plan(context, run_id);write_json(directory/'PLAN.json', slots)
        bundle, profiles, prompts = base.materials(context)
        attempts=[]
        for slot in slots:
            prompt=prompts[slot['user_id']]
            a=dict(**slot, attempt_number=1, binding=base._binding(context,prompt,profiles[prompt.user_id]),
                status='not_started', fallback_used=False,retry_used=False,repair_used=False,failure_reason='planned_not_started')
            for name in ('raw_text raw_valid eos_observed last_token_id finish_reason eos_kind constraint '
                         'started_at elapsed_seconds input_tokens output_tokens').split():a[name]=None
            attempts.append(a)
        ledger=dict(schema=native.SCHEMA, input_sha256=context.trust.bundle_sha256,
            profiles_sha256=context.trust.profiles_sha256,config=json.loads(base.CONFIG_BYTES),run_id=run_id,
            plan_sha256=p.digest(slots),execution_spec=manifest['specs']['pilot'],events=[],completion=None,
            workers={s['worker_id']:dict(status='not_started',exitcode=None,termination_confirmed=True,
                        failure_reason='planned_not_started') for s in slots},attempts=attempts)
        store.save(ledger);write_json(directory/'BUDGET.json',dict(worker_seconds=0.0,workers=0,cleanup_seconds=0.0))
        return store

    def context(self):
        manifest=json.loads(read(self.root/'RUN.json'))
        base.require(manifest['synthetic_only'] is True and manifest['config_sha256']==base.CONFIG_SHA256,
                     'run kind/configuration mismatch')
        base.require(manifest['executor_source_sha256']==source_pins(),'executor source drift')
        files={name:read(self.root/'inputs'/name) for name in ['inputs.json','profiles.json','trust.json','reconstruction.json']}
        base.require({n:base.sha(b) for n,b in files.items()}==manifest['files'], 'immutable input artifact changed')
        ctx=restore_context(files)
        base.require(prepared_pin(ctx)==manifest['prepared_pin'], 'prepared context mismatch')
        return ctx,manifest

    def load(self):return json.loads(read(self.root/'CHECKPOINT.json'))
    def save(self, ledger):write_json(self.root/'CHECKPOINT.json',ledger)
    def event(self, ledger, kind, wid, aid=None):
        ledger['events'].append(dict(sequence=len(ledger['events']),kind=kind,worker_id=wid,attempt_id=aid))
        self.save(ledger)  # Durable before any call/launch after a *_start event.

    def seal(self, phase):
        ctx,manifest=self.context();ledger=self.load();raw=p.canonical(ledger)
        prior_pin=None
        if phase=='full':
            continuation=json.loads(read(self.root/'CONTINUATION.json'));prior_pin=continuation['pilot_inventory_sha256']
            prior=self.verify_seal('pilot',prior_pin)
            base.require(ledger['attempts'][:40]==prior['attempts'][:40] and
                         ledger['events'][:len(prior['events'])]==prior['events'],'pilot prefix modified before final sealing')
        result=native.accept_evidence(ctx,raw,expected_sha256=base.sha(raw),run_id=manifest['run_id'],
                                     execution_spec_sha256=p.digest(ledger['execution_spec']))
        directory=self.root/'seals'/phase;directory.mkdir(mode=0o700,exist_ok=False)
        atomic(directory/'ledger.json',raw);write_json(directory/'acceptance.json',result)
        # Accepted-only rows; absent outputs remain explicit unserved ledger slots.
        csvfile=io.StringIO(newline='');writer=csv.writer(csvfile);writer.writerow(['method','user_id','rank','ISIN'])
        for outcome in result['outcomes']:
            if outcome['accepted']:
                for rank,asset in enumerate(outcome['ranking'],1):writer.writerow([outcome['arm'],outcome['user_id'],rank,asset])
        atomic(directory/'predictions.csv',csvfile.getvalue().encode())
        write_json(directory/'BUDGET.json',json.loads(read(self.root/'BUDGET.json')))
        # Worker evidence copied byte-exact into this immutable phase seal.
        payload=['ledger.json','acceptance.json','predictions.csv','BUDGET.json']
        for name in ['RUN.json','PLAN.json']:
            atomic(directory/name,read(self.root/name));payload.append(name)
        (directory/'inputs').mkdir(mode=0o700)
        for name in manifest['files']:
            atomic(directory/'inputs'/name,read(self.root/'inputs'/name));payload.append('inputs/'+name)
        if phase=='full':
            atomic(directory/'CONTINUATION.json',read(self.root/'CONTINUATION.json'));payload.append('CONTINUATION.json')
        worker_files=[f for f in (self.root/'workers').glob('*/*') if f.is_file()]
        if worker_files:(directory/'workers').mkdir(mode=0o700)
        for file in sorted(worker_files):
            base.require(not file.is_symlink() and file.name in {'request.json','response.json','metrics.json',
                'supervision.json','stdout','stderr','cleanup-error.json'} and file.parent.name in ledger['workers'],
                'unsafe or nonallowlisted worker evidence')
            destination=directory/'workers'/(file.parent.name+'-'+file.name)
            atomic(destination,read(file));payload.append(str(destination.relative_to(directory)))
        inventory=dict(schema='invented-executor-seal-v1',synthetic_only=True,official_submission=False,
            run_manifest_sha256=base.sha(read(self.root/'RUN.json')),
            prepared_pin=manifest['prepared_pin'],full_plan_sha256=base.sha(read(self.root/'PLAN.json')),
            evidence_sha256=base.sha(raw),execution_spec_sha256=p.digest(ledger['execution_spec']),
            outcome=result['execution_outcome'],input_files=manifest['files'],
            prior_pilot_inventory_sha256=prior_pin,
            files={name:dict(sha256=base.sha(read(directory/name)),size=len(read(directory/name))) for name in payload})
        write_json(directory/'INVENTORY.json',inventory)
        return directory,base.sha(read(directory/'INVENTORY.json')),result

    def verify_seal(self, phase, expected_pin):
        directory=self.root/'seals'/phase;raw=read(directory/'INVENTORY.json')
        base.require(base.sha(raw)==expected_pin,'independent prior seal pin mismatch')
        inventory=json.loads(raw);_,manifest=self.context()
        base.require(inventory['run_manifest_sha256']==base.sha(read(self.root/'RUN.json')) and
                     inventory['full_plan_sha256']==base.sha(read(self.root/'PLAN.json')),
                     'sealed run/plan mismatch')
        for name,pin in inventory['files'].items():
            base.require(not Path(name).is_absolute() and '..' not in Path(name).parts,'unsafe inventory member')
            raw=read(directory/name)
            base.require(base.sha(raw)==pin['sha256'] and len(raw)==pin['size'],'sealed payload modified')
        return json.loads(read(directory/'ledger.json'))
