"""Invented-only verification of the constrained adapter and paired estimand."""
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from individual.chenfengru.final_id_factorial_v1 import analysis, design
from individual.chenfengru.final_id_factorial_v1.test_factorial import fixture
from individual.chenfengru.final_id_factorial_v1.test_production import Renderer
from individual.chenfengru.final_executor_v1.storage import write_json
from individual.chenfengru.final_llm_v1.prompt_contract import canonical, digest
from . import comparison, execution as run, preparation as prep


class FakeEngine(Renderer):
    def load(self):
        pass

    def stream(self, prepared, ids, arm, index):
        assert arm=='constrained'
        self.raw=json.dumps([f'C{i:02d}' for i in range(1,11)],separators=(',',':'))
        yield SimpleNamespace(text=self.raw,token=151645,generation_tokens=43,finish_reason='stop')

    def final_constraint(self):
        return dict(policy=prep.STRATEGY['policy'],final_phase='done',final_text=self.raw,eos_enforced=True)

    def synchronize(self):
        pass

    def metrics(self):
        return dict(mock=True,constraint=dict(policy=prep.STRATEGY['policy'],callback_calls=44,
            processor_seconds=0.0,masked_argmax_interventions=2,forced_steps=4,
            terminal_eos_is_constraint_enforced=True))


class MockDriver:
    def execute(self, store,wid,deadline):
        _,routes,slots,profiles=store.reconstruct()
        directory=store.root/'workers'/wid
        write_json(directory/'request.json',dict(worker=wid,backend=run.Driver.backend,faults={},
                   root=str(store.root.resolve()),run_sha256=run.sha((store.root/'RUN.json').read_bytes())))
        (directory/'CLAIM.json').write_bytes(b'123')
        response=run.produce(store,wid,store.json('CHECKPOINT.json'),routes,slots,profiles,FakeEngine())
        write_json(directory/'response.json',response)
        result=dict(exitcode=0 if response['status']=='completed' else 1,termination_confirmed=True,
                    timed_out=False,reason=None,worker_seconds=1.0,cleanup_seconds=0.0,known_pid=123)
        write_json(directory/'supervision.json',result)
        return result


class Stage2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases=[fixture(i) for i in range(50)]
        cls.routes,cls.slots=prep.plan(cls.cases)
        cls.profiles=[prep.profile(route,Renderer())[0] for route in cls.routes]

    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory=Path(tmp.name)
        self.root=self.directory/'run'
        self.addCleanup(lambda: [p.chmod(0o700) for p in self.root.rglob('*') if p.is_dir()])
        for target in (patch.object(prep,'STAGE1_PLAN',digest(self.slots)),
                       patch.object(prep,'STAGE1_ROWS',digest(self.profiles)),
                       patch.object(run.intake,'load',return_value=self.cases)):
            target.start()
            self.addCleanup(target.stop)
        self.profile_path=self.directory/'profiles'
        write_json(self.profile_path,prep.envelope(self.slots,self.profiles))
        self.scope=dict(run_directory=str(self.root.resolve()),source_sha256=prep.source_digest(),
            input_sha256=run.intake.PINS['archive'],plan_sha256=digest(self.slots),
            config_sha256=prep.CONFIG_SHA256,profiles_sha256=run.sha(self.profile_path.read_bytes()),
            strategy=prep.STRATEGY,stage1_inventory_sha256=prep.STAGE1_INVENTORY)

    def permit(self,phase='pilot',pilot=None,acceptance=None,schema='g2-stage2-permit-v1'):
        return canonical(dict(schema=schema,phase=phase,scope=self.scope,
            owner_reference='invented',review_reference='invented',input_access_reference='invented',
            pilot_inventory_sha256=pilot,pilot_acceptance_sha256=acceptance))

    def start(self):
        raw=self.permit()
        return run.start(self.root,self.directory,self.directory,self.profile_path,raw,run.sha(raw),synthetic=True)

    def test_exact_frozen_route_and_prompt_parity(self):
        self.assertEqual(self.routes,design.schedule(self.cases))
        self.assertEqual(len(self.slots),210)
        prep.check_parity(self.slots,self.profiles)
        changed=[dict(self.profiles[0],tokens_sha256='0'*64),*self.profiles[1:]]
        with self.assertRaisesRegex(ValueError,'differ'):
            prep.check_parity(self.slots,changed)

    def test_stage1_permit_rejected_before_intake(self):
        raw=self.permit(schema='g2-stage1-permit-v1')
        with patch.object(run.intake,'load') as intake, self.assertRaisesRegex(ValueError,'scope'):
            run.start(self.root,self.directory,self.directory,self.profile_path,raw,run.sha(raw))
        intake.assert_not_called()

    def test_terminal_requires_raw_state_eos_and_valid_telemetry(self):
        engine=FakeEngine()
        event=next(engine.stream(None,None,'constrained',0))
        attempt=dict(raw=event.text,eos=True,last_token_id=151645,finish_reason='stop',output_tokens=43)
        run.validate_constraint(attempt,engine.final_constraint())
        run.validate_telemetry(engine.metrics()['constraint'],attempt)
        for bad in (dict(attempt,eos=False),dict(attempt,raw=event.text+' '),dict(attempt,last_token_id=1)):
            with self.assertRaises(ValueError):
                run.validate_constraint(bad,engine.final_constraint())
        with self.assertRaises(ValueError):
            run.validate_constraint(attempt,dict(engine.final_constraint(),final_text='[]'))
        for data in ({},dict(engine.metrics()['constraint'],callback_calls=2),
                     dict(engine.metrics()['constraint'],processor_seconds=-1)):
            with self.assertRaises(ValueError):
                run.validate_telemetry(data,attempt)

    def test_metrics_corruption_blocks_before_seal(self):
        for fault in ('missing','route','telemetry'):
            with self.subTest(fault=fault):
                if self.root.exists():
                    self.root=self.directory/fault
                    self.scope['run_directory']=str(self.root.resolve())
                store=self.start()
                class Corrupt(MockDriver):
                    def execute(self,store,wid,deadline):
                        result=super().execute(store,wid,deadline)
                        path=store.root/'workers'/wid/'metrics-00-I0.json'
                        if fault=='missing':
                            path.unlink()
                        else:
                            data=json.loads(path.read_bytes())
                            if fault=='route':
                                data['route_sha256']='0'*64
                            else:
                                del data['telemetry']['constraint']['processor_seconds']
                            write_json(path,data)
                        return result
                result=run.execute_phase(store,'pilot',Corrupt())
                self.assertFalse(result['sealed'])
                self.assertFalse((store.root/'seals/pilot').exists())
                with self.assertRaisesRegex(ValueError,'run blocked'):
                    run.verify(store,'pilot','0'*64)

    def test_pilot_continuation_and_failed_acceptance(self):
        store=self.start()
        driver=MockDriver()
        pilot=run.execute_phase(store,'pilot',driver)
        self.assertEqual((pilot['started'],pilot['not_started']),(25,185))
        pin=pilot['inventory_sha256']
        prior,_=run.verify(store,'pilot',pin)
        with self.assertRaisesRegex(ValueError,'run identity'):
            run.verify(run.Run(store.root),'pilot',pin)
        acceptance=canonical(dict(schema='g2-stage2-pilot-acceptance-v1',pilot_inventory_sha256=pin,
             run_manifest_sha256=digest(store.json('RUN.json')),decision='accept_for_continuation',
             reviewer_reference='invented'))
        raw=self.permit('continue',pin,run.sha(acceptance))
        result=run.continue_run(store,raw,run.sha(raw),pin,acceptance,driver)
        self.assertTrue(result['experiment_complete'])
        state,checked=run.verify(store,'full',result['inventory_sha256'])
        run.check_prefix(state,prior)
        self.assertEqual(checked['started_attempts'],210)
        checkpoint=store.json('CHECKPOINT.json')
        checkpoint['completion']['kind']='operational_abort'
        write_json(store.root/'CHECKPOINT.json',checkpoint)
        with self.assertRaisesRegex(ValueError,'failed run'):
            run.verify(store,'pilot',pin)

    def test_paired_analysis_is_common_eight_only(self):
        def evidence(free):
            rows={}
            for route in self.routes:
                assets=self.cases[route.user_index].canonical_assets
                offset=10 if free and route.condition.name in {'I1','I3'} else 0
                inverse={asset:alias for alias,asset in route.condition.alias_to_asset}
                raw=json.dumps([inverse[a] for a in assets[offset:offset+10]])
                rows[route.route_id]=analysis.Attempt('completed',raw,True,'stop')
            return rows
        free,constrained=evidence(True),evidence(False)
        for route in self.routes:
            if route.user_index!=0 and route.condition.name=='I0' and not route.repeat:
                free[route.route_id]=analysis.Attempt('completed','[]',True,'stop')
        result=comparison.compare(self.routes,free,constrained)
        self.assertEqual(result['stage2']['complete_accepted_quartets'],50)
        self.assertEqual(result['paired']['users'],1)
        self.assertEqual(result['paired']['G_ID'],dict(mean=1.0,ci95=[1.0,1.0]))
        self.assertEqual(result['paired']['G_Pos']['mean'],0)
        free['00-I0']=analysis.Attempt('not_started')
        result=comparison.compare(self.routes,free,constrained)
        self.assertEqual(result['paired']['users'],0)
        self.assertIsNone(result['paired']['G_ID']['mean'])
        self.assertIsNone(result['paired']['G_Pos']['ci95'])
