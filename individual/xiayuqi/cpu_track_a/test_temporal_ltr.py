"""Invented-only leakage/boundary checks; never fits a learner."""
import copy
import csv
import io
import json
import math
from pathlib import Path
import tempfile
import unittest

from . import input_bridge as b
from . import temporal_ltr as t
from .test_input_bridge import source_bytes, read


class TemporalTests(unittest.TestCase):
    def test_feature_window_lower_bounds_and_repeats(self):
        extra = [{"transactionID": str(i+10), "customerID": "alice", "ISIN": "S02",
                  "transactionType": "Buy", "timestamp": day}
                 for i, day in enumerate(["2021-04-24", "2021-04-23", "2021-04-01", "2021-01-31"])]
        data, _ = read(source_bytes({"transactions.csv": extra}))
        snap = b.snapshot_inputs(data, cutoff="2021-05-01")
        pool = b.recent_pool(snap, "alice")
        row = t.feature_rows(snap, "alice", pool, {})[pool.index("S02")]
        self.assertEqual(row[:7], [1, 1, 2, 4, 5, 5, 1])
        unseen = t.feature_rows(snap, "alice", pool, {})[pool.index("S03")]
        self.assertEqual(unseen[:6], [3650, 0, 0, 0, 0, 0])
        self.assertEqual(row[7], 0)
        self.assertEqual(unseen[8], 1)  # global unprofiled buyer retained

    def test_future_sequence_refused(self):
        data, _ = read(source_bytes())
        snap = b.snapshot_inputs(data, cutoff="2021-05-01")
        pool = b.recent_pool(snap, "alice")
        snap["sequences"]["alice"].append(("2021-05-01", "S02", 99))
        with self.assertRaisesRegex(ValueError, "future feature"):
            t.feature_rows(snap, "alice", pool, {})

    def test_pool_order_changes_refused(self):
        data, _ = read(source_bytes())
        snap = b.snapshot_inputs(data, cutoff="2021-05-01")
        pool = b.recent_pool(snap, "alice")
        with self.assertRaisesRegex(ValueError, "candidate-order"):
            t.feature_rows(snap, "alice", list(reversed(pool)), {})

    def test_target_window_dedup_negative_full_universe_and_poison(self):
        header = list(b.FIELDS["transactions.csv"])
        rows = [
            ["1", "u", "seen", "Buy", "2021-03-01"],
            ["1", "u", "seen", "Buy", "2021-03-01"],
            ["1", "v", "outside-pool", "Buy", "2021-03-02"],
            ["2", "u", "outside-pool", "Buy", "2021-04-29"],
            ["-1", "u", "negative", "Buy", "2021-03-03"],
            ["3", "u", "excluded-end", "Buy", "2021-04-30"],
            ["4", "u", "sold", "Sell", "2021-03-04"],
            ["NOT-NUMERIC", "secret-future", "secret", "LABEL", "2021-09-01"],
        ]
        out = io.StringIO(newline="")
        writer = csv.writer(out, lineterminator="\n"); writer.writerow(header); writer.writerows(rows)
        raw = out.getvalue().encode()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"transactions.csv"; path.write_bytes(raw)
            truth = t.read_truth(path, expected_sha256=b.sha(raw), cutoff="2021-03-01",
                    end_exclusive="2021-04-30", users=["u", "v", "empty"],
                    eligible={"seen", "outside-pool", "negative", "excluded-end", "sold"})
        self.assertEqual(truth, {"u": ["outside-pool", "seen"], "v": ["outside-pool"], "empty": []})
        self.assertAlmostEqual(t.binary_ndcg10(["seen"], set(truth["u"])), 1/(1+1/math.log2(3)))

    def test_official_label_window_refused_before_file_access(self):
        with self.assertRaisesRegex(ValueError, "forbidden label"):
            t.read_truth(Path("DOES-NOT-EXIST"), expected_sha256="0"*64,
                cutoff="2021-09-01", end_exclusive="2021-10-31", users=["u"], eligible=set())

    def test_score_ties_keep_latest_buy_order_and_nonfinite_refused(self):
        pool = [f"INVENTED-{i:02}" for i in reversed(range(50))]
        self.assertEqual(t.rank_values(pool, [0.]*50), pool)
        with self.assertRaisesRegex(ValueError, "nonfinite"):
            t.rank_values(pool, [float("nan")]+[0.]*49)

    def test_sampling_no_outcome_argument_and_order_invariance(self):
        users = [f"INVENTED-{i:03}" for i in range(220)]
        self.assertEqual(t.sample_users(users), t.sample_users(list(reversed(users))))
        self.assertEqual(len(set(t.sample_users(users))), 200)

    def test_fixed_protocol_and_overlap_rejected(self):
        root = Path(__file__).resolve().parents[3]
        p = json.loads((root/"docs/final-temporal-cpu-protocol-proposal-2026-12-08.json").read_bytes())
        t.validate_protocol(p)
        bad = copy.deepcopy(p)
        bad["training_snapshots"][1] = dict(cutoff="2021-06-01", end_exclusive="2021-07-31")
        with self.assertRaises(ValueError):
            t.validate_protocol(bad)


if __name__ == "__main__":
    unittest.main()
