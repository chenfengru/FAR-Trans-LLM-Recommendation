"""Targeted lifecycle tests. Inputs, authorizations and workers are invented."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from individual.chenfengru.final_executor_v1 import inputs, producer as frozen_producer
from individual.chenfengru.final_executor_v1.storage import read, write_json
from individual.chenfengru.final_llm_v1 import prompt_contract as p
from individual.chenfengru.final_llm_v1.test_prompt_contract import fixture, seal
from . import cli, intake, native, store as storage
from .phase import execute_phase
from .producer import produce


class FakeDriver:
    def __init__(self, *, faults=None, unconfirmed=False, drift=False):
        self.batches = []
        self.faults = faults
        self.unconfirmed = unconfirmed
        self.drift = drift

    def execute(self, store, wid, deadline):
        self.batches.append(wid)
        state = dict(termination_confirmed=not self.unconfirmed, exitcode=0, timed_out=False,
                     reason=None, worker_seconds=1.0, cleanup_seconds=0.0)
        if self.unconfirmed:
            return dict(state, exitcode=None, reason='invented_ambiguous_start')
        engine = frozen_producer.FakeEngine(self.faults)
        if self.drift:
            engine.render = lambda _: [999]
        try:
            response = produce(store, wid, engine)
        except Exception as exc:
            state.update(exitcode=1, reason=type(exc).__name__)
            response = {'status':'error'}
        write_json(store.root/'workers'/wid/'response.json',response)
        return state


class ActualEvidenceDriver(FakeDriver):
    """Invented generation with production-shaped worker receipts."""
    actual = True

    def __init__(self, *, faults=None, missing_runtime=False, binding_drift=False,
                 missing_response=False):
        super().__init__(faults=faults)
        self.missing_runtime = missing_runtime
        self.binding_drift = binding_drift
        self.missing_response = missing_response

    def execute(self, store, wid, deadline):
        with patch.object(frozen_producer.FakeEngine, 'kind', 'actual_mlx_native'):
            result = super().execute(store, wid, deadline)
        directory = store.root/'workers'/wid
        if not self.missing_runtime:
            cfg = json.loads(native.CONFIG_BYTES)
            write_json(directory/'runtime.json', dict(
                packages=cfg['packages'], config_sha256=native.CONFIG_SHA256,
                model_revision=cfg['resolved_revision'], eos_token_ids=cfg['eos_token_ids'],
                adapter_source_sha256=store.context()[1]['adapter_source_sha256']))
        if self.binding_drift:
            binding = directory/'binding.json'
            evidence = native.strict_json(read(binding))
            evidence['bindings'][0]['input_tokens'] += 1
            write_json(binding, evidence)
        response = directory/'response.json'
        if self.missing_response:
            response.unlink()
        elif result['exitcode'] == 0:
            evidence = native.strict_json(read(response))
            evidence['simulated'] = False
            write_json(response, evidence)
        return result


class MayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        warm=[f'INVENTED-MAY-{i:03d}' for i in range(201)]
        users=p.outcome_blind_sample(warm,n=200,seed=20261208)
        template=fixture()['payload']
        records=[seal(dict(copy.deepcopy(template),user_id=u)) for u in users]
        assets=template['ordered_candidates']
        old=lambda x:native.sha(json.dumps(x,sort_keys=True,separators=(',',':')).encode())
        m=dict(schema=p.SOURCE_SCHEMA,cutoff=p.CUTOFF,
            implementation_sha256=intake.base.SOURCE_PINS['input_bridge.py'],
            candidate_rule='g0-g1-recent-buy50-original-asset-v1',
            feature_version='buy-count-last-day-age-distinct-buyers-v1',
            sequence_view='all-pre-cutoff-candidate-buys-timestamp-asset-id-tie-v1',
            alias_status='not_assigned',selected_users=users,full_warm_users=warm,
            eligible_assets=assets,source_receipts={},records_sha256=p.digest(records),
            g0_cohort_sha256=old(warm),g0_universe_sha256=old(assets))
        bundle=p.canonical(dict(manifest=m,manifest_sha256=p.digest(m),records=records))
        receipt=p.canonical(dict(schema='native-input-reconstruction-attestation-v1',
            validator_revision=intake.base.TEAM_REVISION,bundle_sha256=native.sha(bundle),
            manifest_sha256=p.digest(m),source_receipts_sha256=p.digest({}),
            cohort_sha256=old(warm),universe_sha256=old(assets),
            selected_users_sha256=p.digest(users),valid=True))
        cls.files=dict([
            ('inputs.json',bundle),('reconstruction.json',receipt),
            ('profiles.json',p.canonical(inputs.profiles(records,inputs.FakeRenderer()))),
            ('sample.json',p.canonical(dict(users=users,pilot=users[:20],seed=20261208)))])
        cls.pins=dict(intake.DELIVERY,manifest=p.digest(m),source_receipts=p.digest({}),
                      cohort=old(warm),universe=old(assets),
                      **{k:native.sha(cls.files[n]) for n,k in intake.FILES.items()})

    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)/'invented'
        # Restore directory permissions for TemporaryDirectory cleanup.
        self.addCleanup(lambda: [d.chmod(0o700) for d in self.root.rglob('*') if d.is_dir()])
        for mod in (intake,storage):
            override=patch.object(mod,'DELIVERY',self.pins)
            override.start()
            self.addCleanup(override.stop)
        self.source=intake.source_digest()

    def permit(self, phase='pilot', pilot_pin=None, acceptance=None):
        return p.canonical(dict(schema='may-production-authorization-v1',phase=phase,
             run_directory=str(self.root.resolve()),source_sha256=self.source,delivery=self.pins,
             config_sha256=native.CONFIG_SHA256,owner_reference='invented owner',
             review_reference='invented review',input_access_reference='invented access',
             pilot_inventory_sha256=pilot_pin,
             pilot_acceptance_sha256=native.sha(acceptance) if acceptance else None))

    def store(self):
        ctx=intake.accept_files(self.files,self.pins)
        return storage.Store.create(self.root,ctx,self.files,approval=self.permit(),
                                    source_sha=self.source,run_id='invented')

    def test_refusal_precedes_input_read_and_frozen_guard_remains(self):
        with patch.object(intake,'load_delivery') as load:
            with self.assertRaises(ValueError):
                cli.pilot(Path('/invented'),self.root,self.permit(),'0'*64)
            load.assert_not_called()
        with self.assertRaises(inputs.AuthorizationBlocked):
            frozen_producer.MlxEngine('/invented')
        with self.assertRaises(ValueError):
            intake.accept_files(dict(self.files,**{'profiles.json':b'[]'}),self.pins)

    def test_paired_pilot_continuation_and_one_shot(self):
        store=self.store()
        driver=FakeDriver(faults={'0':'invalid'})
        pilot=execute_phase(store,'pilot',driver)
        self.assertEqual((pilot['status'],pilot['started'],pilot['not_started']),('pilot_boundary',40,360))
        pin=pilot['inventory_sha256']
        before=read(self.root/'seals/pilot/ledger.json')
        acceptance=p.canonical(dict(schema='may-independent-pilot-acceptance-v1',pilot_inventory_sha256=pin,
             run_manifest_sha256=native.sha(read(self.root/'RUN.json')), decision='accept_for_continuation',
             reviewer_reference='invented independent review'))
        permit=self.permit('continue',pin,acceptance)
        with self.assertRaisesRegex(ValueError,'acceptance byte pin'):
            cli.continuation(store,permit,native.sha(permit),b'{}',pin,driver)
        result=cli.continuation(store,permit,native.sha(permit),acceptance,pin,driver)
        self.assertEqual((result['status'],result['started']),('completed',400))
        self.assertEqual(driver.batches,[f'batch-{i:03}' for i in range(10)])
        self.assertEqual(read(self.root/'seals/pilot/ledger.json'),before)
        outcomes=native.strict_json(read(self.root/'seals/full/outcomes.json'))
        self.assertEqual(len(outcomes),400)
        self.assertEqual(sum(r['accepted'] for r in outcomes),399)
        self.assertEqual(outcomes[0]['reason'],'invalid_raw')
        with self.assertRaisesRegex(ValueError,'already consumed'):
            cli.continuation(store,permit,native.sha(permit),acceptance,pin,driver)

    def test_profile_binding_drift_stops_before_generation(self):
        driver=FakeDriver(drift=True)
        result=execute_phase(self.store(),'pilot',driver)
        self.assertEqual((result['status'],result['started'],result['not_started']),
                         ('operational_abort',0,400))
        self.assertEqual(driver.batches,['batch-000'])

    def test_partial_generation_error_stops_and_persists_prefix(self):
        driver=FakeDriver(faults={'0':'generation_error'})
        result=execute_phase(self.store(),'pilot',driver)
        self.assertEqual((result['status'],result['started'],result['not_started']),
                         ('operational_abort',1,399))
        a=native.strict_json(read(self.root/'seals/pilot/ledger.json'))['attempts'][0]
        self.assertEqual(a['status'],'generation_error')
        self.assertTrue(a['raw_text'])

    def test_unconfirmed_worker_blocks_seal_and_continuation(self):
        driver=FakeDriver(unconfirmed=True)
        store=self.store()
        result=execute_phase(store,'pilot',driver)
        self.assertFalse(result['sealed'])
        self.assertTrue((self.root/'BLOCKED.json').is_file())
        self.assertFalse((self.root/'seals/pilot').exists())
        with self.assertRaisesRegex(ValueError,'blocked'):
            cli.continuation(store,b'', '', b'', '', driver)
        self.assertEqual(driver.batches,['batch-000'])

    def test_worker_entrypoint_bindings_and_one_shot_claim(self):
        store=self.store()
        wid='batch-000'
        task=self.root/'workers'/wid
        task.mkdir()
        ledger=store.load()
        ledger['workers'][wid].update(status='running',termination_confirmed=False,failure_reason=None)
        store.event(ledger,'worker_start',wid)
        request=task/'request.json'
        write_json(request,dict(root=str(self.root.resolve()),worker=wid,backend=cli.Driver.backend,
                                faults={},run_sha256=native.sha(read(self.root/'RUN.json'))))
        source=self.source

        class MockBackend:
            kind='actual_mlx_native'
            template_sha256=inputs.FakeRenderer.template_sha256

            def __init__(self, check, directory, source_sha):
                self.check, self.directory = check, directory
                self.fake=frozen_producer.FakeEngine()

            def load(self):
                self.check()
                cfg=json.loads(native.CONFIG_BYTES)
                write_json(self.directory/'runtime.json',dict(packages=cfg['packages'],
                    config_sha256=native.CONFIG_SHA256,model_revision=cfg['resolved_revision'],
                    eos_token_ids=cfg['eos_token_ids'],adapter_source_sha256=source))

            def render(self, prepared):
                return self.fake.render(prepared)

            def stream(self, *args):
                self.check()
                return self.fake.stream(*args)

            def final_constraint(self):
                return self.fake.final_constraint()

            def synchronize(self):
                pass

            def metrics(self):
                return {'mock':True}

        with cli.runner.operator_lock(store), patch.object(cli,'Engine',MockBackend), patch.object(cli,'require_offline'):
            self.assertEqual(cli.worker(request),0)
            store.verify_worker(wid)
            self.assertEqual(sum(a['status']=='completed' for a in store.load()['attempts']),40)
            with self.assertRaises((ValueError,FileExistsError)):
                cli.worker(request)
        binding=task/'binding.json'
        measured=native.strict_json(read(binding))
        measured['bindings'][0]['input_tokens']+=1
        write_json(binding,measured)
        with self.assertRaisesRegex(ValueError,'binding evidence drift'):
            store.verify_worker(wid)

    def assert_authentication_block(self, driver, completed):
        store = self.store()
        with patch.object(store, 'seal', wraps=store.seal) as seal_call:
            result = execute_phase(store, 'full', driver)
        self.assertEqual(result, dict(status='blocked_actual_worker_evidence_mismatch', sealed=False))
        seal_call.assert_not_called()
        self.assertEqual(driver.batches, ['batch-000'])
        blocker = native.strict_json(read(self.root/'BLOCKED.json'))
        self.assertEqual(blocker['completed_attempts'], completed)
        self.assertTrue(blocker['diagnostic'])
        self.assertTrue(blocker['supervision']['termination_confirmed'])
        self.assertEqual(native.strict_json(read(self.root/'BUDGET.json'))['workers'], 1)
        self.assertEqual(len([a for a in store.load()['attempts'] if a['status']=='completed']), completed)
        self.assertEqual(list((self.root/'seals').iterdir()), [])
        self.assertEqual(list(self.root.rglob('predictions.csv')), [])
        self.assertEqual(list(self.root.rglob('outcomes.json')), [])
        return blocker

    def test_actual_evidence_missing_runtime_blocks(self):
        self.assert_authentication_block(ActualEvidenceDriver(missing_runtime=True), 40)

    def test_actual_evidence_binding_drift_blocks(self):
        blocker = self.assert_authentication_block(ActualEvidenceDriver(binding_drift=True), 40)
        self.assertEqual(blocker['diagnostic'], 'worker binding evidence drift')

    def test_actual_evidence_nonzero_exit_with_unauthenticated_prefix_blocks(self):
        driver = ActualEvidenceDriver(faults={'1':'generation_error'}, missing_runtime=True,
                                      missing_response=True)
        blocker = self.assert_authentication_block(driver, 1)
        self.assertEqual(blocker['supervision']['exitcode'], 1)

    def test_actual_evidence_normal_completed_worker_seals(self):
        result = execute_phase(self.store(), 'pilot', ActualEvidenceDriver())
        self.assertEqual((result['status'], result['started']), ('pilot_boundary', 40))
        outcomes = native.strict_json(read(self.root/'seals/pilot/outcomes.json'))
        self.assertEqual(sum(row['accepted'] for row in outcomes), 40)

    def test_actual_evidence_authenticated_prefix_without_response_seals(self):
        driver = ActualEvidenceDriver(faults={'1':'generation_error'}, missing_response=True)
        result = execute_phase(self.store(), 'pilot', driver)
        self.assertEqual((result['status'], result['started']), ('operational_abort', 2))
        outcomes = native.strict_json(read(self.root/'seals/pilot/outcomes.json'))
        self.assertTrue(outcomes[0]['accepted'])
        self.assertEqual(sum(row['accepted'] for row in outcomes), 1)
        self.assertFalse((self.root/'BLOCKED.json').exists())

    def test_actual_evidence_invalid_free_form_is_unserved(self):
        result = execute_phase(self.store(), 'pilot', ActualEvidenceDriver(faults={'0':'invalid'}))
        self.assertEqual((result['status'], result['started']), ('pilot_boundary', 40))
        outcomes = native.strict_json(read(self.root/'seals/pilot/outcomes.json'))
        self.assertEqual((outcomes[0]['arm'], outcomes[0]['reason']), ('free', 'invalid_raw'))
        self.assertFalse(outcomes[0]['accepted'])
        self.assertEqual(sum(row['accepted'] for row in outcomes), 39)
