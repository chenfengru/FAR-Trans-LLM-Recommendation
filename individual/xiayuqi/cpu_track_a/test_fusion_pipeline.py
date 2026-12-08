"""End-to-end invented inputs/ranks/truth. No real-data reader/model."""
import copy
import unittest
from . import input_bridge as b
from .full_references import prepare_full_references, fuse_full_record
from .matched_scoring import compare_rankings
from .test_input_bridge import prepared


class PipelineTests(unittest.TestCase):
    def make(self):
        bundle, data, receipts = prepared()
        full = prepare_full_references(bundle, data, receipts, [],
                    expected_manifest_sha256=bundle["manifest_sha256"])
        users = bundle["manifest"]["selected_users"]
        pools, methods = {}, {}
        changed = 0
        for item in full["payload"]["records"]:
            r = item["record"]
            uid, pool = r["user_id"], r["ordered_candidates"]
            pools[uid] = pool
            # Stand-in for an independently accepted same-user LLM ranking.
            llm = pool[10:20]
            fused = fuse_full_record(r, llm, cpu_method="restricted_latest_buy",
                       expected_record_sha256=item["sha256"],
                       expected_pool_sha256=r["ordered_pool_sha256"])
            rankings = {**r["top10"], "llm": llm, **fused["rankings"]}
            for name, ranking in rankings.items():
                methods.setdefault(name, {})[uid] = {
                    "pool_sha256": r["ordered_pool_sha256"], "ranking": ranking}
            changed += fused["changes"]["H2"]["membership_changed"]
        universe = bundle["manifest"]["eligible_assets"]
        outside = next(a for a in universe if a not in pools[users[0]])
        truth = {u: [] for u in users}
        truth[users[0]] = [pools[users[0]][0], outside]
        return dict(users=users, eligible_assets=universe, ordered_pools=pools,
                    method_records=methods, truth=truth, primary_method="H2",
                    reference_method="restricted_latest_buy"), changed

    def test_complete_pipeline_has_seven_matched_methods(self):
        args, changed = self.make()
        result = compare_rankings(**args)
        self.assertEqual(len(result["metrics"]), 7)
        self.assertEqual(changed, len(args["users"]))
        for metrics in result["metrics"].values():
            self.assertEqual(metrics["users"], len(args["users"]))
            self.assertEqual(metrics["nonempty_truth_users"], 1)
        self.assertAlmostEqual(result["metrics"]["restricted_latest_buy"]["ndcg_at_10"],
                               0.3065735963827292)

    def test_missing_llm_user_cannot_disappear_in_pipeline(self):
        args, _ = self.make()
        del args["method_records"]["llm"][args["users"][0]]
        with self.assertRaises(ValueError):
            compare_rankings(**args)

    def test_pipeline_seal_drift_rejected(self):
        args, _ = self.make()
        args["method_records"]["H1"][args["users"][0]]["pool_sha256"] = "0"*64
        with self.assertRaises(ValueError):
            compare_rankings(**args)

    def test_aggregate_has_no_user_score_rows_and_inputs_unchanged(self):
        args, _ = self.make()
        before = copy.deepcopy(args)
        result = compare_rankings(**args)
        self.assertEqual(args, before)
        self.assertNotIn("per_user", result)
        self.assertNotIn("records", result)
        self.assertEqual(result["native_evidence_acceptance"],
                         "required_separately_not_established_here")


if __name__ == "__main__":
    unittest.main()
