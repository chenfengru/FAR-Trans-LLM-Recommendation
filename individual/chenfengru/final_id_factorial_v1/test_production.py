"""Production-boundary tests with invented data and no model access."""
import copy
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

from individual.chenfengru.final_native_v1.native import sha, strict_json
from individual.chenfengru.final_llm_v1.prompt_contract import canonical, digest
from individual.chenfengru.final_executor_v1.storage import write_json
from . import design, execution as run, intake, preparation as prep
from .test_factorial import fixture


class Renderer:
    template_sha256 = prep.CONFIG['chat_template_sha256']

    def render(self, prepared):
        return list(bytes.fromhex(digest(prepared.to_messages())))


class FakeEngine(Renderer):
    def __init__(self, fail_at=None):
        self.fail_at=fail_at
        self.calls=[]

    def load(self):
        pass

    def stream(self, prepared, ids, arm, index):
        assert arm=='free'
        self.calls.append(index)
        if index==self.fail_at:
            raise RuntimeError('invented interruption')
        yield SimpleNamespace(text='[]' if index==0 else json.dumps([f'C{i:02d}' for i in range(1,11)]),
                              token=151645,generation_tokens=20,finish_reason='stop')

    def synchronize(self):
        pass

    def metrics(self):
        return {'mock':True}


class MockDriver:
    def __init__(self, engine):
        self.engine=engine
        self.batches=[]

    def execute(self, store,wid,deadline):
        self.batches.append(wid)
        _,routes,slots,profiles=store.reconstruct()
        directory=store.root/'workers'/wid
        write_json(directory/'request.json',dict(worker=wid,backend=run.Driver.backend,faults={},
            root=str(store.root.resolve()),run_sha256=sha((store.root/'RUN.json').read_bytes())))
        (directory/'CLAIM.json').write_bytes(b'123')
        response=run.produce(store,wid,store.json('CHECKPOINT.json'),routes,slots,profiles,self.engine)
        write_json(directory/'response.json',response)
        result=dict(exitcode=0 if response['status']=='completed' else 1,termination_confirmed=True,
                    timed_out=False,reason=None,worker_seconds=1.0,cleanup_seconds=0.0,known_pid=123)
        write_json(directory/'supervision.json',result)
        return result


class ProductionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases=[fixture(i) for i in range(50)]
        cls.routes,cls.slots=prep.plan(cls.cases)
        cls.profiles=[prep.profile(route,Renderer())[0] for route in cls.routes]

    def setUp(self):
        sandbox=tempfile.TemporaryDirectory()
        self.addCleanup(sandbox.cleanup)
        self.directory=Path(sandbox.name)
        self.root=self.directory/'run'
        self.addCleanup(lambda: [p.chmod(0o700) for p in self.root.rglob('*') if p.is_dir()])
        loader=patch.object(intake,'load',return_value=self.cases)
        self.loader=loader.start()
        self.addCleanup(loader.stop)
        envelope=dict(schema='g2-stage1-preflight-v1',input_pins=intake.PINS,
            source_sha256=prep.source_digest(),config=prep.CONFIG,config_sha256=prep.CONFIG_SHA256,
            plan_sha256=digest(self.slots),profiles=self.profiles)
        self.profile_path=self.directory/'profiles'
        self.profile_path.write_bytes(canonical(envelope))
        self.scope=dict(run_directory=str(self.root.resolve()),source_sha256=prep.source_digest(),
            input_sha256=intake.PINS['archive'],plan_sha256=digest(self.slots),
            config_sha256=prep.CONFIG_SHA256,profiles_sha256=sha(self.profile_path.read_bytes()))

    def permit(self,phase='pilot',pilot=None,acceptance=None):
        return canonical(dict(schema='g2-stage1-permit-v1',phase=phase,scope=self.scope,
            owner_reference='invented',review_reference='invented',input_access_reference='invented',
            pilot_inventory_sha256=pilot,pilot_acceptance_sha256=acceptance))

    def start(self):
        raw=self.permit()
        return run.start(self.root,self.directory,self.directory,self.profile_path,raw,sha(raw),synthetic=True)

    def test_unauthorized_before_input_or_load(self):
        with patch.object(run,'Engine') as engine,self.assertRaises(ValueError):
            run.start(self.root,self.directory,self.directory,self.profile_path,b'{}','0'*64)
        self.loader.assert_not_called()
        engine.assert_not_called()

    def test_context_limit_treatment_drift_and_repeat_token_drift(self):
        with patch.object(Renderer,'render',return_value=[1]*7937),self.assertRaisesRegex(ValueError,'context'):
            prep.profile(self.routes[0],Renderer())
        for index, key in [(0,'prompt_sha256'),(4,'tokens_sha256')]:
            rows=copy.deepcopy(self.profiles)
            rows[index][key]='0'*64
            with self.assertRaises(ValueError):
                prep.check_profiles(self.routes,rows)

    def test_pilot_continue_invalid_and_full_accounting(self):
        store=self.start()
        driver=MockDriver(FakeEngine())
        pilot=run.execute_phase(store,'pilot',driver)
        self.assertEqual((pilot['started'],pilot['not_started']),(25,185))
        pin=pilot['inventory_sha256']
        prior,_=run.verify(store,'pilot',pin)
        summary=store.json('seals/pilot/summary.json')
        self.assertEqual(summary['arms']['I0']['dispositions']['invalid_raw'],1)
        acceptance=canonical(dict(schema='g2-stage1-pilot-acceptance-v1',pilot_inventory_sha256=pin,
             run_manifest_sha256=digest(store.json('RUN.json')),decision='accept_for_continuation',
             reviewer_reference='invented'))
        raw=self.permit('continue',pin,sha(acceptance))
        result=run.continue_run(store,raw,sha(raw),pin,acceptance,driver)
        self.assertTrue(result['experiment_complete'])
        state,checked=run.verify(store,'full',result['inventory_sha256'])
        self.assertEqual(checked['started_attempts'],210)
        run.check_prefix(state,prior)
        self.assertEqual(driver.engine.calls,list(range(210)))
        with self.assertRaisesRegex(ValueError,'already consumed'):
            run.continue_run(store,raw,sha(raw),pin,acceptance,driver)
        changed=list(self.cases)
        changed[0]=fixture(51)
        self.loader.return_value=changed
        with self.assertRaisesRegex(ValueError,'route drift'):
            run.verify(store,'full',result['inventory_sha256'])

    def test_operational_failure_stops_and_accounts_suffix(self):
        store=self.start()
        driver=MockDriver(FakeEngine(fail_at=2))
        result=run.execute_phase(store,'pilot',driver)
        self.assertEqual((result['status'],result['started'],result['not_started']),('operational_abort',3,207))
        self.assertEqual(driver.engine.calls,[0,1,2])
        self.assertEqual(driver.batches,['batch-000'])
        with self.assertRaisesRegex(ValueError,'failed run'):
            run.verify(store,'pilot',result['inventory_sha256'])

    def test_evidence_mismatch_blocks_without_seal(self):
        store=self.start()
        class Drift(MockDriver):
            def execute(self, store,wid,deadline):
                result=super().execute(store,wid,deadline)
                write_json(store.root/'workers'/wid/'binding.json',[])
                return result
        driver=Drift(FakeEngine())
        result=run.execute_phase(store,'pilot',driver)
        self.assertFalse(result['sealed'])
        self.assertTrue((store.root/'BLOCKED.json').is_file())
        self.assertFalse((store.root/'seals/pilot').exists())

    def test_external_archive_and_member_pins(self):
        data={name:canonical({'invented':name}) for name in intake.MEMBERS}
        data['INVENTORY.json']=canonical({n:dict(bytes=len(b),sha256=sha(b)) for n,b in data.items()})
        stream=io.BytesIO()
        with zipfile.ZipFile(stream,'w') as archive:
            for n,b in data.items():
                archive.writestr(n,b)
            archive.comment=b'x'*(18041-len(stream.getvalue())-22-
                                 sum(46+len(n) for n in data))
        raw=stream.getvalue()
        self.assertEqual(len(raw),18041)
        pins=dict({n:sha(b) for n,b in data.items()},archive=sha(raw))
        self.assertEqual(intake.archive_members(raw,pins),data)
        with self.assertRaisesRegex(ValueError,'archive'):
            intake.archive_members(raw,dict(pins,archive='0'*64))
        with self.assertRaisesRegex(ValueError,'member'):
            intake.archive_members(raw,dict(pins,**{'inputs.json':'0'*64}))

    def test_manifest_cohort_pool_and_feature_corruption(self):
        src_records=[]
        records=[]
        for case in self.cases:
            pool=list(case.canonical_assets)
            parent_features=[dict(asset_id=a,distinct_buyers=50-i,
                                  historical_buy_count=case.features[a]['prior_asset_buys'])
                             for i,a in enumerate(pool)]
            payload=dict(user_id=case.user_id,ordered_candidates=pool,features=parent_features)
            src_records.append(dict(payload=payload,sha256=digest(payload),ordered_pool_sha256=digest(pool),
                                    features_sha256=digest(parent_features)))
            rows=[dict(candidate_id=a,**case.features[a]) for a in pool]
            records.append(dict(user_id=case.user_id,ordered_candidates=pool,feature_rows=rows,
                                ordered_pool_sha256=digest(pool),feature_rows_sha256=digest(rows),
                                source_record_sha256=digest(payload)))
        original={'records':src_records*4}
        source=dict(cutoff='2021-05-01',selected_users=[c.user_id for c in self.cases]+
                    [f'OTHER-{i}' for i in range(150)],source_receipts={},records_sha256=digest(original['records']))
        original.update(manifest=source,manifest_sha256=digest(source))
        manifest=dict(candidates=50,cutoff='2021-05-01',feature_names=list(design.FEATURES),
            model_calls_authorized=False,provenance='new deterministic historical reconstruction; not recovered original archived feature bytes',
            raw_source_sha256={},rows=2500,schema='may50-three-feature-input-v1',source_bundle_raw_sha256='invented',
            source_manifest_sha256=digest(source),source_selection='invented',source_sha256={},users=50)
        schema=dict.fromkeys((*design.FEATURES,'precision','excluded'),'invented')
        schema['precision']='exact ratio rounded six decimals half-even'
        provenance=dict(source_receipts={},labels_read=False,llm_calls=0,new_fits=0,scoring_calls=0)
        files={'SCHEMA.json':canonical(schema),'PROVENANCE.json':canonical(provenance)}

        def validate(rows, wrong_manifest=False):
            m=dict(manifest,records_sha256=digest(rows),ordered_pools_sha256=digest([r['ordered_candidates'] for r in rows]),
                   selected_users_sha256=digest([r['user_id'] for r in rows]))
            bundle=dict(manifest=m,manifest_sha256=digest(m),records=rows)
            pins=dict(manifest='0'*64 if wrong_manifest else digest(m),source_manifest=digest(source),source_bundle='invented')
            return intake.validate(dict(files,**{'inputs.json':canonical(bundle)}),original,pins)

        self.assertEqual(len(validate(records)),50)
        with self.assertRaisesRegex(ValueError,'manifest'):
            validate(records,wrong_manifest=True)
        with self.assertRaisesRegex(ValueError,'cohort order'):
            validate(records[::-1])
        changed=copy.deepcopy(records)
        changed[0]['ordered_candidates'].reverse()
        changed[0]['ordered_pool_sha256']=digest(changed[0]['ordered_candidates'])
        with self.assertRaisesRegex(ValueError,'pool'):
            validate(changed)
        changed=copy.deepcopy(records)
        changed[0]['feature_rows'][0]['normalized_popularity']=0.99
        with self.assertRaisesRegex(ValueError,'row binding'):
            validate(changed)
        changed[0]['feature_rows_sha256']=digest(changed[0]['feature_rows'])
        with self.assertRaisesRegex(ValueError,'popularity'):
            validate(changed)

    def test_unconfirmed_termination_blocks_export_and_next_worker(self):
        store=self.start()
        class Unconfirmed:
            calls=[]
            def execute(self, store,wid,deadline):
                self.calls.append(wid)
                return dict(termination_confirmed=False,worker_seconds=1.0)
        driver=Unconfirmed()
        result=run.execute_phase(store,'pilot',driver)
        self.assertEqual(driver.calls,['batch-000'])
        self.assertFalse(result['sealed'])
        self.assertFalse((store.root/'seals/pilot').exists())
        self.assertEqual(store.json('BLOCKED.json')['reason'],'termination_unconfirmed')

    def sealed_pilot(self):
        store=self.start()
        result=run.execute_phase(store,'pilot',MockDriver(FakeEngine()))
        self.assertTrue(result['sealed'])
        root=store.root/'seals/pilot'
        for path in [root,*root.rglob('*')]:
            path.chmod(0o700 if path.is_dir() else 0o600)
        return store,root

    def repin(self, root):
        data={str(f.relative_to(root)):dict(bytes=len(raw),sha256=sha(raw))
              for f in root.rglob('*') if f.is_file() and f.name!='INVENTORY.json'
              for raw in [f.read_bytes()]}
        write_json(root/'INVENTORY.json',data)
        return sha((root/'INVENTORY.json').read_bytes())

    def test_metrics_missing_corrupt_extra_and_swapped_rejected_even_when_repinned(self):
        store,root=self.sealed_pilot()
        worker=root/'workers/batch-000'
        first,second=sorted(worker.glob('metrics-*'))[:2]
        saved=first.read_bytes()
        for bad in (None,b'bad JSON',second.read_bytes()):
            with self.subTest(bad=bad is None):
                if bad is None:
                    first.unlink()
                else:
                    first.write_bytes(bad)
                with self.assertRaises(ValueError):
                    run.verify(store,'pilot',self.repin(root))
                first.write_bytes(saved)
        (worker/'metrics-unbound.json').write_bytes(saved)
        with self.assertRaisesRegex(ValueError,'metrics coverage'):
            run.verify(store,'pilot',self.repin(root))

    def test_budget_and_deadline_reconstructed(self):
        store,root=self.sealed_pilot()
        budget=root/'BUDGET.json'
        for bad in (dict(worker_count=2,worker_seconds=1.0),dict(worker_count=1,worker_seconds=2.0)):
            write_json(budget,bad)
            with self.assertRaisesRegex(ValueError,'worker budget'):
                run.verify(store,'pilot',self.repin(root))
        supervision=root/'workers/batch-000/supervision.json'
        process=strict_json(supervision.read_bytes())
        write_json(supervision,dict(process,worker_seconds=601.0))
        write_json(budget,dict(worker_count=1,worker_seconds=601.0))
        with self.assertRaisesRegex(ValueError,'deadline'):
            run.verify(store,'pilot',self.repin(root))
        write_json(supervision,dict(process,cleanup_seconds=2.0))
        with self.assertRaisesRegex(ValueError,'timing'):
            run.verify(store,'pilot',self.repin(root))
        with self.assertRaisesRegex(ValueError,'deadline'):
            run.account_worker(dict(worker_count=9,worker_seconds=5999.5),process)

    def test_synthetic_and_wrong_terminal_semantics_refused(self):
        store,root=self.sealed_pilot()
        pin=self.repin(root)
        with self.assertRaisesRegex(ValueError,'run identity'):
            run.verify(run.Run(store.root),'pilot',pin)
        response=root/'workers/batch-000/response.json'
        write_json(response,dict(strict_json(response.read_bytes()),token_count_semantics='incorrect'))
        with self.assertRaisesRegex(ValueError,'terminal response'):
            run.verify(store,'pilot',self.repin(root))
        with self.assertRaisesRegex(ValueError,'terminal response'):
            run.attest_response(dict(status='completed',kind=run.ACTUAL,token_count_semantics=None,
                                     load_and_binding_seconds=1.0),run.ACTUAL)

    def test_latches_and_failed_run_refuse_new_acceptance(self):
        store,root=self.sealed_pilot()
        pin=self.repin(root)
        for marker in ('BLOCKED.json','FAILURE.json'):
            write_json(store.root/marker,{'reason':'invented'})
            with self.assertRaisesRegex(ValueError,'run blocked'):
                run.verify(store,'pilot',pin)
            (store.root/marker).unlink()
        state=store.json('CHECKPOINT.json')
        state['completion']['kind']='operational_abort'
        write_json(store.root/'CHECKPOINT.json',state)
        with self.assertRaisesRegex(ValueError,'failed run'):
            run.verify(store,'pilot',pin)
