import csv
import io
import unittest
import tempfile
from pathlib import Path
from reproduction.run import assemble, canonical, demo, main, replay, sha, fusion


class ReplayTests(unittest.TestCase):
    def setUp(self):
        self.users = ["001"]
        self.pool = [f"A{i:02d}" for i in range(50)]
        self.p = [dict(user_id="001", ordered_candidates=self.pool)]
        self.c = [dict(user_id="001", ranking=self.pool)]
        self.l = [dict(user_id="001", pool_sha256=sha(canonical(self.pool)), ranking=self.pool[10:20])]

    def run_assembly(self):
        return assemble(self.users, self.pool, self.p, self.c, self.l, method="test")

    def test_demo_deterministic(self):
        self.assertEqual(demo(), demo())
        self.assertEqual(demo()[1]["rows"], 10)

    def test_csv_prefix_and_string_ids(self):
        raw, summary = self.run_assembly()
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual([r["ISIN"] for r in rows[:3]], self.pool[:3])
        self.assertTrue(all(r["user_id"] == "001" for r in rows))
        self.assertEqual(len({r["ISIN"] for r in rows}), 10)
        self.assertEqual(summary["sha256"], sha(raw))

    def test_reject_wrong_roster(self):
        self.l[0]["user_id"] = "002"
        with self.assertRaises(ValueError):
            self.run_assembly()

    def test_reject_wrong_pool_hash(self):
        self.l[0]["pool_sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            self.run_assembly()

    def test_reject_duplicate_llm(self):
        self.l[0]["ranking"] = [self.pool[0]] * 10
        with self.assertRaises(ValueError):
            self.run_assembly()

    def test_reject_incomplete_cohort(self):
        self.l.clear()
        with self.assertRaises(ValueError):
            self.run_assembly()

    def test_configurable_cli_and_exclusive_output(self):
        with tempfile.TemporaryDirectory() as d:
            bundle, output = Path(d) / "bundle.json", Path(d) / "predictions.csv"
            raw = canonical(dict(users=self.users, eligible=self.pool, pools=self.p, cpu=self.c, llm=self.l))
            bundle.write_bytes(raw)
            args = ["assemble", "--bundle", str(bundle), "--sha256", sha(raw), "--variant", "H2", "--output", str(output)]
            main(args)
            self.assertIn(b"reusable_h2,001,1,", output.read_bytes())
            with self.assertRaises(FileExistsError):
                main(args)
            with self.assertRaises(ValueError):
                main(args[:4] + ["0"*64] + args[5:])

    def test_replay_with_invented_pins(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            payloads = {"users.txt": b"001\n", "eligible.json": canonical(self.pool),
                        "inputs.json": canonical(dict(records=self.p))}
            for name, raw in payloads.items():
                (root / name).write_bytes(raw)
            inventory = canonical({name: dict(bytes=len(raw), sha256=sha(raw)) for name, raw in payloads.items()})
            (root / "INPUT-INVENTORY.json").write_bytes(inventory)
            cpu = canonical(self.c[0])
            llm = canonical(self.l)
            (root / "rankings.full50.jsonl").write_bytes(cpu)
            (root / "rankings.json").write_bytes(llm)
            expected, _ = self.run_assembly()
            config = dict(users=1, eligible_assets=50, method="test", sha256=dict(
                cpu_input_inventory=sha(inventory), users=sha(payloads["users.txt"]),
                cpu_full50=sha(cpu), llm_rankings=sha(llm),
                fusion_source=sha(Path(fusion.__file__).read_bytes()), predictions=sha(expected)))
            self.assertEqual(replay(root, root / "rankings.json", config)[0], expected)
            (root / "rankings.json").write_bytes(llm + b" ")
            with self.assertRaises(ValueError):
                replay(root, root / "rankings.json", config)

    def test_reject_ineligible_cpu(self):
        self.c[0]["ranking"] = self.pool[:-1] + ["OUTSIDE"]
        with self.assertRaises(ValueError):
            self.run_assembly()


if __name__ == "__main__":
    unittest.main()
