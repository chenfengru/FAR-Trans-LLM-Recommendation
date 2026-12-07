"""Invented-only full lifecycle; fake engines/processes, no weights or truth."""
import copy
import csv
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from individual.chenfengru.final_llm_v1 import prompt_contract as p
from individual.chenfengru.final_native_v1 import native as base
from individual.chenfengru.final_native_v1.team_api import load_reviewed_team
from . import inputs, runner, storage
from .producer import FakeEngine,MlxEngine,verify_runtime_packages
from types import SimpleNamespace


def invented_sources(team):
    assets=[f'INVENTED-EXEC-ASSET-{i:02}' for i in range(55)]
    users=[f'INVENTED-EXEC-USER-{i:03}' for i in range(220)]
    data={'asset_information.csv':[dict(ISIN=a,timestamp='2021-01-01') for a in assets],
        'close_prices.csv':[dict(ISIN=a,timestamp='2021-01-01',closePrice='1') for a in assets],
        'customer_information.csv':[dict(customerID=u,timestamp='2021-01-01') for u in users],
        'transactions.csv':[dict(transactionID=str(i*10+j),customerID=u,ISIN=assets[j],
            timestamp=f'2021-04-{j+1:02}T00:00:00',transactionType='Buy') for i,u in enumerate(users) for j in range(3)]}
    receipts={name:dict(sha256=p.digest(['invented_source',name]),size_bytes=1,historical_rows=len(rows),
                       rows_discarded_by_date=0,exact_duplicate_transactions=0,negative_id_transactions=0)
              for name,rows in data.items()}
    return data,receipts


def owner_pins(team,data,receipts):
    snap=team.input_bridge.snapshot_inputs(data,cutoff=p.CUTOFF)
    selected=p.outcome_blind_sample(snap['users'],n=200,seed=20261208)
    bundle=team.input_bridge.build_bundle(data,receipts,cutoff=p.CUTOFF,selected_users=selected)
    return dict(bundle_sha256=base.sha(p.canonical(bundle)),manifest_sha256=bundle['manifest_sha256'],
                source_receipts_sha256=p.digest(receipts),cohort_sha256=bundle['manifest']['g0_cohort_sha256'],
                universe_sha256=bundle['manifest']['g0_universe_sha256'],selected_users=selected)


class ExecutorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory=os.environ['FAR_TRANS_REVIEWED_TRACK_A_SOURCE'];cls.team=load_reviewed_team(cls.directory)
        cls.data,cls.receipts=invented_sources(cls.team);cls.external=owner_pins(cls.team,cls.data,cls.receipts)
        cls.context=inputs.reconstruct_invented(cls.data,cls.receipts,external=cls.external,
                            team_directory=cls.directory,renderer=inputs.FakeRenderer())
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)/'run'
    def pilot(self,driver=None):
        return runner.pilot(self.root,self.context,expected_prepared_pin=storage.prepared_pin(self.context),
                            driver=driver or runner.InlineFakeDriver())

    def test_external_reconstruction_and_selection_mismatch_refused(self):
        for field in ['bundle_sha256','manifest_sha256','source_receipts_sha256','cohort_sha256','universe_sha256']:
            ext=copy.deepcopy(self.external);ext[field]='0'*64
            with self.assertRaises(ValueError):
                inputs.reconstruct_invented(self.data,self.receipts,external=ext,
                    team_directory=self.directory,renderer=inputs.FakeRenderer())
        self.assertEqual(self.context.trust.selected_users,tuple(self.external['selected_users']))

    def test_real_and_model_gates_refuse_before_discovery_or_import(self):
        with patch.object(Path,'read_bytes',side_effect=AssertionError('unexpected I/O')):
            with self.assertRaises(inputs.AuthorizationBlocked):inputs.prepare_real_sources('/not-approved')
            with self.assertRaises(inputs.AuthorizationBlocked):MlxEngine('/not-approved')
            engine=object.__new__(MlxEngine)
            with self.assertRaises(inputs.AuthorizationBlocked):engine.load()

    def test_pinned_runtime_package_check_without_model_loading(self):
        expected=json.loads(base.CONFIG_BYTES)['packages']
        self.assertEqual(verify_runtime_packages(),expected)
        with patch('importlib.metadata.version',return_value='wrong'),self.assertRaises(ValueError):
            verify_runtime_packages()

    def test_pinned_four_file_reader_and_external_hashes(self):
        directory=Path(self.temp.name)/'csv';directory.mkdir();paths={}
        for name,rows in self.data.items():
            path=directory/name;paths[name]=path
            with path.open('w',newline='') as f:
                writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
        pins={name:base.sha(path.read_bytes()) for name,path in paths.items()}
        data,receipts=self.team.input_bridge.read_sources(paths,cutoff=p.CUTOFF,expected_sha256=pins)
        external=owner_pins(self.team,data,receipts)
        context=inputs.reconstruct_invented_files(paths,source_byte_pins=pins,external=external,
                        team_directory=self.directory,renderer=inputs.FakeRenderer())
        self.assertEqual(len(context.trust.selected_users),200)
        pins['transactions.csv']='0'*64
        with self.assertRaises(ValueError):
            inputs.reconstruct_invented_files(paths,source_byte_pins=pins,external=external,
                        team_directory=self.directory,renderer=inputs.FakeRenderer())

    def test_actual_offline_tokenizers_independently_match_without_model(self):
        from individual.chenfengru.final_llm_v1.synthetic_stress import DEFAULT_MODEL
        bundle=base.strict_json(self.context.bundle_bytes)
        a=inputs.OfflineTokenizerRenderer(DEFAULT_MODEL);b=inputs.OfflineTokenizerRenderer(DEFAULT_MODEL)
        first=inputs.profiles(bundle['records'][:1],a);second=inputs.profiles(bundle['records'][:1],b)
        self.assertEqual(first,second);self.assertLessEqual(first[0]['input_tokens'],8192)

    def test_worker_independently_rejects_rendered_token_drift_before_generation(self):
        class BadRenderer(FakeEngine):
            def render(self,prepared):return [999]
        d=runner.InlineFakeDriver(engine_factory=BadRenderer);result=self.pilot(d)
        self.assertEqual(result['status'],'operational_abort');self.assertEqual(result['started'],0)
        self.assertEqual(d.calls,['batch-000'])

    def test_pilot_continuation_complete_400_no_duplicate_first40_and_seals(self):
        d=runner.InlineFakeDriver({'0':'invalid'})
        pilot=self.pilot(d);self.assertEqual(pilot['status'],'pilot_boundary')
        self.assertEqual(pilot['started'],40);self.assertEqual(pilot['not_started'],360)
        before=storage.read(self.root/'seals/pilot/ledger.json')
        final=runner.continue_pilot(self.root,expected_pilot_inventory_sha256=pilot['inventory_sha256'],driver=d)
        self.assertEqual(final['status'],'completed');self.assertEqual(final['started'],400)
        self.assertEqual(d.calls,[f'batch-{i:03}' for i in range(10)])
        self.assertEqual(storage.read(self.root/'seals/pilot/ledger.json'),before)
        accepted=json.loads(storage.read(self.root/'seals/full/acceptance.json'))
        self.assertEqual(len(accepted['outcomes']),400)
        self.assertEqual(sum(o['accepted'] for o in accepted['outcomes']),399)
        self.assertEqual(accepted['operational_failures'],0)  # Ordinary invalid free-form did not stop.
        self.assertEqual(len({o['attempt_id'] for o in accepted['outcomes']}),400)
        csv=storage.read(self.root/'seals/full/predictions.csv').decode()
        self.assertEqual(csv.splitlines()[0],'method,user_id,rank,ISIN');self.assertEqual(len(csv.splitlines())-1,3990)
        with self.assertRaises(ValueError):runner.continue_pilot(self.root,expected_pilot_inventory_sha256=pilot['inventory_sha256'],driver=d)

    def test_partial_generation_failure_preserved_and_global_stop(self):
        d=runner.InlineFakeDriver({'3':'generation_error'});r=self.pilot(d)
        self.assertEqual(r['status'],'operational_abort');self.assertEqual(r['started'],4)
        ledger=json.loads(storage.read(self.root/'seals/pilot/ledger.json'))
        self.assertEqual(ledger['attempts'][3]['raw_text'],'["C01"')
        self.assertEqual(ledger['attempts'][3]['status'],'generation_error')
        self.assertEqual(d.calls,['batch-000'])
        with self.assertRaises(ValueError):runner.continue_pilot(self.root,expected_pilot_inventory_sha256=r['inventory_sha256'],driver=d)

    def test_producer_rejects_zero_generated_count_before_next_call(self):
        class BadCount(FakeEngine):
            def stream(self,prepared,ids,arm,index):
                raw=json.dumps(list(dict(prepared.alias_to_asset))[:10],separators=(',',':'))
                yield SimpleNamespace(text=raw,token=151645,generation_tokens=0,finish_reason='stop')
        d=runner.InlineFakeDriver(engine_factory=BadCount);r=self.pilot(d)
        self.assertEqual(r['status'],'operational_abort');self.assertEqual(r['started'],1)
        ledger=json.loads(storage.read(self.root/'seals/pilot/ledger.json'))
        self.assertEqual(ledger['attempts'][0]['output_tokens'],0)
        self.assertEqual(ledger['attempts'][0]['status'],'generation_error')

    def test_parent_budget_overrun_stops_even_after_normal_child_exit(self):
        class Overrun(runner.InlineFakeDriver):
            def execute(self,*args):
                result=super().execute(*args);result['worker_seconds']=6001.0;return result
        d=Overrun();r=self.pilot(d)
        self.assertEqual(r['status'],'operational_abort');self.assertEqual(d.calls,['batch-000'])

    def test_continuation_failure_keeps_pilot_and_stops_all_later_batches(self):
        pilot=self.pilot();before=storage.read(self.root/'seals/pilot/ledger.json')
        d=runner.InlineFakeDriver({'40':'generation_error'})
        result=runner.continue_pilot(self.root,expected_pilot_inventory_sha256=pilot['inventory_sha256'],driver=d)
        self.assertEqual(result['status'],'operational_abort');self.assertEqual(result['started'],41)
        self.assertEqual(result['not_started'],359);self.assertEqual(d.calls,['batch-001'])
        self.assertEqual(storage.read(self.root/'seals/pilot/ledger.json'),before)

    def test_load_failure_has_complete_not_started_accounting(self):
        d=runner.InlineFakeDriver({'load':True});r=self.pilot(d)
        self.assertEqual(r['status'],'operational_abort');self.assertEqual(r['started'],0)
        self.assertEqual(r['not_started'],400)

    def test_atomic_prestart_failure_prevents_worker_call(self):
        d=runner.InlineFakeDriver();original=storage.Store.event
        def fail(store,ledger,kind,*args):
            if kind=='worker_start':raise OSError('invented disk failure')
            return original(store,ledger,kind,*args)
        with patch.object(storage.Store,'event',fail),self.assertRaises(OSError):self.pilot(d)
        self.assertEqual(d.calls,[]);self.assertTrue((self.root/'FAILURE.json').is_file())

    def test_no_overwrite_no_stale_lock_recovery(self):
        self.pilot()
        with self.assertRaises(FileExistsError):self.pilot()
        store=storage.Store(self.root);(self.root/'OPERATOR.lock').write_text('prior uncertain owner')
        with self.assertRaises(FileExistsError):
            with runner.operator_lock(store):pass

    def test_seal_tamper_and_checkpoint_budget_tamper_refuse_continuation(self):
        r=self.pilot();file=self.root/'BUDGET.json';file.write_text('{}')
        with self.assertRaises(ValueError):runner.continue_pilot(self.root,expected_pilot_inventory_sha256=r['inventory_sha256'],driver=runner.InlineFakeDriver())
        store=storage.Store(self.root);(self.root/'seals/pilot/predictions.csv').write_text('tampered')
        with self.assertRaises(ValueError):store.verify_seal('pilot',r['inventory_sha256'])

    def test_os_process_native_producer_normal_pilot(self):
        d=runner.ProcessFakeDriver();r=self.pilot(d)
        self.assertEqual(r['status'],'pilot_boundary');self.assertEqual(d.calls,['batch-000'])
        supervision=json.loads(storage.read(self.root/'workers/batch-000/supervision.json'))
        self.assertTrue(supervision['termination_confirmed']);self.assertEqual(supervision['exitcode'],0)

    def test_os_process_timeout_and_confirmed_termination(self):
        d=runner.ProcessFakeDriver({'0':'sleep'},fake_deadline=.4);r=self.pilot(d)
        self.assertEqual(r['status'],'operational_abort');self.assertEqual(d.calls,['batch-000'])
        supervision=json.loads(storage.read(self.root/'workers/batch-000/supervision.json'))
        self.assertTrue(supervision['timed_out']);self.assertTrue(supervision['termination_confirmed'])

    def test_os_process_abnormal_exit_has_failure_receipt(self):
        d=runner.ProcessFakeDriver({'0':'abnormal'});r=self.pilot(d)
        self.assertEqual(r['status'],'operational_abort')
        ledger=json.loads(storage.read(self.root/'seals/pilot/ledger.json'))
        self.assertEqual(ledger['attempts'][0]['status'],'abnormal_exit')

    def test_startup_error_is_sealed_without_fallback(self):
        def broken(*a,**k):raise OSError('invented Popen failure')
        d=runner.ProcessFakeDriver(preflight=broken);r=self.pilot(d)
        self.assertEqual(r['started'],0);self.assertEqual(r['not_started'],400)
        self.assertEqual(d.calls,['batch-000'])

    def test_kill_escalation_is_confirmed_before_failure_sealing(self):
        class Child:
            returncode=None
            def poll(self):return self.returncode
            def wait(self,timeout):
                if self.returncode is None:raise subprocess.TimeoutExpired('invented-child',timeout)
                return self.returncode
            def terminate(self):pass
            def kill(self):self.returncode=-9
        d=runner.ProcessFakeDriver(popen=lambda *a,**k:Child());result=self.pilot(d)
        self.assertEqual(result['status'],'operational_abort')
        evidence=json.loads(storage.read(self.root/'workers/batch-000/supervision.json'))
        self.assertEqual(evidence['termination_actions'],['terminate','kill'])
        self.assertTrue(evidence['termination_confirmed'])

    def test_unconfirmed_termination_blocks_sealing_and_replacement(self):
        class Unconfirmed:
            def __init__(self):self.calls=[]
            def execute(self,store,wid,deadline):
                self.calls.append(wid)
                return dict(termination_confirmed=False,exitcode=None,reason='invented unconfirmed',timed_out=True,
                            worker_seconds=1.0,cleanup_seconds=0.0)
        d=Unconfirmed();r=self.pilot(d)
        self.assertEqual(r['status'],'blocked_termination_unconfirmed');self.assertFalse(r['sealed'])
        self.assertEqual(d.calls,['batch-000']);self.assertFalse((self.root/'seals/pilot').exists())

    def test_cleanup_error_does_not_mask_primary_generation_error(self):
        class PrimaryErrorEngine(FakeEngine):
            def stream(self,*args):
                class Broken:
                    def __iter__(self):return self
                    def __next__(self):raise RuntimeError('primary generation')
                    def close(self):raise ValueError('secondary cleanup')
                return Broken()
        r=self.pilot(runner.InlineFakeDriver(engine_factory=PrimaryErrorEngine))
        ledger=json.loads(storage.read(self.root/'seals/pilot/ledger.json'))
        self.assertEqual(ledger['attempts'][0]['failure_reason'],'RuntimeError')


if __name__=='__main__':unittest.main()
