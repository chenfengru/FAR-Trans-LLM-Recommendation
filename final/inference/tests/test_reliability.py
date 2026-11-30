"""Deterministic process and adapter tests; no model imports or downloads."""
import json
import os
from pathlib import Path
import signal
import sys
import tempfile
import time
from types import SimpleNamespace, ModuleType
import unittest
from unittest.mock import patch

from final.inference.executor import Executor, atomic_json, model_worker
from final.inference.model import Model
from final.inference.smoke import run


def fake_worker(path, identity, snapshot, prompt):
    mode = Path(snapshot).name
    if mode == 'abnormal':
        os._exit(7)
    if mode == 'empty':
        return
    state = dict(identity=identity, phase='loading', raw='', complete=None,
                 eos_observed=None, finish_reason=None)
    atomic_json(path, state)
    if mode == 'load_error':
        state.update(phase='error', failure_reason='ValueError: fake loading failure')
    elif mode == 'partial_error':
        state.update(phase='error', raw='["SYN000",', generated_tokens=4,
                     failure_reason='RuntimeError: fake generation failure')
    elif mode == 'timeout':
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        state.update(phase='generating', raw='[')
        atomic_json(path, state)
        while True:
            time.sleep(.02)
    else:
        state.update(phase='finished', raw='bad JSON', complete=True,
                     eos_observed=True, finish_reason='stop')
    atomic_json(path, state)


def failed_discovery(*args):
    raise RuntimeError('fake discovery failure')


class ReliabilityTests(unittest.TestCase):
    def execute(self, mode, **kwargs):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        output = Path(directory.name) / 'run'
        try:
            run(output, backend='mlx', snapshot=mode, timeout=1,
                worker=fake_worker, discovery=lambda *a: {}, **kwargs)
        except RuntimeError:
            pass
        return output, json.loads((output / 'receipt.json').read_text())

    def test_startup_deadline_interrupt_and_poison(self):
        import threading
        from final.inference.executor import start_with_deadline
        class BlockingStart:
            pid = None
            def start(self):
                time.sleep(.3)
        if threading.current_thread() is not threading.main_thread():
            self.skipTest('SIGALRM only supported from main thread')
        began = time.monotonic()
        with self.assertRaisesRegex(TimeoutError, 'worker_start_deadline'):
            start_with_deadline(BlockingStart(), began + .03)
        self.assertLess(time.monotonic() - began, .25)
        process = SimpleNamespace(start=lambda: time.sleep(.3), pid=None)
        executor = Executor(SimpleNamespace(Process=lambda **kwargs: process))
        with tempfile.TemporaryDirectory() as directory:
            result = executor.run(Path(directory)/'state', 'id', 'snapshot', 'prompt', .03)
        self.assertEqual(result['status'], 'error')
        self.assertEqual(result['failure_reason'], 'worker_termination_unconfirmed')
        self.assertFalse(result['termination_confirmed'])
        self.assertTrue(executor.blocked)

    def test_model_loading_failure_receipt(self):
        output, receipt = self.execute('load_error')
        attempt = receipt['attempts'][0]
        self.assertIn('loading failure', attempt['failure_reason'])
        self.assertEqual(attempt['phase'], 'error')
        self.assertTrue(attempt['termination_confirmed'])
        self.assertFalse(attempt['fallback_attempted'])
        self.assertFalse(attempt['fallback_used'])
        self.assertIsNone(attempt['raw_output_valid'])
        for key in ('input_sha256', 'config_sha256', 'prompt_sha256', 'started_at',
                    'elapsed_seconds', 'requested_snapshot'):
            self.assertIn(key, attempt)
        self.assertFalse(list(output.glob('*.csv')))

    def test_partial_generation_failure(self):
        output, receipt = self.execute('partial_error')
        attempt = receipt['attempts'][0]
        self.assertEqual(attempt['raw'], '["SYN000",')
        self.assertEqual(attempt['generated_tokens'], 4)
        self.assertFalse(attempt['fallback_used'])
        self.assertFalse(list(output.glob('*.csv')))

    def test_timeout_and_kill_confirmation(self):
        output, receipt = self.execute('timeout')
        attempt = receipt['attempts'][0]
        self.assertEqual(attempt['status'], 'timeout')
        self.assertEqual(attempt['termination_actions'], ['terminate', 'kill'])
        self.assertTrue(attempt['termination_confirmed'])
        self.assertIsNotNone(attempt['exitcode'])
        self.assertEqual(attempt['raw'], '[')
        self.assertFalse(attempt['fallback_attempted'])
        self.assertFalse(list(output.glob('*.csv')))

    def test_non_timeout_ambiguous_startup_poisoned(self):
        process = SimpleNamespace(start=lambda: (_ for _ in ()).throw(OSError('after-create error')),
                                  pid=None, is_alive=lambda: False, exitcode=None)
        executor = Executor(SimpleNamespace(Process=lambda **kwargs: process))
        with tempfile.TemporaryDirectory() as directory:
            outcome = executor.run(Path(directory)/'state', 'id', 'snapshot', 'prompt', 1)
            self.assertFalse(outcome['termination_confirmed'])
            self.assertEqual(outcome['failure_reason'], 'worker_termination_unconfirmed')
            self.assertTrue(executor.blocked)
            with self.assertRaisesRegex(RuntimeError, 'termination_unconfirmed'):
                executor.run(Path(directory)/'state2', 'id2', 'snapshot', 'prompt', 1)

    def test_known_prestart_refusal_is_safe(self):
        from final.inference.executor import PreStartRefusal
        class Context:
            def Process(self, **kwargs):
                return SimpleNamespace(start=lambda: self.fail(), pid=None,
                                       is_alive=lambda: False, exitcode=None)
            def fail(self):
                raise PreStartRefusal('preflight rejected')
        outcome = Executor(Context()).run('unused', 'id', 'snapshot', 'prompt', 1)
        self.assertTrue(outcome['termination_confirmed'])
        self.assertIn('worker_start_refused', outcome['failure_reason'])

    def test_startup_failure(self):
        process = SimpleNamespace(start=lambda: (_ for _ in ()).throw(OSError('fake start')),
                                  pid=None)
        context = SimpleNamespace(Process=lambda **kwargs: process)
        _, receipt = self.execute('load_error', executor=Executor(context))
        attempt = receipt['attempts'][0]
        self.assertEqual(attempt['failure_reason'], 'worker_termination_unconfirmed')
        self.assertFalse(attempt['termination_confirmed'])
        self.assertFalse(attempt['fallback_used'])

    def test_abnormal_and_missing_response(self):
        for mode, reason in [('abnormal', 'abnormal_worker_exit'),
                             ('empty', 'worker_exited_without_final_response')]:
            with self.subTest(mode=mode):
                _, receipt = self.execute(mode)
                self.assertEqual(receipt['attempts'][0]['failure_reason'], reason)

    def test_source_hash_uses_raw_bytes(self):
        import hashlib
        from final.inference.smoke import discover
        root = Path(__file__).resolve().parents[3]
        found = discover(root, 'fixture')['source_sha256']
        source = root / 'final/inference/core.py'
        self.assertEqual(found['final/inference/core.py'],
                         hashlib.sha256(source.read_bytes()).hexdigest())

    def test_discovery_failure_receipt(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'run'
            with self.assertRaisesRegex(RuntimeError, 'discovery failure'):
                run(output, discovery=failed_discovery)
            receipt = json.loads((output / 'receipt.json').read_text())
            self.assertEqual(receipt['status'], 'error')
            self.assertIn('discovery failure', receipt['error'])
            self.assertEqual(receipt['attempts'], [])
            self.assertFalse(list(output.glob('*.tmp')))

    def test_completed_invalid_output_falls_back(self):
        output, receipt = self.execute('invalid')
        self.assertEqual(receipt['status'], 'completed')
        self.assertTrue(receipt['attempts'][0]['fallback_used'])
        self.assertTrue(list(output.glob('*.csv')))

    def test_raw_validity_is_separate_from_eos_acceptance(self):
        output, receipt = self.execute('invalid')
        attempt = receipt['attempts'][0]
        self.assertFalse(attempt['strict_raw_valid'])
        self.assertTrue(attempt['native_complete'])
        self.assertFalse(attempt['method_accepted'])
        self.assertFalse(attempt['operational_failure'])
        self.assertTrue(attempt['fallback_used'])
        self.assertTrue(list(output.glob('*.csv')))

    def test_config_binds_snapshot(self):
        _, a = self.execute('load_error')
        _, b = self.execute('partial_error')
        self.assertNotEqual(a['config_sha256'], b['config_sha256'])

    def test_no_replacement_if_termination_unconfirmed(self):
        process = SimpleNamespace(start=lambda: None, pid=123, join=lambda seconds: None,
            is_alive=lambda: True, terminate=lambda: None, kill=lambda: None, exitcode=None)
        executor = Executor(SimpleNamespace(Process=lambda **kwargs: process))
        with tempfile.TemporaryDirectory() as directory:
            outcome = executor.run(Path(directory)/'state', 'id', 'snapshot', 'prompt', .01)
            self.assertFalse(outcome['termination_confirmed'])
            with self.assertRaisesRegex(RuntimeError, 'termination_unconfirmed'):
                executor.run(Path(directory)/'state', 'id2', 'snapshot', 'prompt', .01)

    def test_termination_error_still_escalates(self):
        alive = [True]
        def terminate():
            raise OSError('fake terminate error')
        def kill():
            alive[0] = False
        process = SimpleNamespace(start=lambda: None, pid=123, join=lambda seconds: None,
            is_alive=lambda: alive[0], terminate=terminate, kill=kill, exitcode=-9)
        executor = Executor(SimpleNamespace(Process=lambda **kwargs: process))
        with tempfile.TemporaryDirectory() as directory:
            result = executor.run(Path(directory)/'state', 'id', 'snapshot', 'prompt', .01)
        self.assertTrue(result['termination_confirmed'])
        self.assertEqual(result['termination_actions'][-1], 'kill')
        self.assertIn('terminate_error', result['termination_actions'][1])

    def test_chat_template_eos_and_cleanup(self):
        tokenizer = SimpleNamespace(eos_token_ids={9})
        from unittest.mock import Mock
        tokenizer.apply_chat_template = Mock(return_value=[1, 2])
        core = ModuleType('mlx.core')
        core.random = SimpleNamespace(seed=Mock())
        core.synchronize = Mock()
        mlx = ModuleType('mlx')
        mlx.core = core
        lm = ModuleType('mlx_lm')
        cache = ModuleType('mlx_lm.models.cache')
        cache.make_prompt_cache = Mock(return_value='cache')
        sample = ModuleType('mlx_lm.sample_utils')
        sample.make_sampler = Mock(return_value='greedy')
        adapter = Model.__new__(Model)
        adapter.model, adapter.tokenizer = object(), tokenizer
        modules = {'mlx': mlx, 'mlx.core': core, 'mlx_lm': lm,
                   'mlx_lm.models.cache': cache, 'mlx_lm.sample_utils': sample}
        for reason, token, expected in [('stop', 9, True), ('length', 1, False),
                                         ('stop', 1, False)]:
            event = SimpleNamespace(text='[]', token=token, finish_reason=reason, generation_tokens=1)
            lm.stream_generate = Mock(return_value=iter_stream([event]))
            with patch.dict(sys.modules, modules):
                result = adapter.generate('unchanged prompt')
            self.assertEqual(result['complete'], expected)
        tokenizer.apply_chat_template.assert_called_with(
            [{'role': 'user', 'content': 'unchanged prompt'}], tokenize=True,
            add_generation_prompt=True, enable_thinking=False)
        self.assertEqual(lm.stream_generate.call_args.kwargs['max_tokens'], 512)
        sample.make_sampler.assert_called_with(temp=0.0)
        class BrokenStream:
            def __iter__(self):
                yield SimpleNamespace(text='[', token=1, finish_reason=None, generation_tokens=1)
                raise RuntimeError('original generation error')
            def close(self):
                raise ValueError('cleanup failure')
        lm.stream_generate = Mock(return_value=BrokenStream())
        updates = []
        with patch.dict(sys.modules, modules):
            with self.assertRaisesRegex(RuntimeError, 'original generation error'):
                adapter.generate('prompt', updates.append)
        self.assertEqual(updates[-2]['raw'], '[')
        self.assertIn('cleanup_error', updates[-1])

    def test_real_worker_loading_exception_without_mlx(self):
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory) / 'state.json'
            with patch('final.inference.model.Model', side_effect=ValueError('load exploded')):
                model_worker(state, 'attempt', 'snapshot', 'prompt')
            evidence = json.loads(state.read_text())
            self.assertEqual(evidence['phase'], 'error')
            self.assertIn('load exploded', evidence['failure_reason'])


def iter_stream(events):
    yield from events
