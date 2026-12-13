"""July run storage. Atomic writes and checksum verification reuse Executor V1."""
import csv
import io
import json
from pathlib import Path
import re

from individual.chenfengru.final_executor_v1.storage import Store as FrozenStore, atomic, read, write_json
from individual.chenfengru.final_llm_v1 import prompt_contract as p
from . import native as base
from .intake import DELIVERY, FILES, accept_files, source_digest

native = base


class Store(FrozenStore):
    _context = None

    @classmethod
    def create(cls, root, context, files, *, approval, source_sha, run_id):
        base.require(len(context.trust.selected_users) == 200, 'fixed 200-user plan required')
        directory = Path(root)
        directory.mkdir(mode=0o700, parents=False, exist_ok=False)
        store = cls(directory)
        # Initial receipt precedes environment discovery and child startup.
        write_json(directory/'INITIAL.json', dict(status='preparing', synthetic_only=False, model_calls=0))
        (directory/'inputs').mkdir(mode=0o700);(directory/'workers').mkdir(mode=0o700);(directory/'seals').mkdir(mode=0o700)
        atomic(directory/'PILOT-AUTHORIZATION.json', approval)
        expected_prepared_pin = p.digest({name:base.sha(raw) for name,raw in files.items()})
        for name, raw in files.items():atomic(directory/'inputs'/name, raw)
        manifest = dict(schema='july-production-run-v1', synthetic_only=False, model_calls_authorized=True,
            prepared_pin=expected_prepared_pin, files={name:base.sha(raw) for name,raw in files.items()},
            config_sha256=base.CONFIG_SHA256, run_id=run_id,
            adapter_source_sha256=source_sha, pilot_authorization_sha256=base.sha(approval),
            delivery=DELIVERY,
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
        manifest=base.strict_json(read(self.root/'RUN.json'))
        base.require(manifest['schema']=='july-production-run-v1' and
                     manifest['delivery']==DELIVERY and manifest['config_sha256']==base.CONFIG_SHA256,
                     'July run binding mismatch')
        if self._context is None:
            base.require(manifest['adapter_source_sha256']==source_digest(), 'adapter source drift')
            files={name:read(self.root/'inputs'/name) for name in set(FILES)|{'profiles.json'}}
            file_pins={name:base.sha(raw) for name,raw in files.items()}
            base.require(file_pins==manifest['files'] and p.digest(file_pins)==manifest['prepared_pin'],
                         'prepared input drift')
            self._context=accept_files(files,manifest['files']['profiles.json'])
            for phase in ('pilot','full'):
                base.require(manifest['specs'][phase]==native.execution_spec(
                    self._context,manifest['run_id'],phase=phase),'pre-start plan drift')
            base.require(base.strict_json(read(self.root/'PLAN.json'))==native.plan(self._context,manifest['run_id']),
                         'plan file drift')
        return self._context,manifest

    def verify_worker(self, wid, *, require_completion_response=True):
        directory=self.root/'workers'/wid
        cfg=json.loads(base.CONFIG_BYTES)
        runtime=base.strict_json(read(directory/'runtime.json'))
        _,manifest=self.context()
        base.require(runtime==dict(packages=cfg['packages'],config_sha256=base.CONFIG_SHA256,
                     model_revision=cfg['resolved_revision'],eos_token_ids=cfg['eos_token_ids'],
                     adapter_source_sha256=manifest['adapter_source_sha256']), 'worker runtime drift')
        # Error/absent terminal responses are normal after a failed worker.
        # The pinned runtime and pre-generation binding authenticate its prefix.
        if require_completion_response:
            response=base.strict_json(read(directory/'response.json'))
            base.require(response['kind']=='actual_mlx_native' and response['simulated'] is False and
                         response['token_count_semantics']=='n+1_including_terminal_eos', 'worker backend drift')
        ctx,_=self.context()
        _,profiles,_=base.materials(ctx)
        rows=[dict(attempt_id=a['attempt_id'],binding=a['binding'],
              input_tokens=profiles[a['user_id']]['input_tokens'],chat_template_sha256=cfg['chat_template_sha256'])
              for a in self.load()['attempts'] if a['worker_id']==wid]
        base.require(base.strict_json(read(directory/'binding.json'))==dict(kind='actual_mlx_native',
                     config_sha256=base.CONFIG_SHA256,bindings=rows), 'worker binding evidence drift')

    def seal(self, phase):
        ctx,manifest=self.context();ledger=self.load();raw=p.canonical(ledger)
        prior_pin=None
        if phase=='full':
            continuation=json.loads(read(self.root/'CONTINUATION.json'));prior_pin=continuation['pilot_inventory_sha256']
            prior=self.verify_seal('pilot',prior_pin)
            base.require(ledger['attempts'][:20]==prior['attempts'][:20] and
                         ledger['events'][:len(prior['events'])]==prior['events'],'pilot prefix modified before final sealing')
        result=native.accept_evidence(ctx,raw,expected_sha256=base.sha(raw),run_id=manifest['run_id'],
                                     execution_spec_sha256=p.digest(manifest['specs'][phase]))
        directory=self.root/'seals'/phase;directory.mkdir(mode=0o700,exist_ok=False)
        atomic(directory/'ledger.json',raw);write_json(directory/'acceptance.json',result)
        write_json(directory/'outcomes.json',result['outcomes'])
        # Accepted-only rows; absent outputs remain explicit unserved ledger slots.
        csvfile=io.StringIO(newline='');writer=csv.writer(csvfile);writer.writerow(['method','user_id','rank','ISIN'])
        for outcome in result['outcomes']:
            if outcome['accepted']:
                for rank,asset in enumerate(outcome['ranking'],1):writer.writerow([outcome['arm'],outcome['user_id'],rank,asset])
        atomic(directory/'predictions.csv',csvfile.getvalue().encode())
        write_json(directory/'BUDGET.json',json.loads(read(self.root/'BUDGET.json')))
        # Worker evidence copied byte-exact into this immutable phase seal.
        payload=['ledger.json','acceptance.json','predictions.csv','BUDGET.json','outcomes.json']
        for name in ['RUN.json','PLAN.json','PILOT-AUTHORIZATION.json']:
            atomic(directory/name,read(self.root/name));payload.append(name)
        (directory/'inputs').mkdir(mode=0o700)
        for name in manifest['files']:
            atomic(directory/'inputs'/name,read(self.root/'inputs'/name));payload.append('inputs/'+name)
        if phase=='full':
            for name in ('CONTINUATION.json', 'CONTINUATION-AUTHORIZATION.json', 'PILOT-ACCEPTANCE.json'):
                atomic(directory/name,read(self.root/name));payload.append(name)
        worker_files=[f for f in (self.root/'workers').glob('*/*') if f.is_file()]
        if worker_files:(directory/'workers').mkdir(mode=0o700)
        for file in sorted(worker_files):
            base.require(not file.is_symlink() and file.name in {'request.json','response.json','metrics.json',
                'supervision.json','stdout','stderr','cleanup-error.json','binding.json','runtime.json','CLAIM.json'}
                or (not file.is_symlink() and re.fullmatch(r'metrics-[0-9a-f]{64}\.json', file.name)),
                'unsafe or nonallowlisted worker evidence')
            base.require(file.parent.name in ledger['workers'] and not file.parent.is_symlink(), 'unsafe worker directory')
            destination=directory/'workers'/(file.parent.name+'-'+file.name)
            atomic(destination,read(file));payload.append(str(destination.relative_to(directory)))
        inventory=dict(schema='july-production-seal-v1',synthetic_only=False,official_submission=False,
            run_manifest_sha256=base.sha(read(self.root/'RUN.json')),
            prepared_pin=manifest['prepared_pin'],full_plan_sha256=base.sha(read(self.root/'PLAN.json')),
            evidence_sha256=base.sha(raw),execution_spec_sha256=p.digest(manifest['specs'][phase]),
            outcome=result['execution_outcome'],input_files=manifest['files'],
            prior_pilot_inventory_sha256=prior_pin,
            files={name:dict(sha256=base.sha(read(directory/name)),size=len(read(directory/name))) for name in payload})
        write_json(directory/'INVENTORY.json',inventory)
        pin=base.sha(read(directory/'INVENTORY.json'))
        self.verify_seal(phase,pin)
        for name in payload+['INVENTORY.json']:
            (directory/name).chmod(0o400)
        for path in sorted((path for path in directory.rglob('*') if path.is_dir()), reverse=True):
            path.chmod(0o500)
        directory.chmod(0o500)
        return directory,pin,result

    def verify_seal(self, phase, expected_pin):
        base.require(phase in {'pilot','full'}, 'invalid seal phase')
        base.require(not any((self.root/n).exists() or (self.root/n).is_symlink()
                     for n in ('FAILURE.json','BLOCKED.json')), 'blocked run cannot be accepted')
        directory=self.root/'seals'/phase
        inventory=base.strict_json(read(directory/'INVENTORY.json'))
        base.require(inventory['schema']=='july-production-seal-v1' and not inventory['synthetic_only'],
                     'July seal required')
        for path in directory.rglob('*'):
            base.require(not path.is_symlink(), 'unsafe seal member')
        seen={str(x.relative_to(directory)) for x in directory.rglob('*') if x.is_file()}
        base.require(seen==set(inventory['files'])|{'INVENTORY.json'}, 'seal file set mismatch')
        ledger=super().verify_seal(phase,expected_pin)
        ctx,manifest=self.context()
        raw=read(directory/'ledger.json')
        result=native.accept_evidence(ctx,raw,expected_sha256=inventory['evidence_sha256'],
              execution_spec_sha256=p.digest(manifest['specs'][phase]),run_id=manifest['run_id'])
        base.require(result==base.strict_json(read(directory/'acceptance.json')) and
                     result['outcomes']==base.strict_json(read(directory/'outcomes.json')), 'native seal mismatch')
        return ledger
