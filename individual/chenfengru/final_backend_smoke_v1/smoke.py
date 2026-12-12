"""Fixed-fixture-only smoke; no CSV/user input, retry, continuation or real mode."""
import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import os

from individual.chenfengru.final_llm_v1 import prompt_contract as p
from individual.chenfengru.final_llm_independent_v1 import suite
from individual.chenfengru.final_native_v1 import native as base
from individual.chenfengru.final_native_v2 import native
from individual.chenfengru.final_native_v1.team_api import SOURCE_PINS,TEAM_REVISION
from individual.chenfengru.final_executor_v1 import storage,inputs,runner
from individual.chenfengru.final_executor_v1.producer import MlxEngine,produce

FIXTURE_SHA='025a6575034587a18e8440cebf5ca0df6229ed8c3afac623c091549cb88657d4'
PROMPT_SHA='432291acd4ad5b2e93be3e747f515cba081cbc72b7c8b47f5c8bd3127ccaa714'
TOKEN_SHA='6b694f9241ce44c6cc4bef044bef10d1375f2c4a53500efc2235712823f13119'
RUN='INVENTED-FIXED-TWO-CALL-SMOKE'


def fixed_record():
    suite.verify_manifest();meta,prepared=suite.cases()[0]
    user=json.loads(prepared.user_message);inverse=dict(prepared.alias_to_asset)
    features={inverse[r['alias']]:{**{k:v for k,v in r.items() if k!='alias'},'asset_id':inverse[r['alias']]}
              for r in user['candidate_rows']}
    payload=dict(user_id=prepared.user_id,ordered_candidates=list(prepared.canonical_assets),
        features=[features[a] for a in prepared.canonical_assets],
        candidate_buy_sequence=[dict(asset_id=inverse[e['alias']],timestamp=e['timestamp'])
            for e in user['recent_candidate_buy_events_oldest_to_newest']])
    record=dict(payload=payload,reference_only=dict(restricted_latest_buy_top10=payload['ordered_candidates'][:10]),
        sha256=p.digest(payload),ordered_pool_sha256=p.digest(payload['ordered_candidates']),
        features_sha256=p.digest(payload['features']),sequence_sha256=p.digest(payload['candidate_buy_sequence']))
    base.require(record['sha256']==FIXTURE_SHA and p.prepare_prompt(record)==prepared and prepared.prompt_sha256==PROMPT_SHA,
                 'frozen fixture reconstruction mismatch')
    return record


def source_pins():
    root=Path(__file__).resolve().parents[3]
    names=['individual/chenfengru/final_backend_smoke_v1/smoke.py',
           'individual/chenfengru/final_executor_v1/producer.py','individual/chenfengru/final_executor_v1/runner.py',
           'individual/chenfengru/final_executor_v1/storage.py','individual/chenfengru/final_executor_v1/inputs.py',
           'individual/chenfengru/final_native_v1/native.py','individual/chenfengru/final_native_v2/native.py',
           'individual/chenfengru/final_native_v1/team_api.py',
           'individual/chenfengru/final_llm_independent_v1/suite.py',
           'individual/chenfengru/final_llm_independent_v1/fixture-manifest.json',
           'individual/chenfengru/final_llm_v1/preflight.py',
           'individual/chenfengru/final_llm_v1/synthetic_stress.py',
           'individual/chenfengru/final_llm_constrained_v1/runner.py']
    names+=list(json.loads(base.CONFIG_BYTES)['method_source_sha256'])
    return {name:base.sha((root/name).read_bytes()) for name in sorted(set(names))}


def specification():
    fixed_record()
    return dict(schema='fixed-invented-backend-smoke-v1',fixture_sha256=FIXTURE_SHA,prompt_sha256=PROMPT_SHA,
        config_sha256=base.CONFIG_SHA256,fixture_metadata=suite.cases()[0][0],
        rendered_token_ids_sha256=TOKEN_SHA,input_tokens=2609,source_sha256=source_pins(),arms=['free','constrained'],max_model_calls=2,
        worker_seconds=600,real_inputs=False,retry=False,fallback=False,repair=False)


@dataclass(frozen=True)
class Permit:
    approval_bytes: bytes
    independent_approval_sha256: str
    def verify(self):
        base.require(base.sha(self.approval_bytes)==self.independent_approval_sha256,'independent owner approval seal mismatch')
        a=base.strict_json(self.approval_bytes)
        base.keys(a,'schema spec_sha256 owner_authorization_reference independent_review_reference','approval schema')
        base.require(a['schema']=='owner-fixed-invented-two-call-authorization-v1' and
                     a['spec_sha256']==p.digest(specification()),'approval scope/source mismatch')
        base.require(all(type(a[k]) is str and a[k].strip() for k in
            ['owner_authorization_reference','independent_review_reference']),'approval/review references required')
        # These references and the external hash MUST be authenticated by the
        # operator out of band. Hashes/reference strings do not prove consent.


class SmokeEngine(MlxEngine):
    """Explicit reviewed synthetic authorization path, not a real-input override."""
    def __init__(self,permit,root):
        self.permit=permit;self.consumed=[];self.root=Path(root)
        from individual.chenfengru.final_llm_v1.synthetic_stress import DEFAULT_MODEL
        super().__init__(DEFAULT_MODEL)
    def _authorize(self):self.permit.verify()
    def load(self):
        super().load()
        from individual.chenfengru.final_executor_v1.producer import verify_runtime_packages
        storage.write_json(self.root/'workers/batch-000/runtime.json',dict(
            resolved_snapshot=str(Path(self.model_path).expanduser().resolve()),
            packages=verify_runtime_packages(),config_sha256=base.CONFIG_SHA256,
            source_sha256=source_pins(),eos_token_ids=sorted(self.tokenizer.eos_token_ids),
            chat_template_sha256=self.template_sha256,integrity='pinned metadata; not all weight bytes hashed'))
    def render(self,prepared):
        base.require(prepared==p.prepare_prompt(fixed_record()),'worker fixed prompt mismatch')
        ids=super().render(prepared)
        base.require(len(ids)==2609 and inputs.token_hash(ids)==TOKEN_SHA,'frozen token profile mismatch')
        storage.write_json(self.root/'workers/batch-000/bindings.json',dict(
            prompt_sha256=prepared.prompt_sha256,rendered_token_ids_sha256=inputs.token_hash(ids),
            input_tokens=len(ids),chat_template_sha256=self.template_sha256,config_sha256=base.CONFIG_SHA256,
            alias_sha256=prepared.alias_assignment_sha256,display_sha256=prepared.display_sha256))
        return ids
    def metrics(self):
        metrics=super().metrics()
        storage.write_json(self.root/f'workers/batch-000/metrics-{len(self.consumed)-1}.json',metrics)
        return metrics
    def stream(self,prepared,ids,arm,index):
        self._authorize()
        base.require(prepared==p.prepare_prompt(fixed_record()) and index==len(self.consumed) and
            index<2 and arm==['free','constrained'][index],'fixed fixture/order/call cap violation')
        self.consumed.append(arm)  # Consumed before entering actual generation.
        return super().stream(prepared,ids,arm,index)


def context(renderer):
    record=fixed_record();uid=record['payload']['user_id'];pool=record['payload']['ordered_candidates']
    oldhash=lambda v:base.sha(json.dumps(v,sort_keys=True,separators=(',',':')).encode())
    # Synthetic envelope only; not a claim of historical CSV reconstruction.
    m=dict(schema=p.SOURCE_SCHEMA,status='proposal_not_prompt_ready',cutoff=p.CUTOFF,
        candidate_rule='g0-g1-recent-buy50-original-asset-v1',feature_version='buy-count-last-day-age-distinct-buyers-v1',
        alias_status='not_assigned',implementation_sha256=SOURCE_PINS['input_bridge.py'],
        selection_status='full_historical_warm_cohort',sequence_view='all-pre-cutoff-candidate-buys-timestamp-asset-id-tie-v1',
        source_receipts={},eligible_assets=pool,full_warm_users=[uid],selected_users=[uid],
        g0_cohort_sha256=oldhash([uid]),g0_universe_sha256=oldhash(pool),records_sha256=p.digest([record]))
    bundle=p.canonical(dict(manifest=m,records=[record],manifest_sha256=p.digest(m)))
    measured=inputs.profiles([record],renderer)
    if renderer.kind=='actual_offline_tokenizer_only':
        base.require(measured[0]['input_tokens']==2609 and measured[0]['rendered_token_ids_sha256']==TOKEN_SHA,
                     'parent frozen token profile mismatch')
    profiles=p.canonical(measured)
    att=p.canonical(dict(schema='native-input-reconstruction-attestation-v1',validator_revision=TEAM_REVISION,
        bundle_sha256=base.sha(bundle),manifest_sha256=p.digest(m),source_receipts_sha256=p.digest({}),
        cohort_sha256=m['g0_cohort_sha256'],universe_sha256=m['g0_universe_sha256'],
        selected_users_sha256=p.digest([uid]),valid=True))
    trust=base.InputTrust(base.sha(bundle),p.digest(m),p.digest({}),m['g0_cohort_sha256'],m['g0_universe_sha256'],
        (uid,),base.sha(att),base.sha(profiles))
    return base.accept_inputs(bundle,profiles,att,trust)


class SmokeStore(storage.Store):
    """Separate fixed two-slot store; production Store.create stays 200-user-only."""
    def context(self):
        run=json.loads(storage.read(self.root/'RUN.json'))
        base.require(run['spec']==specification(),'smoke source/spec drift')
        files={name:storage.read(self.root/name) for name in run['files']}
        base.require({n:base.sha(b) for n,b in files.items()}==run['files'],'smoke context file drift')
        base.require(set(files)=={'inputs.json','profiles.json','trust.json','reconstruction.json'},'fixed input file set required')
        ctx=inputs.restore_context(files)
        base.require(json.loads(ctx.bundle_bytes)['records']==[fixed_record()],'fixed record bytes required')
        base.require(ctx.trust.selected_users==(p.prepare_prompt(fixed_record()).user_id,),'fixed invented user required')
        return ctx,run
    @classmethod
    def create(cls,path,renderer,permit):
        permit.verify();root=Path(path);root.mkdir(mode=0o700,parents=False,exist_ok=False)
        storage.write_json(root/'INITIAL.json',dict(status='preparing',scope='invented_two_call_only'))
        try:return cls._prepare(root,renderer,permit)
        except BaseException as exc:
            try:storage.write_json(root/'FAILURE.json',dict(status='preparation_failed',reason=type(exc).__name__,model_calls=0))
            except Exception:pass  # Do not mask the preparation/persistence failure.
            raise
    @classmethod
    def _prepare(cls,root,renderer,permit):
        ctx=context(renderer() if callable(renderer) else renderer)
        files=inputs.context_files(ctx)
        for name,raw in files.items():storage.atomic(root/name,raw)
        run=dict(spec=specification(),files={n:base.sha(b) for n,b in files.items()},run_id=RUN)
        storage.write_json(root/'RUN.json',run);storage.atomic(root/'APPROVAL.json',permit.approval_bytes)
        (root/'workers').mkdir();(root/'workers/batch-000').mkdir()
        _,profiles,prompts=base.materials(ctx);slots=native.plan(ctx,RUN);attempts=[]
        for slot in slots:
            q=prompts[slot['user_id']]
            a=dict(**slot,attempt_number=1,binding=base._binding(ctx,q,profiles[q.user_id]),status='not_started',
                   fallback_used=False,retry_used=False,repair_used=False,failure_reason='planned_not_started')
            for k in ('raw_text raw_valid eos_observed last_token_id finish_reason eos_kind constraint started_at elapsed_seconds input_tokens output_tokens').split():a[k]=None
            attempts.append(a)
        ledger=dict(schema=native.SCHEMA,input_sha256=ctx.trust.bundle_sha256,profiles_sha256=ctx.trust.profiles_sha256,
            config=json.loads(base.CONFIG_BYTES),run_id=RUN,plan_sha256=p.digest(slots),
            execution_spec=native.execution_spec(ctx,RUN,phase='full'),events=[],completion=None,
            workers={'batch-000':dict(status='running',exitcode=None,termination_confirmed=False,failure_reason=None)},attempts=attempts)
        store=cls(root);store.event(ledger,'worker_start','batch-000');return store


class Driver(runner.ProcessFakeDriver):
    # Same reviewed supervision; explicit backend identity, no fake label.
    backend='fixed-invented-mlx-smoke-v1'
    worker_module='individual.chenfengru.final_backend_smoke_v1.smoke'


def worker(request_path):
    request=json.loads(storage.read(request_path))
    base.require(request['backend']==Driver.backend and request['worker']=='batch-000' and not request['faults'],
                 'invalid smoke worker request')
    store=SmokeStore(request['root'])
    base.require(base.sha(storage.read(store.root/'RUN.json'))==request['run_sha256'],'child run seal mismatch')
    pin=json.loads(storage.read(store.root/'AUTHORIZATION-PIN.json'))['sha256']
    permit=Permit(storage.read(store.root/'APPROVAL.json'),pin);permit.verify();store.context()
    try:response=produce(store,'batch-000',SmokeEngine(permit,store.root));code=0
    except Exception as exc:response=dict(status='error',reason=type(exc).__name__);code=1
    storage.write_json(store.root/'workers/batch-000/response.json',response);return code


def finish(store,result):
    if not result['termination_confirmed']:
        storage.write_json(store.root/'BLOCKED.json',dict(reason='termination_unconfirmed',no_seal=True));return False
    ledger=store.load()
    response_path=store.root/'workers/batch-000/response.json'
    response=json.loads(storage.read(response_path)) if response_path.exists() else {}
    ok=(result['exitcode']==0 and not result['timed_out'] and result['reason'] is None and
        response.get('status')=='completed' and all(a['status']=='completed' for a in ledger['attempts']))
    if not ok:runner._failure_attempt(store,ledger,'timeout' if result['timed_out'] else 'abnormal_exit',result['reason'] or 'worker_failure')
    ledger['workers']['batch-000']=dict(status='completed' if ok else 'timeout' if result['timed_out'] else 'error',
        exitcode=result['exitcode'],termination_confirmed=True,failure_reason=None if ok else result['reason'] or 'worker_failure')
    store.event(ledger,'worker_end','batch-000')
    failure=next((e['sequence'] for e in ledger['events'] if e['kind']=='attempt_end' and
        next(a for a in ledger['attempts'] if a['attempt_id']==e['attempt_id'])['status']!='completed'),None)
    if not ok and failure is None:failure=len(ledger['events'])-1
    ledger['completion']=dict(kind='operational_abort' if failure is not None else 'completed',first_failure_event=failure)
    store.save(ledger);ctx,_=store.context();raw=p.canonical(ledger)
    accepted=native.accept_evidence(ctx,raw,expected_sha256=base.sha(raw),run_id=RUN,
                                    execution_spec_sha256=p.digest(ledger['execution_spec']))
    actual=False
    if ok and response.get('simulated') is False:
        runtime=json.loads(storage.read(store.root/'workers/batch-000/runtime.json'))
        binding=json.loads(storage.read(store.root/'workers/batch-000/bindings.json'))
        _,profiles,prompts=base.materials(ctx);prepared=next(iter(prompts.values()));profile=profiles[prepared.user_id]
        cfg=json.loads(base.CONFIG_BYTES)
        from individual.chenfengru.final_llm_v1.synthetic_stress import DEFAULT_MODEL
        base.require(runtime['resolved_snapshot']==str(Path(DEFAULT_MODEL).expanduser().resolve()) and
            runtime['config_sha256']==base.CONFIG_SHA256 and runtime['packages']==cfg['packages'] and
            runtime['source_sha256']==source_pins() and runtime['eos_token_ids']==[151645] and
            runtime['chat_template_sha256']==profile['chat_template_sha256'],'actual runtime identity mismatch')
        base.require(binding==dict(prompt_sha256=prepared.prompt_sha256,
            rendered_token_ids_sha256=profile['rendered_token_ids_sha256'],input_tokens=profile['input_tokens'],
            chat_template_sha256=profile['chat_template_sha256'],config_sha256=base.CONFIG_SHA256,
            alias_sha256=prepared.alias_assignment_sha256,display_sha256=prepared.display_sha256),
            'parent/worker binding evidence mismatch')
        base.require(response.get('kind')=='actual_mlx_native' and
            response.get('token_count_semantics')=='n+1_including_terminal_eos','actual producer semantics required')
        actual=True
    gate=ok and actual and all(o['eos_complete'] and o['status']=='completed' for o in accepted['outcomes']) and accepted['outcomes'][1]['accepted']
    seal=store.root/'seal';seal.mkdir(exist_ok=False)
    storage.atomic(seal/'ledger.json',raw);storage.write_json(seal/'RESULT.json',dict(engineering_gate=gate,synthetic_only=True,
        maximum_calls=2,actual_backend_verified=actual,acceptance=accepted,official_predictions=False))
    names=set(json.loads(storage.read(store.root/'RUN.json'))['files']) | {
        'INITIAL.json','RUN.json','APPROVAL.json','AUTHORIZATION-PIN.json','CHECKPOINT.json',
        'seal/ledger.json','seal/RESULT.json'}
    allowed_worker={'request.json','response.json','metrics.json','metrics-0.json','metrics-1.json',
                    'supervision.json','stdout','stderr','cleanup-error.json','runtime.json','bindings.json'}
    for f in (store.root/'workers/batch-000').iterdir():
        base.require(f.name in allowed_worker and not f.is_symlink() and f.is_file(),'unexpected worker artifact')
        names.add(str(f.relative_to(store.root)))
    for directory,expected in [(store.root/'workers',{'batch-000'}),(seal,{'ledger.json','RESULT.json'})]:
        base.require(not directory.is_symlink() and {f.name for f in directory.iterdir()}==expected,'unexpected evidence directory')
    base.require(not (store.root/'workers/batch-000').is_symlink(),'unsafe worker directory')
    # Explicit file allowlist; never recursively archive a supplied directory.
    expected_root={n.split('/')[0] for n in names}|{'OPERATOR.lock'}
    base.require(all(f.name in expected_root and not f.is_symlink() for f in store.root.iterdir()),'unexpected root artifact')
    payload={n:base.sha(storage.read(store.root/n)) for n in sorted(names)}
    storage.write_json(seal/'INVENTORY.json',payload)
    verify_inventory(store.root,base.sha(storage.read(seal/'INVENTORY.json')))
    return gate


def verify_inventory(root,pin):
    root=Path(root)
    base.require(not any((root/n).exists() or (root/n).is_symlink() for n in ['FAILURE.json','BLOCKED.json']),
                 'failure/blocked marker overrides historical seal; no recovery')
    raw=storage.read(root/'seal/INVENTORY.json')
    base.require(base.sha(raw)==pin,'inventory seal mismatch')
    for name,digest in json.loads(raw).items():
        base.require(not Path(name).is_absolute() and '..' not in Path(name).parts,'unsafe inventory member')
        base.require(base.sha(storage.read(root/name))==digest,'sealed checksum mismatch')
    return pin


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--spec',action='store_true');parser.add_argument('--output',type=Path)
    parser.add_argument('--authorization',type=Path);parser.add_argument('--authorization-sha256')
    parser.add_argument('--request',type=Path,help=argparse.SUPPRESS)
    args=parser.parse_args(argv)
    if args.request:return worker(args.request)
    if args.spec:print(json.dumps(specification(),indent=2));return 0
    if not(args.output and args.authorization and args.authorization_sha256):parser.error('reviewed owner authorization, independent hash and fresh output required')
    permit=Permit(storage.read(args.authorization),args.authorization_sha256);permit.verify()
    from individual.chenfengru.final_llm_v1.synthetic_stress import DEFAULT_MODEL
    store=SmokeStore.create(args.output,lambda:inputs.OfflineTokenizerRenderer(DEFAULT_MODEL),permit)
    storage.write_json(store.root/'AUTHORIZATION-PIN.json',dict(sha256=args.authorization_sha256))
    with runner.operator_lock(store):
        try:passed=finish(store,Driver().execute(store,'batch-000',600))
        except Exception as exc:runner._blocked_persistence(store,exc)
    if (store.root/'seal/INVENTORY.json').is_file():
        try:
            raw=storage.read(store.root/'seal/INVENTORY.json');verify_inventory(store.root,base.sha(raw))
            for name in list(json.loads(raw))+['seal/INVENTORY.json']:os.chmod(store.root/name,0o400)
        except Exception as exc:runner._blocked_persistence(store,exc)
        print(json.dumps(dict(gate=passed,inventory_sha256=base.sha(raw))))
    return 0 if passed else 2


if __name__=='__main__':raise SystemExit(main())
