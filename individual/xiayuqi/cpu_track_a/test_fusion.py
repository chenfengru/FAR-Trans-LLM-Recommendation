import unittest
from .fusion import fuse, changes


class FusionTests(unittest.TestCase):
    def setUp(self):
        self.cpu = [f"FAKE-{i:02}" for i in range(50)]

    def test_identical_rankings_preserve_order(self):
        for v in ("H1", "H2", "H3"):
            self.assertEqual(fuse(self.cpu, self.cpu[:10], variant=v), self.cpu[:10])

    def test_h3_protects_exact_cpu_prefix(self):
        r = fuse(self.cpu, self.cpu[40:50], variant="H3")
        self.assertEqual(r[:3], self.cpu[:3])
        self.assertEqual(len(set(r)), 10)

    def test_positive_llm_signal_can_change_membership(self):
        r = fuse(self.cpu, self.cpu[10:20], variant="H2")
        self.assertTrue(changes(self.cpu[:10], r)["membership_changed"])

    def test_hand_calculated_h1_first_positions(self):
        llm = [self.cpu[1], self.cpu[0]] + self.cpu[2:10]
        # H1: B0=1/11+1/48, B1=1/12+1/44, hence B0 still first.
        self.assertEqual(fuse(self.cpu, llm, variant="H1")[:2], self.cpu[:2])

    def test_missing_llm_no_silent_cpu_fallback(self):
        with self.assertRaises(ValueError):
            fuse(self.cpu, [], variant="H2")

    def test_unknown_out_of_pool_duplicate_and_incomplete(self):
        for cpu, llm, v in [(self.cpu[:10], self.cpu[:10], "H1"),
                            (self.cpu, ["FAKE-00"]*10, "H1"),
                            (self.cpu, ["OUTSIDE"]+self.cpu[:9], "H2"),
                            (self.cpu, self.cpu[:10], "SEARCH")]:
            with self.assertRaises(ValueError):
                fuse(cpu, llm, variant=v)

    def test_inputs_not_mutated_and_results_deterministic(self):
        llm = self.cpu[10:20]
        before = self.cpu.copy(), llm.copy()
        for v in ("H1", "H2", "H3"):
            self.assertEqual(fuse(self.cpu, llm, variant=v), fuse(self.cpu, llm, variant=v))
        self.assertEqual((self.cpu, llm), before)

    def test_change_accounting(self):
        self.assertEqual(changes(self.cpu[:10], self.cpu[:10]),
                         dict(membership_changed=False, order_changed=False, new_members=0))


if __name__ == "__main__":
    unittest.main()
