import copy
import unittest
from . import input_bridge as b
from .cpu_references import prepare_references
from .full_references import prepare_full_references, fuse_full_record
from .test_input_bridge import prepared


class FullReferencesTests(unittest.TestCase):
    def setUp(self):
        self.bundle, self.data, self.receipts = prepared()
        self.kw = dict(expected_manifest_sha256=self.bundle["manifest_sha256"])
        self.full = prepare_full_references(self.bundle, self.data, self.receipts, [], **self.kw)

    def test_all_three_full_orders_preserve_original_top10(self):
        old = prepare_references(self.bundle, self.data, self.receipts, [], **self.kw)
        for new, previous in zip(self.full["payload"]["records"], old["payload"]["records"]):
            r = new["record"]
            for method, rank in r["full_rankings"].items():
                self.assertEqual(len(set(rank)), 50)
                self.assertEqual(set(rank), set(r["ordered_candidates"]))
                self.assertEqual(rank[:10], previous["rankings"][method])

    def test_full_export_seals(self):
        self.assertEqual(self.full["sha256"], b.sha(b.canonical(self.full["payload"])))
        for item in self.full["payload"]["records"]:
            self.assertEqual(item["sha256"], b.sha(b.canonical(item["record"])))

    def call(self, item, **updates):
        r = item["record"]
        kw = dict(cpu_method="item_cf", expected_record_sha256=item["sha256"],
                  expected_pool_sha256=r["ordered_pool_sha256"])
        kw.update(updates)
        return fuse_full_record(r, r["ordered_candidates"][10:20], **kw)

    def test_end_to_end_all_methods_and_variants(self):
        for item in self.full["payload"]["records"]:
            for name in item["record"]["full_rankings"]:
                result = self.call(item, cpu_method=name)
                self.assertEqual(set(result["rankings"]), {"H1", "H2", "H3"})
                for ranking in result["rankings"].values():
                    self.assertEqual(len(set(ranking)), 10)

    def test_external_pool_or_record_drift_refused(self):
        item = self.full["payload"]["records"][0]
        for field in ("expected_record_sha256", "expected_pool_sha256"):
            with self.assertRaises(ValueError):
                self.call(item, **{field: "0"*64})

    def test_inputs_unmodified(self):
        before = copy.deepcopy(self.bundle)
        for item in self.full["payload"]["records"]:
            self.call(item)
        self.assertEqual(self.bundle, before)


if __name__ == "__main__":
    unittest.main()
