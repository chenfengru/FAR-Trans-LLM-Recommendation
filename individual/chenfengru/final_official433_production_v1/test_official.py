"""Invented Official433 input and worker tests. No model or label access."""
from collections import Counter
import copy
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

from individual.chenfengru.final_executor_v1.storage import write_json
from individual.chenfengru.final_july_production_v1 import prompt as july
from individual.chenfengru.final_llm_v1 import prompt_contract as v1
from individual.chenfengru.final_llm_v1.test_prompt_contract import fixture, seal
from . import execution as run, intake, preparation as prep, prompt


class FakeEngine:
    template_sha256=prep.CONFIG['chat_template_sha256']

    def __init__(self, fault=None):
        self.fault=fault

    def load(self):
        pass

    def render(self, prepared):
        return list(bytes.fromhex(prepared.prompt_sha256))

    def stream(self, prepared, ids, arm, index):
        assert arm=='constrained'
        if self.fault=='operational' and index==1:
            raise RuntimeError('invented interruption')
        self.raw=json.dumps([f'C{i:02d}' for i in range(1,11)],separators=(',',':'))
        if self.fault=='invalid' and index==1:
            self.raw='[]'
        yield SimpleNamespace(text=self.raw,token=151645,generation_tokens=43,finish_reason='stop')

    def final_constraint(self):
        return dict(policy=prep.STRATEGY['constraint_policy'],final_phase='done',
                    final_text=self.raw,eos_enforced=True)

    def synchronize(self):
        pass

    def metrics(self):
        return dict(mock=True,constraint=dict(policy=prep.STRATEGY['constraint_policy'],callback_calls=44,
            processor_seconds=0.0,masked_argmax_interventions=2,forced_steps=4,
            terminal_eos_is_constraint_enforced=True))


class MockDriver:
    def __init__(self,fault=None):
        self.fault=fault
        self.workers=[]

    def execute(self,store,wid,deadline):
        self.workers.append(wid)
        _,routes,slots,profiles=store.reconstruct()
        directory=store.root/'workers'/wid
        write_json(directory/'request.json',dict(worker=wid,backend=run.Driver.backend,faults={},
                   root=str(store.root.resolve()),run_sha256=run.sha((store.root/'RUN.json').read_bytes())))
        (directory/'CLAIM.json').write_bytes(b'123')
        response=run.produce(store,wid,store.json('CHECKPOINT.json'),routes,slots,profiles,FakeEngine(self.fault))
        write_json(directory/'response.json',response)
        result=dict(exitcode=0 if response['status']=='completed' else 1,termination_confirmed=True,
                    timed_out=False,reason=None,worker_seconds=601.0 if self.fault=='deadline' else 1.0,
                    cleanup_seconds=0.0,known_pid=123)
        write_json(directory/'supervision.json',result)
        if self.fault=='metrics':
            (directory/'metrics-route-000.json').write_bytes(b'corrupt')
        return result


class OfficialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        payload=fixture()['payload']
        for row in payload['features']:
            if row['latest_buy_day']:
                row['buy_age_days']=(v1.as_day(prompt.CUTOFF)-v1.as_day(row['latest_buy_day'])).days
        cls.records=[seal(dict(copy.deepcopy(payload),user_id=f'INVENTED-OFFICIAL-{i:03d}')) for i in range(433)]
        cls.prompts,cls.slots=prep.plan([prompt.prepare_prompt(record) for record in cls.records])
        cls.profiles=[prep.profile(p,s,FakeEngine())[0] for p,s in zip(cls.prompts,cls.slots)]

    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory=Path(tmp.name)
        self.root=self.directory/'run'
        self.addCleanup(lambda: [p.chmod(0o700) for p in self.directory.rglob('*') if p.is_dir()])
        self.profile_path=self.directory/'profiles'
        write_json(self.profile_path,prep.envelope(self.slots,self.profiles))
        self.scope=dict(run_directory=str(self.root.resolve()),source_sha256=prep.source_digest(),
            input_sha256=intake.PINS['archive'],plan_sha256=v1.digest(self.slots),
            config_sha256=prep.CONFIG_SHA256,profiles_sha256=run.sha(self.profile_path.read_bytes()),
            strategy=prep.STRATEGY)

    def permit(self,schema='official433-one-use-permit-v1'):
        return v1.canonical(dict(schema=schema,scope=self.scope,owner_reference='invented',
                                 review_reference='invented',input_access_reference='invented'))

    def start(self):
        raw=self.permit()
        return run.start(self.root,self.directory/intake.ARCHIVE,self.profile_path,raw,run.sha(raw),synthetic=True)

    def test_schedule_context_and_prompt_parity(self):
        self.assertEqual(list(Counter(s['worker_id'] for s in self.slots).values()),[20]*21+[13])
        record=self.records[0]
        payload=copy.deepcopy(record['payload'])
        for row in payload['features']:
            if row['latest_buy_day']:
                row['buy_age_days']=(v1.as_day(july.CUTOFF)-v1.as_day(row['latest_buy_day'])).days
        original=july.prepare_prompt(seal(payload))
        new=self.prompts[0]
        self.assertEqual((new.alias_to_asset,new.display_assets,new.system_message),
                         (original.alias_to_asset,original.display_assets,original.system_message))
        normalized=json.loads(new.user_message)
        normalized['cutoff_exclusive']=july.CUTOFF
        for row in normalized['candidate_rows']:
            if row['buy_age_days'] is not None:
                row['buy_age_days']-=62
        self.assertEqual(normalized,json.loads(original.user_message))
        body=new.user_message
        self.assertNotIn(new.user_id,body)
        self.assertTrue(all(a not in body for a in new.canonical_assets))
        for excluded in ('reference_only','cpu_rank','score'):
            self.assertNotIn(excluded,body)
        with patch.object(FakeEngine,'render',return_value=[1]*7937), self.assertRaisesRegex(ValueError,'context'):
            prep.profile(new,self.slots[0],FakeEngine())

    def test_september_boundary(self):
        payload=copy.deepcopy(self.records[0]['payload'])
        event=payload['candidate_buy_sequence'][-1]
        event['timestamp']='2021-08-31T23:59:59.999999'
        row=next(f for f in payload['features'] if f['asset_id']==event['asset_id'])
        row.update(latest_buy_day='2021-08-31',buy_age_days=1)
        prompt.prepare_prompt(seal(payload))
        event['timestamp']='2021-09-01T00:00:00.000000'
        with self.assertRaisesRegex(ValueError,'future event'):
            prompt.prepare_prompt(seal(payload))

    def test_archive_roster_seals_and_candidate_mismatch(self):
        users=[r['payload']['user_id'] for r in self.records]
        pool=list(self.prompts[0].canonical_assets)
        pools=v1.digest([p.canonical_assets for p in self.prompts])
        eligible=pool+[f'OTHER-{i}' for i in range(735)]
        def archive(records, roster):
            roster_bytes=('\n'.join(roster)+'\n').encode()
            manifest=dict(alias_status='not_assigned',candidate_rule='g0-g1-recent-buy50-original-asset-v1',
                cutoff=prompt.CUTOFF,eligible_assets=eligible,feature_version='buy-count-last-day-age-distinct-buyers-v1',
                full_warm_user_count=1000,g0_cohort_sha256='invented',g0_universe_sha256='invented',
                implementation_sha256=intake.BRIDGE,official_protocol_sha256=intake.PINS['protocol'],
                official_users_sha256=run.sha(roster_bytes),records_sha256=v1.digest(records),
                schema='official433-history-inputs-v1',selected_users=users,
                selection_status='exact_official_users_file_order_no_sampling',
                sequence_view='all-pre-cutoff-candidate-buys-timestamp-asset-id-tie-v1',
                source_receipts={},status='proposal_not_prompt_ready')
            pin=v1.digest(manifest)
            inputs=v1.canonical(dict(manifest=manifest,manifest_sha256=pin,records=records))
            receipt=dict(schema='official433-input-only-receipt-v1',users=433,eligible_assets=785,
                candidates_per_user=50,feature_rows=21650,cutoff=prompt.CUTOFF,
                input_sha256=run.sha(inputs),manifest_sha256=pin,users_sha256=run.sha(roster_bytes),
                bridge_source_sha256=intake.BRIDGE,ordered_pools_sha256=pools,
                contains_cpu_rankings=False,contains_cpu_features=False,truth_parsed=False)
            files={'users.txt':roster_bytes,'inputs.json':inputs,'INPUT-RECEIPT.json':v1.canonical(receipt),'HANDOFF.txt':b'fixture'}
            inv=v1.canonical({n:dict(bytes=len(b),sha256=run.sha(b)) for n,b in files.items()})
            stream=io.BytesIO()
            with zipfile.ZipFile(stream,'w',zipfile.ZIP_DEFLATED) as z:
                for n,b in dict(files,**{'INVENTORY.json':inv}).items():
                    z.writestr(n,b)
            raw=stream.getvalue()
            pins=dict(intake.PINS,archive=run.sha(raw),inputs=run.sha(inputs),users=run.sha(roster_bytes),
                      manifest=pin,inventory=run.sha(inv))
            with patch.object(intake,'PINS',pins),patch.object(intake,'ARCHIVE_BYTES',len(raw)),patch.object(intake,'CPU_POOLS',pools):
                with self.assertRaisesRegex(ValueError,'archive byte pin'):
                    intake.archive_members(raw[:-1]+bytes([raw[-1]^1]))
                return intake.validate(intake.archive_members(raw))
        self.assertEqual(len(archive(self.records,users)),433)
        with self.assertRaisesRegex(ValueError,'roster'):
            archive(self.records,users[::-1])
        with self.assertRaisesRegex(ValueError,'roster'):
            archive(self.records,users[:-1]+[users[0]])
        with self.assertRaisesRegex(ValueError,'record hash'):
            archive([dict(self.records[0],sha256='0'*64),*self.records[1:]],users)
        with self.assertRaisesRegex(ValueError,'duplicate assets'):
            payload=copy.deepcopy(self.records[0]['payload'])
            payload['ordered_candidates'][1]=payload['ordered_candidates'][0]
            archive([seal(payload),*self.records[1:]],users)

    def test_permit_and_full_lifecycle(self):
        raw=self.permit('july-production-authorization-v1')
        with patch.object(intake,'load') as reader,self.assertRaisesRegex(ValueError,'permit scope'):
            run.start(self.root,self.directory/intake.ARCHIVE,self.profile_path,raw,run.sha(raw))
        reader.assert_not_called()
        with patch.object(intake,'load',return_value=self.prompts):
            store=self.start()
            with self.assertRaises(FileExistsError):
                self.start()
            driver=MockDriver()
            result=run.execute_full(store,driver)
            self.assertTrue(result['experiment_complete'])
            self.assertEqual(len(driver.workers),22)
            state,checked=run.verify(store,result['inventory_sha256'])
            self.assertEqual(checked['started_attempts'],433)
            self.assertEqual(len(store.json('seals/full/rankings.json')),433)
            self.assertEqual(state['completion']['kind'],'completed')
            with self.assertRaisesRegex(ValueError,'run identity'):
                run.verify(run.Run(store.root),result['inventory_sha256'])

    def test_failure_retains_prefix_and_blocks_acceptance(self):
        with patch.object(intake,'load',return_value=self.prompts):
            for fault in ('operational','invalid','metrics','deadline'):
                with self.subTest(fault=fault):
                    self.root=self.directory/fault
                    self.scope['run_directory']=str(self.root.resolve())
                    store=self.start()
                    driver=MockDriver(fault)
                    result=run.execute_full(store,driver)
                    self.assertFalse(result.get('experiment_complete',False))
                    self.assertEqual(driver.workers,['batch-000'])
                    self.assertFalse((store.root/'seals/full/rankings.json').exists())
                    self.assertEqual(store.json('CHECKPOINT.json')['attempts'][0]['status'],'completed')
                    with self.assertRaisesRegex(ValueError,'failed run|run blocked'):
                        run.verify(store,result.get('inventory_sha256','0'*64))

    def test_cumulative_deadline(self):
        budget=dict(worker_count=10,worker_seconds=5999.5)
        with self.assertRaisesRegex(ValueError,'deadline'):
            run.account_worker(budget,dict(worker_seconds=1.0,cleanup_seconds=0.0,timed_out=False))
