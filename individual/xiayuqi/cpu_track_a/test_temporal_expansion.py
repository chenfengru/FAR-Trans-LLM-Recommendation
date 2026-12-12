"""Contract and decision edge cases only; no learner, data or labels loaded."""
import copy
import json
from pathlib import Path
import unittest
from . import temporal_expansion as e


class ExpansionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root=Path(__file__).resolve().parents[3]
        cls.p=json.loads((root/'docs/final-temporal-cpu-four-window-proposal-2026-12-10.json').read_bytes())
        cls.base=json.loads((root/'docs/final-temporal-cpu-protocol-proposal-2026-12-08.json').read_bytes())

    def test_confirmed_contract_accepts(self):
        e.validate_contract(self.p,self.base)

    def test_calendar_month_end_not_sixty_days_rejected(self):
        p=copy.deepcopy(self.p);p['training_snapshots'][0]['end_exclusive']='2021-04-01'
        with self.assertRaisesRegex(ValueError,'training windows'):e.validate_contract(p,self.base)

    def test_old_two_windows_not_silently_substituted(self):
        p=copy.deepcopy(self.p);p['training_snapshots']=self.base['training_snapshots']
        with self.assertRaisesRegex(ValueError,'training windows'):e.validate_contract(p,self.base)

    def test_parameter_and_feature_drift_refused(self):
        for field in ('learner','features'):
            p=copy.deepcopy(self.p)
            if field=='learner':p[field]['n_estimators']=101
            else:p[field].reverse()
            with self.assertRaisesRegex(ValueError,'drift'):e.validate_contract(p,self.base)

    def test_september_cannot_replace_validation(self):
        p=copy.deepcopy(self.p);p['validation'].update(cutoff='2021-09-01',end_exclusive='2021-10-31')
        with self.assertRaisesRegex(ValueError,'July validation'):e.validate_contract(p,self.base)

    def test_positive_mean_alone_does_not_advance(self):
        self.assertFalse(e.advance(.1,0,gates_passed=True))
        self.assertFalse(e.advance(.1,-.01,gates_passed=True))
        self.assertFalse(e.advance(.1,.01,gates_passed=False))
        self.assertFalse(e.advance(1e-12,.01,gates_passed=True))
        self.assertTrue(e.advance(.1,.01,gates_passed=True))

    def test_bootstrap_retains_empty_user_zero_deltas(self):
        result=e.paired_bootstrap([.5,0,0,0])
        self.assertEqual(result['mean'],.125)
        self.assertEqual(result['ci95'][0],0)
        self.assertGreater(result['ci95'][1],.125)
        with self.assertRaises(ValueError):e.paired_bootstrap([])


if __name__=='__main__':unittest.main()
