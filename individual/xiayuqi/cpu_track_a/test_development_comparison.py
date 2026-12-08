import unittest
from . import input_bridge as b
from .test_input_bridge import prepared
from .full_references import prepare_full_references
from .development_comparison import compare_development


class DevelopmentComparisonTests(unittest.TestCase):
    def make(self):
        bundle,data,receipts=prepared()
        full=prepare_full_references(bundle,data,receipts,[],
             expected_manifest_sha256=bundle["manifest_sha256"])
        outcomes=[dict(user_id=x["record"]["user_id"],arm="constrained",accepted=True,
             pool_sha256=x["record"]["ordered_pool_sha256"],
             ranking=x["record"]["ordered_candidates"][10:20],reason=None)
             for x in full["payload"]["records"]]
        truth={u:[] for u in bundle["manifest"]["selected_users"]}
        truth[next(iter(truth))]=[outcomes[0]["ranking"][0],bundle["manifest"]["eligible_assets"][-1]]
        return full,outcomes,truth,bundle["manifest"]["eligible_assets"]

    def run_case(self,full,outcomes,truth,eligible):
        return compare_development(full,outcomes,truth,eligible,
            expected_full_sha256=b.sha(b.canonical(full)),
            expected_outcomes_sha256=b.sha(b.canonical(outcomes)))

    def test_complete_comparison_and_fixed_primary(self):
        args=self.make();r=self.run_case(*args);s=r["shareable_summary"]
        self.assertEqual(len(s["metrics"]),7)
        self.assertIn("fixed_primary_constrained_minus_latest_buy",s["paired"])
        self.assertEqual(s["bootstrap"]["draws"],10000)
        self.assertEqual(len(r["private_accepted_rows"]),80)

    def test_unserved_zero_not_cpu_fallback(self):
        full,oo,t,e=self.make();oo[0].update(accepted=False,ranking=None,reason="operational_failure")
        r=self.run_case(full,oo,t,e);s=r["shareable_summary"]
        self.assertEqual(s["unserved"],1)
        self.assertEqual(s["metrics"]["constrained"]["all_user_mean"],0)
        self.assertEqual(len(r["private_accepted_rows"]),40)

    def test_all_unserved_has_no_final_candidate(self):
        full,oo,t,e=self.make()
        for o in oo:o.update(accepted=False,ranking=None,reason="not_started")
        r=self.run_case(full,oo,t,e)
        self.assertIsNone(r["shareable_summary"]["development_candidate"])
        self.assertEqual(r["private_accepted_rows"],[])

    def test_missing_user_rejected(self):
        full,oo,t,e=self.make()
        with self.assertRaises(ValueError):self.run_case(full,oo[:-1],t,e)

    def test_missing_truth_rejected(self):
        full,oo,t,e=self.make();t.pop(next(iter(t)))
        with self.assertRaises(ValueError):self.run_case(full,oo,t,e)

    def test_outcome_pool_drift_rejected(self):
        full,oo,t,e=self.make();oo[0]["pool_sha256"]="0"*64
        with self.assertRaises(ValueError):self.run_case(full,oo,t,e)


if __name__=="__main__":unittest.main()
