"""Invented-only tests. Never opens project data, cached scores or truth."""
import copy
from fractions import Fraction
import json
from pathlib import Path
import random
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from . import core, runner, supervisor
from individual.xiayuqi.cpu_track_a.fusion import fuse as original_h3


def fixture():
    users = [f'invented-user-{i:03d}' for i in range(200)]
    assets = [f'invented-asset-{i:03d}' for i in range(774)]
    cpu = {u: assets[:50] for u in users}
    llm = {u: list(reversed(assets[20:30])) for u in users}
    truth = {u: ([assets[25], assets[300]] if i < 38 else []) for i, u in enumerate(users)}
    # Test-only synthetic baseline generation, not a real cached-data replay.
    cached = {'CPU': [core.ndcg10(cpu[u][:10], set(truth[u])) for u in users],
              'H3': [core.ndcg10(original_h3(cpu[u], llm[u], variant='H3'), set(truth[u])) for u in users]}
    return dict(users=users, eligible=assets, cpu=cpu, llm=llm, truth=truth, cached=cached)


class FusionTests(unittest.TestCase):
    def setUp(self):
        self.cpu = [f'a-{i:02d}' for i in range(50)]; self.llm = self.cpu[20:30][::-1]

    def test_exact_h3_parity_many_invented_orders(self):
        rng = random.Random(7)
        for _ in range(50):
            cpu = self.cpu[:]; rng.shuffle(cpu); llm = rng.sample(cpu, 10)
            self.assertEqual(core.fuse_weak(cpu, llm, protected=3, alpha=Fraction(1, 2)), original_h3(cpu, llm, variant='H3'))

    def test_alpha_zero_identity_every_prefix(self):
        for k in range(11):
            self.assertEqual(core.fuse_weak(self.cpu, self.llm, protected=k, alpha=Fraction(0)), self.cpu[:10])

    def test_all_six_protected_prefixes_and_no_mutation(self):
        before = copy.deepcopy((self.cpu, self.llm))
        for _, k, n, d in core.CELLS:
            out = core.fuse_weak(self.cpu, self.llm, protected=k, alpha=Fraction(n, d))
            self.assertEqual(out[:k], self.cpu[:k]); self.assertEqual(len(set(out)), 10)
        self.assertEqual((self.cpu, self.llm), before)

    def test_rational_tie_resolves_cpu_order(self):
        # CPU rank4 and5: alpha=11/210,L(rank1)=1/11 makes rank5 tie rank4.
        llm = [self.cpu[4]] + self.cpu[30:39]
        out = core.fuse_weak(self.cpu, llm, protected=0, alpha=Fraction(11, 210))
        self.assertLess(out.index(self.cpu[3]), out.index(self.cpu[4]))

    def test_invalid_k_alpha_and_rankings(self):
        for k in (-1, 11, True, 3.0):
            with self.subTest(k=k), self.assertRaises(ValueError):
                core.fuse_weak(self.cpu, self.llm, protected=k, alpha=Fraction(1, 4))
        for alpha in (-1, .25, True, Fraction(-1)):
            with self.subTest(alpha=alpha), self.assertRaises(ValueError):
                core.fuse_weak(self.cpu, self.llm, protected=3, alpha=alpha)
        for bad in (self.llm[:-1], [self.llm[0]]*10, ['outside']+self.llm[1:], ['']+self.llm[1:]):
            with self.assertRaises(ValueError):
                core.fuse_weak(self.cpu, bad, protected=3, alpha=Fraction(1, 4))

    def test_full_truth_idcg_includes_out_of_pool(self):
        self.assertLess(core.ndcg10(['x'], {'x', 'out-of-pool'}), 1)
        self.assertEqual(core.ndcg10(self.cpu[:10], set()), 0)


class GuardTests(unittest.TestCase):
    def test_dataset_roster_truth_pool_cache_guards(self):
        for mutate in (lambda d: d['users'].reverse(),
                       lambda d: d['users'].__setitem__(1, d['users'][0]),
                       lambda d: d['llm'][d['users'][0]].__setitem__(0, 'outside'),
                       lambda d: d['truth'].pop(d['users'][0]),
                       lambda d: d['cached']['H3'].__setitem__(0, float('nan'))):
            d = fixture(); mutate(d)
            if d['users'][0] == 'invented-user-199':
                # Pure normalized validation has no external ordering pin. The loader binds it.
                core.validate_data(d)
            else:
                with self.assertRaises(ValueError): core.validate_data(d)

    def scope(self):
        return dict(source_sha256=runner.source_pin(), protocol_sha256=runner.PROTOCOL,
                    input_inventory_sha256='1'*64, cache_review_sha256=runner.CACHE_REVIEW, output='invented-output')

    def permit(self, scope):
        prefix = 'https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/55#issuecomment-'
        return dict(schema='july-weak-fusion-one-use-v1', scope=scope, owner_reference=prefix+'111',
                    review_reference=prefix+'222', execution_reference=prefix+'333', input_access_reference=prefix+'444')

    def test_distinct_execution_permit_required(self):
        scope = self.scope(); permit = self.permit(scope)
        raw = runner.canonical(permit)
        runner.authorize(raw, runner.sha(raw), scope)
        for change in (dict(execution_reference=runner.IMPLEMENTATION_ONLY), dict(execution_reference=permit['review_reference'])):
            raw = runner.canonical({**permit, **change})
            with self.assertRaisesRegex(ValueError, 'distinct execution'):
                runner.authorize(raw, runner.sha(raw), scope)
        with self.assertRaisesRegex(ValueError, 'permit pin'):
            runner.authorize(raw, '0'*64, scope)

    def test_scope_and_source_drift_reject(self):
        scope = self.scope(); permit = self.permit(scope); raw = runner.canonical(permit)
        with self.assertRaisesRegex(ValueError, 'scope mismatch'):
            runner.authorize(raw, runner.sha(raw), {**scope, 'output': 'other'})
        changed = {**scope, 'source_sha256': '0'*64}; raw = runner.canonical(self.permit(changed))
        with self.assertRaisesRegex(ValueError, 'frozen source'):
            runner.authorize(raw, runner.sha(raw), changed)

    def test_initialization_failure_has_blocked_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);output=root/'out';scope={**self.scope(),'output':str(output.resolve())}
            raw=runner.canonical(self.permit(scope));permit=root/'permit';permit.write_bytes(raw)
            args=SimpleNamespace(output=output,source_sha256=scope['source_sha256'],inventory_sha256='1'*64,
                permit=permit,permit_sha256=runner.sha(raw),inventory=root/'unused',protocol=root/'unused',cache_review=root/'unused')
            original=runner.atomic
            def failing(path,value):
                if path.name=='REQUEST.json':raise OSError('invented request persistence failure')
                return original(path,value)
            with patch.object(runner,'atomic',side_effect=failing),patch.object(supervisor,'monitor') as launch,self.assertRaises(OSError):
                runner.launch(args)
            launch.assert_not_called();self.assertTrue((output/'BLOCKED.json').exists())

    def test_saved_verifier_refuses_incomplete_or_wrong_pin(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'INVENTORY.json').write_bytes(b'{}')
            with self.assertRaisesRegex(ValueError,'pin mismatch'):runner.verify_saved(root,'0'*64)
            (root/'OPERATOR.lock').write_text('invented')
            with self.assertRaisesRegex(ValueError,'incomplete'):runner.verify_saved(root,runner.sha(b'{}'))

    def test_bad_permit_before_input_reads_or_output_creation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); output = root/'out'; scope = {**self.scope(), 'output': str(output.resolve())}
            value = self.permit(scope); value['execution_reference'] = runner.IMPLEMENTATION_ONLY
            permit = root/'permit.json'; raw = runner.canonical(value); permit.write_bytes(raw)
            args = SimpleNamespace(output=output, source_sha256=scope['source_sha256'], inventory_sha256='1'*64,
                permit=permit, permit_sha256=runner.sha(raw), inventory=root/'missing', protocol=root/'missing', cache_review=root/'missing')
            with patch.object(runner.supervisor, 'monitor') as launch, self.assertRaisesRegex(ValueError, 'distinct execution'):
                runner.launch(args)
            launch.assert_not_called(); self.assertFalse(output.exists())

    def test_strict_json_and_inventory_rejection(self):
        for raw in (b'{"a":1,"a":2}', b'{"a":NaN}'):
            with self.assertRaises(ValueError): runner.strict_json(raw)
        with self.assertRaisesRegex(ValueError, 'inventory fields'):
            runner.read_data(runner.canonical({'schema': 'wrong', 'files': {}}))
        bad = {'schema': 'july-weak-input-bindings-v1', 'files': {k: {'path':'not-read','bytes':0,'sha256':'0'*64} for k in runner.PINS}}
        with patch.object(runner, 'pinned') as read, self.assertRaisesRegex(ValueError, 'provenance'):
            runner.read_data(runner.canonical(bad))
        read.assert_not_called()

    def test_synthetic_complete_pipeline_and_output_guards(self):
        d = fixture(); phases = []
        report, private = core.calculate(d, phase=phases.append, checkpoint=lambda:None)
        runner.validate_output(report, private, d['cpu'], d['cached'])
        self.assertEqual(phases, ['scoring','bootstrap','serialization'])
        self.assertEqual([r['cell'] for r in report['cells']], [c[0] for c in core.CELLS])
        for row in report['cells']:
            self.assertEqual(row['empty'],162)
            self.assertTrue(all(v['tie']>=162 for v in row['paired'].values()))
            self.assertEqual(row['paired']['CPU']['ci95'], row['paired']['H3']['ci95'])
        bad = copy.deepcopy(private); bad['predictions'][core.CELLS[0][0]][0][0]='outside'
        with self.assertRaisesRegex(ValueError,'pool/prefix'):
            runner.validate_output(report,bad,d['cpu'])
        bad_report=copy.deepcopy(report);bad_report['cells'].reverse()
        with self.assertRaises(ValueError):runner.validate_output(bad_report,private,d['cpu'])
        bad_private=copy.deepcopy(private);bad_private['scores'][core.CELLS[0][0]][0]=float('inf')
        with self.assertRaises(ValueError):runner.validate_output(report,bad_private,d['cpu'])
        bad_report=copy.deepcopy(report);bad_report['cells'][0]['mean']+=.01
        with self.assertRaisesRegex(ValueError,'aggregate'):runner.validate_output(bad_report,private,d['cpu'])


class SupervisorTests(unittest.TestCase):
    def test_successful_invented_process(self):
        with tempfile.TemporaryDirectory() as tmp:
            result=supervisor.monitor([sys.executable,'-B','-c','import time;time.sleep(.12)'],Path(tmp))
            self.assertEqual(result['exitcode'],0);self.assertIsNone(result['reason'])
            self.assertTrue(result['termination_confirmed']);self.assertGreater(result['peak_rss_bytes'],0)

    def test_timeout_and_memory_stop(self):
        for kwargs,reason in [({'wall':.05},'wall_limit'),({'memory':1,'measure':lambda pid:2},'memory_limit')]:
            with tempfile.TemporaryDirectory() as tmp:
                result=supervisor.monitor([sys.executable,'-B','-c','import time;time.sleep(10)'],Path(tmp),**kwargs)
                self.assertEqual(result['reason'],reason);self.assertTrue(result['termination_confirmed'])

    def test_phase_deadline(self):
        with tempfile.TemporaryDirectory() as tmp:
            caps={**supervisor.CAPS,'integrity':.05}
            result=supervisor.monitor([sys.executable,'-B','-c','import time;time.sleep(10)'],Path(tmp),caps=caps)
            self.assertEqual(result['reason'],'phase_limit_integrity');self.assertTrue(result['termination_confirmed'])

    def test_ambiguous_launch_and_unknown_phase_fail_closed(self):
        def broken(*a,**k): raise RuntimeError('invented post-factory ambiguity')
        with tempfile.TemporaryDirectory() as tmp:
            result=supervisor.monitor(['invented'],Path(tmp),launch=broken)
            self.assertFalse(result['termination_confirmed']);self.assertIsNone(result['known_pid'])
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp)/'PHASE.json').write_text('{"phase":"unknown"}')
            result=supervisor.monitor([sys.executable,'-B','-c','import time;time.sleep(10)'],Path(tmp))
            self.assertEqual(result['reason'],'supervision_ValueError');self.assertTrue(result['termination_confirmed'])


if __name__ == '__main__':
    unittest.main()
