"""CPU verification profiles. No real July execution or platform overrides."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from individual.xiayuqi.july_weak_fusion_v1 import runner, supervisor, test_weak


def sampled_rss(pid):
    """Sample current child RSS in bytes. No process-tree or OS peak claim."""
    try:
        raw = subprocess.check_output(
            ['/bin/ps', '-p', str(pid), '-o', 'rss='], timeout=2,
            stderr=subprocess.DEVNULL).strip()
    except subprocess.SubprocessError as exc:
        raise OSError('child RSS unavailable') from exc
    if not raw.isdigit():
        raise OSError('invalid child RSS')
    return int(raw) * 1024


class MacSynthetic(unittest.TestCase):
    def observe(self, seconds=10, **limits):
        with tempfile.TemporaryDirectory() as tmp:
            result = supervisor.monitor(
                [sys.executable, '-B', '-c', f'import time; time.sleep({seconds})'],
                Path(tmp), measure=sampled_rss, **limits)
            self.assertTrue(result['termination_confirmed'])
            return result

    def test_child(self):
        result = self.observe(.5)
        self.assertIsNone(result['reason'])
        self.assertEqual(result['exitcode'], 0)
        self.assertGreater(result['peak_rss_bytes'], 0)

    def test_wall_and_memory(self):
        self.assertEqual(self.observe(wall=.25)['reason'], 'wall_limit')
        self.assertEqual(self.observe(memory=1)['reason'], 'memory_limit')

    def test_phase(self):
        caps = dict(supervisor.CAPS, integrity=.25)
        self.assertEqual(self.observe(caps=caps)['reason'], 'phase_limit_integrity')

    def test_frozen_launch_refused_before_output(self):
        fixture = test_weak.GuardTests()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root/'out'
            scope = dict(fixture.scope(), output=str(out.resolve()))
            raw = runner.canonical(fixture.permit(scope))
            permit = root/'permit'
            permit.write_bytes(raw)
            args = SimpleNamespace(output=out, source_sha256=scope['source_sha256'],
                inventory_sha256=scope['input_inventory_sha256'], permit=permit,
                permit_sha256=runner.sha(raw), inventory=root/'unused',
                protocol=root/'unused', cache_review=root/'unused')
            with patch.object(supervisor, 'monitor') as launch:
                with self.assertRaisesRegex(ValueError, 'unsupported supervisor platform'):
                    runner.launch(args)
                launch.assert_not_called()
            self.assertFalse(out.exists())


def cases(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from cases(item)
        else:
            yield item


def main():
    modules = json.loads(Path(__file__).with_name('VERIFICATION.json').read_bytes())['modules']
    loader = unittest.defaultTestLoader
    tests = list(cases(loader.loadTestsFromNames(modules)))
    if sys.platform == 'darwin':
        prefix = test_weak.__name__ + '.'
        native = {prefix + name for name in (
            'GuardTests.test_initialization_failure_has_blocked_receipt',
            'SupervisorTests.test_phase_deadline',
            'SupervisorTests.test_successful_invented_process',
            'SupervisorTests.test_timeout_and_memory_stop')}
        if not native.issubset({t.id() for t in tests}):
            raise RuntimeError('July test inventory changed, review profile')
        for name in sorted(native):
            print('Windows/Linux only:', name, file=sys.stderr)
        tests = [t for t in tests if t.id() not in native]
        extra = list(cases(loader.loadTestsFromTestCase(MacSynthetic)))
        print(f'macOS: {len(tests)} original + {len(extra)} separate synthetic checks. '
              'Frozen July live launch remains unsupported.', file=sys.stderr)
        tests.extend(extra)
    result = unittest.TextTestRunner().run(unittest.TestSuite(tests))
    return 0 if result.wasSuccessful() else 1


if __name__ == '__main__':
    sys.exit(main())
