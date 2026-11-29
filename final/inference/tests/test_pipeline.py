import csv
import io
import json
import unittest
from dataclasses import replace

from final.inference.core import build_prompt, select, submission_csv
from final.inference.smoke import fixture, permute


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.request = fixture()
        self.ranking = list(self.request.candidate_ids[:10])

    def test_valid(self):
        self.assertEqual(select(self.request, json.dumps(self.ranking), True),
                         (self.ranking, True, None))

    def test_invalid_outputs(self):
        cases = ["", "[", "```json\n[]\n```", "{}", "null", "[]",
                 json.dumps(self.ranking[:9]), json.dumps(list(self.request.candidate_ids[:11])),
                 json.dumps([self.ranking[0]] * 10),
                 json.dumps(self.ranking[:9] + ["UNKNOWN"]),
                 json.dumps(self.ranking[:9] + [1]),
                 json.dumps(self.ranking) + " explanation"]
        for raw in cases:
            with self.subTest(raw=raw):
                ranking, valid, reason = select(self.request, raw, True)
                self.assertFalse(valid)
                self.assertTrue(reason)
                self.assertEqual(ranking, list(self.request.fallback_order[:10]))

    def test_incomplete_valid_json(self):
        self.assertFalse(select(self.request, json.dumps(self.ranking), False)[1])

    def test_fallback_independent_of_display(self):
        self.assertEqual(select(self.request, "bad", True)[0],
                         select(permute(self.request), "bad", True)[0])

    def test_contract_rejected(self):
        for request in [replace(self.request, fallback_order=()),
                        replace(self.request, synthetic=False),
                        replace(self.request, feature_rows=tuple(reversed(self.request.feature_rows))),
                        replace(self.request, cutoff="2026-01-01")]:
            with self.assertRaises(ValueError):
                request.validate()

    def test_order_and_features_preserved(self):
        before = json.loads(json.dumps(self.request.feature_rows))
        prompt = build_prompt(self.request)
        positions = [prompt.index(cid) for cid in self.request.candidate_ids]
        self.assertEqual(positions, sorted(positions))
        shuffled = permute(self.request)
        self.assertNotEqual(shuffled.candidate_ids, self.request.candidate_ids)
        self.assertEqual({r["candidate_id"]: r for r in shuffled.feature_rows},
                         {r["candidate_id"]: r for r in self.request.feature_rows})
        self.assertEqual(before, list(self.request.feature_rows))
        self.assertNotIn("fallback", prompt)

    def test_cutoff_is_strict(self):
        rows = [dict(row) for row in self.request.feature_rows]
        rows[0]['as_of'] = self.request.cutoff
        with self.assertRaisesRegex(ValueError, 'pre-cutoff'):
            replace(self.request, feature_rows=tuple(rows)).validate()

    def test_csv(self):
        rows = list(csv.reader(io.StringIO(submission_csv(
            self.request.user_id, self.ranking, self.request.candidate_ids))))
        self.assertEqual(rows[0], ["method", "user_id", "rank", "ISIN"])
        self.assertEqual([r[2] for r in rows[1:]], [str(i) for i in range(1, 11)])
        self.assertEqual([r[3] for r in rows[1:]], self.ranking)
        with self.assertRaises(ValueError):
            submission_csv("u", ["bad"] * 10, self.request.candidate_ids)


if __name__ == "__main__":
    unittest.main()
