"""Minimal Mac regressions for executor v1.1; no model or real records."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch,Mock

from . import runner,storage
from . import test_executor as harness


class BlockerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        harness.ExecutorTests.setUpClass();cls.context=harness.ExecutorTests.context
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)/'run'
    def pilot(self,driver):
        return runner.pilot(self.root,self.context,expected_prepared_pin=storage.prepared_pin(self.context),driver=driver)

    def test_ambiguous_factory_child_is_unconfirmed_no_seal_and_probe_cleaned(self):
        children=[]
        def ambiguous(*a,**k):
            children.append(subprocess.Popen([sys.executable,'-c','import time; time.sleep(60)']))
            raise OSError('invented after creation before handle return')
        try:
            d=runner.ProcessFakeDriver(popen=ambiguous);result=self.pilot(d)
            self.assertEqual(result['status'],'blocked_termination_unconfirmed');self.assertFalse(result['sealed'])
            self.assertIsNone(children[0].poll());self.assertEqual(d.calls,['batch-000'])
            self.assertFalse((self.root/'seals/pilot').exists());self.assertTrue((self.root/'BLOCKED.json').exists())
            evidence=json.loads(storage.read(self.root/'workers/batch-000/supervision.json'))
            self.assertEqual(evidence['startup_state'],'ambiguous_no_handle');self.assertIsNone(evidence['known_pid'])
            self.assertFalse(evidence['termination_confirmed']);self.assertEqual(evidence['termination_actions'],[])
        finally:
            for child in children:
                if child.poll() is None:child.terminate()
                try:child.wait(timeout=5)
                except subprocess.TimeoutExpired:child.kill();child.wait(timeout=5)
        self.assertTrue(all(c.poll() is not None for c in children))

    def test_confirmed_preflight_refusal_never_enters_launch_factory(self):
        factory=Mock(side_effect=AssertionError('must never enter factory'))
        def refuse():raise ValueError('controlled pre-start refusal')
        result=self.pilot(runner.ProcessFakeDriver(popen=factory,preflight=refuse))
        self.assertEqual(result['status'],'operational_abort');factory.assert_not_called()
        evidence=json.loads(storage.read(self.root/'workers/batch-000/supervision.json'))
        self.assertTrue(evidence['termination_confirmed']);self.assertFalse(evidence['launch_factory_entered'])

    def test_plain_no_handle_oserror_is_ambiguous_not_no_child_proof(self):
        def fail(*a,**k):raise OSError('no handle available')
        result=self.pilot(runner.ProcessFakeDriver(popen=fail))
        self.assertEqual(result['status'],'blocked_termination_unconfirmed')

    def test_normal_subprocess_exit_still_confirmed(self):
        result=self.pilot(runner.ProcessFakeDriver());self.assertEqual(result['status'],'pilot_boundary')
        evidence=json.loads(storage.read(self.root/'workers/batch-000/supervision.json'))
        self.assertTrue(evidence['termination_confirmed']);self.assertEqual(evidence['exitcode'],0)
        self.assertEqual(evidence['startup_state'],'handle_obtained')

    def test_both_latches_block_valid_pilot_under_lock_without_consumption(self):
        pilot=self.pilot(runner.InlineFakeDriver());before=storage.read(self.root/'seals/pilot/ledger.json')
        for marker in ['FAILURE.json','BLOCKED.json']:
            path=self.root/marker;storage.write_json(path,dict(status='blocked',no_retry=True))
            with patch.object(runner,'execute_phase') as phase,self.assertRaisesRegex(ValueError,'latch forbids'):
                runner.continue_pilot(self.root,expected_pilot_inventory_sha256=pilot['inventory_sha256'],driver=runner.InlineFakeDriver())
            phase.assert_not_called();self.assertFalse((self.root/'CONTINUATION.json').exists());path.unlink()
        self.assertEqual(storage.read(self.root/'seals/pilot/ledger.json'),before)

    def test_late_post_seal_persistence_failure_prevents_continuation(self):
        original=storage.Store.seal;pins=[]
        def late(store,phase):
            result=original(store,phase);pins.append(result[1]);raise OSError('invented late persistence failure')
        with patch.object(storage.Store,'seal',late),self.assertRaises(OSError):self.pilot(runner.InlineFakeDriver())
        self.assertTrue((self.root/'FAILURE.json').exists())
        storage.Store(self.root).verify_seal('pilot',pins[0])  # Historical pilot is genuinely valid.
        with patch.object(runner,'execute_phase') as phase,self.assertRaises(ValueError):
            runner.continue_pilot(self.root,expected_pilot_inventory_sha256=pins[0],driver=runner.InlineFakeDriver())
        phase.assert_not_called()


if __name__=='__main__':unittest.main()
