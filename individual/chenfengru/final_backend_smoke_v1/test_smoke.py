"""Invented-only tests. No MLX load, generation or real-source access."""
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch,Mock

from . import smoke as s
from individual.chenfengru.final_executor_v1 import inputs,producer,runner,storage


def permit():
    raw=s.p.canonical(dict(schema='owner-fixed-invented-two-call-authorization-v1',
        spec_sha256=s.p.digest(s.specification()),owner_authorization_reference='INVENTED-TEST-NOT-CONSENT',
        independent_review_reference='INVENTED-TEST-NOT-REVIEW'))
    return s.Permit(raw,s.base.sha(raw))


class SmokeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)/'run'
    def store(self):
        q=permit();store=s.SmokeStore.create(self.root,inputs.FakeRenderer(),q)
        storage.write_json(self.root/'AUTHORIZATION-PIN.json',dict(sha256=q.independent_approval_sha256))
        return store
    def run_fake(self,faults=None):
        store=self.store();result=runner.InlineFakeDriver(faults).execute(store,'batch-000',600)
        gate=s.finish(store,result)
        return store,gate
    def test_exact_frozen_fixture(self):
        r=s.fixed_record();q=s.p.prepare_prompt(r)
        self.assertEqual((Path(s.__file__).parent/'specification.json').read_bytes(),s.p.canonical(s.specification()))
        self.assertEqual(r['sha256'],s.FIXTURE_SHA);self.assertEqual(q.prompt_sha256,s.PROMPT_SHA)
        self.assertEqual(len(r['payload']['candidate_buy_sequence']),20)
        self.assertEqual(len(set(e['asset_id'] for e in r['payload']['candidate_buy_sequence'])),4)
    def test_permit_hash_and_scope(self):
        q=permit();q.verify()
        with self.assertRaises(ValueError):s.Permit(q.approval_bytes,'0'*64).verify()
        a=json.loads(q.approval_bytes);a['spec_sha256']='0'*64;raw=s.p.canonical(a)
        with self.assertRaises(ValueError):s.Permit(raw,s.base.sha(raw)).verify()
    def test_production_guards_unchanged(self):
        with self.assertRaises(inputs.AuthorizationBlocked):producer.MlxEngine('ignored')
        with self.assertRaises(inputs.AuthorizationBlocked):inputs.prepare_real_sources('ignored')
        ctx=s.context(inputs.FakeRenderer())
        with self.assertRaisesRegex(ValueError,'200-user'):
            storage.Store.create(self.root,ctx,expected_prepared_pin=storage.prepared_pin(ctx),run_id='INVENTED-X')
    def test_no_user_file_or_model_cli(self):
        for args in [[],['--csv','x'],['--model','x'],['--fixture','x']]:
            with self.assertRaises(SystemExit):s.main(args)
        self.assertFalse(self.root.exists())
    def test_fixed_order_and_cap_before_stream(self):
        engine=s.SmokeEngine(permit(),self.root);q=s.p.prepare_prompt(s.fixed_record())
        with patch.object(producer.MlxEngine,'stream',return_value=iter(())) as call:
            with self.assertRaises(ValueError):engine.stream(q,[], 'constrained',0)
            engine.stream(q,[],'free',0);engine.stream(q,[],'constrained',1)
            with self.assertRaises(ValueError):engine.stream(q,[],'free',2)
            self.assertEqual(call.call_count,2)
    def test_fake_two_slots_sealed_not_actual_gate(self):
        store,gate=self.run_fake();self.assertFalse(gate)
        ledger=store.load();self.assertEqual([a['status'] for a in ledger['attempts']],['completed']*2)
        self.assertEqual([a['eos_kind'] for a in ledger['attempts']],['free_form_observed','constraint_enforced'])
        pin=s.base.sha(storage.read(self.root/'seal/INVENTORY.json'));s.verify_inventory(self.root,pin)
        self.assertNotIn('OPERATOR.lock',json.loads(storage.read(self.root/'seal/INVENTORY.json')))
        storage.atomic(self.root/'seal/ledger.json',b'changed')
        with self.assertRaises(ValueError):s.verify_inventory(self.root,pin)
    def test_invalid_free_retained_no_retry(self):
        store,gate=self.run_fake({'0':'invalid'});a=store.load()['attempts']
        self.assertEqual([x['status'] for x in a],['completed']*2)
        self.assertEqual([x['raw_valid'] for x in a],[False,True]);self.assertEqual(len(a),2)
        self.assertTrue(all(not x['retry_used'] and not x['repair_used'] and not x['fallback_used'] for x in a))
    def test_partial_exception_stops_second_slot(self):
        store,_=self.run_fake({'0':'generation_error'});a=store.load()['attempts']
        self.assertEqual([x['status'] for x in a],['generation_error','not_started'])
        self.assertEqual(a[0]['raw_text'],'["C01"')
        self.assertEqual(store.load()['completion']['kind'],'operational_abort')
    def test_load_exception_zero_attempts(self):
        store,_=self.run_fake({'load':True})
        self.assertEqual([a['status'] for a in store.load()['attempts']],['not_started']*2)
        self.assertEqual(store.load()['completion']['kind'],'operational_abort')
    def test_binding_error_stops_before_generation(self):
        store=self.store();engine=producer.FakeEngine();engine.template_sha256='0'*64
        result=runner.InlineFakeDriver(engine_factory=lambda:engine).execute(store,'batch-000',600)
        self.assertFalse(s.finish(store,result))
        self.assertTrue(all(a['status']=='not_started' for a in store.load()['attempts']))
    def test_unconfirmed_no_seal(self):
        store=self.store();self.assertFalse(s.finish(store,dict(termination_confirmed=False)))
        self.assertTrue((self.root/'BLOCKED.json').is_file());self.assertFalse((self.root/'seal').exists())
    def test_initial_receipt_before_parent_environment_failure(self):
        def fail():raise RuntimeError('invented tokenizer discovery failure')
        with self.assertRaises(RuntimeError):s.SmokeStore.create(self.root,fail,permit())
        self.assertTrue((self.root/'INITIAL.json').is_file());self.assertTrue((self.root/'FAILURE.json').is_file())
        self.assertFalse((self.root/'workers').exists())
    def test_no_overwrite(self):
        self.store()
        with self.assertRaises(FileExistsError):s.SmokeStore.create(self.root,inputs.FakeRenderer(),permit())
    def test_process_driver_explicit_scope(self):
        store=self.store();child=Mock();child.returncode=0;child.pid=12345;child.poll.return_value=0
        factory=Mock(return_value=child);d=s.Driver(popen=factory)
        result=d.execute(store,'batch-000',600)
        self.assertTrue(result['termination_confirmed'])
        self.assertEqual(factory.call_args.args[0][3],s.Driver.worker_module)
        request=json.loads(storage.read(self.root/'workers/batch-000/request.json'))
        self.assertEqual(request['backend'],s.Driver.backend)
    def test_unexpected_and_symlink_artifacts_refuse_seal_inventory(self):
        for symlink in [False,True]:
            with self.subTest(symlink=symlink):
                self.root=Path(self.tmp.name)/('symlink' if symlink else 'extra');store=self.store()
                f=self.root/'workers/batch-000/unapproved'
                if symlink:f.symlink_to(self.root/'INITIAL.json')
                else:f.write_bytes(b'INVENTED')
                result=runner.InlineFakeDriver().execute(store,'batch-000',600)
                with self.assertRaises(ValueError):s.finish(store,result)
                self.assertFalse((self.root/'seal/INVENTORY.json').exists())
    def test_eos_inclusive_count_contradiction_stops(self):
        class Contradiction(producer.FakeEngine):
            def stream(self,*args):
                for e in super().stream(*args):e.generation_tokens=0;yield e
        store=self.store();result=runner.InlineFakeDriver(engine_factory=Contradiction).execute(store,'batch-000',600)
        self.assertFalse(s.finish(store,result))
        self.assertEqual([a['status'] for a in store.load()['attempts']],['generation_error','not_started'])

    def test_actual_offline_parent_worker_tokenizers_no_model(self):
        from individual.chenfengru.final_llm_v1.synthetic_stress import DEFAULT_MODEL
        parent=inputs.OfflineTokenizerRenderer(DEFAULT_MODEL)
        worker=inputs.OfflineTokenizerRenderer(DEFAULT_MODEL)
        store=s.SmokeStore.create(self.root,parent,permit())
        engine=s.SmokeEngine(permit(),self.root);engine.tokenizer=worker.tokenizer
        engine.template_sha256=worker.template_sha256
        q=s.p.prepare_prompt(s.fixed_record());actual=engine.render(q)
        self.assertEqual(parent.render(q),actual);self.assertEqual(len(actual),2609)
        _,profiles,_=s.base.materials(store.context()[0])
        binding=json.loads(storage.read(self.root/'workers/batch-000/bindings.json'))
        self.assertEqual(binding['rendered_token_ids_sha256'],profiles[q.user_id]['rendered_token_ids_sha256'])
    def test_scoped_supervisor_timeout_confirms_termination(self):
        import subprocess
        class Child:
            pid=12345;returncode=None
            def poll(self):return self.returncode
            def wait(self,timeout):
                if self.returncode is None:raise subprocess.TimeoutExpired('invented',timeout)
                return self.returncode
            def terminate(self):self.returncode=-15
            def kill(self):raise AssertionError('not needed')
        store=self.store();result=s.Driver(popen=lambda *a,**k:Child()).execute(store,'batch-000',600)
        self.assertTrue(result['timed_out']);self.assertTrue(result['termination_confirmed'])
        self.assertEqual(result['termination_actions'],['terminate']);self.assertFalse(s.finish(store,result))
        self.assertEqual(store.load()['completion']['kind'],'operational_abort')
    def test_worker_rejects_fake_backend_before_engine(self):
        store=self.store();path=self.root/'workers/batch-000/request.json'
        storage.write_json(path,dict(root=str(self.root),backend='fake',worker='batch-000',faults={}))
        with patch.object(s,'SmokeEngine') as engine:
            with self.assertRaises(ValueError):s.worker(path)
            engine.assert_not_called()
    def test_frozen_source_and_installed_native_count_semantics(self):
        import importlib.metadata
        from individual.chenfengru.final_llm_constrained_v1.runner import verify_runtime
        verify_runtime();producer.verify_runtime_packages()
        path=Path(importlib.metadata.distribution('mlx-lm').locate_file('mlx_lm/generate.py'))
        source=path.read_text()
        self.assertIn('generation_tokens=n + 1',source)
        self.assertEqual(s.base.CONFIG_SHA256,'974c29baad1258a4b7f34a885e928baf628f1cfaac9bf6f31e0e107630edd304')

    def test_late_failure_marker_overrides_historical_seal(self):
        store,_=self.run_fake();pin=s.base.sha(storage.read(self.root/'seal/INVENTORY.json'))
        storage.write_json(self.root/'FAILURE.json',dict(reason='INVENTED-late-persistence-failure'))
        with self.assertRaisesRegex(ValueError,'overrides historical seal'):s.verify_inventory(self.root,pin)


if __name__=='__main__':unittest.main()
