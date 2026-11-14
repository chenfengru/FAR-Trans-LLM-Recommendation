"""Synthetic-only checks for the explicit format revision."""
import copy
import json
import unittest
from hw2.inference.format_recovery import CLARIFICATION, clarify, synthetic_fixture
from hw2.ranking.scoring import score_candidate_rows


class FormatRevisionTests(unittest.TestCase):
    def test_original_payload_is_byte_identical_prefix(self):
        payload = "Definitions unchanged.\nRows:\n" + json.dumps(synthetic_fixture()[1])
        self.assertEqual(clarify(payload), payload + CLARIFICATION)
        self.assertTrue(clarify(payload).startswith(payload))

    def test_fixture_has_exact_shared_schema_and_order(self):
        ids, rows = synthetic_fixture()
        self.assertEqual(len(ids), 50)
        self.assertEqual(len(set(ids)), 50)
        self.assertEqual([r["candidate_id"] for r in rows], ids)
        score_candidate_rows(ids, rows)

    def test_clarification_does_not_mutate_features(self):
        ids, rows = synthetic_fixture()
        before = copy.deepcopy(rows)
        clarify(json.dumps(rows))
        self.assertEqual(rows, before)
        self.assertNotIn("min(", CLARIFICATION)
        self.assertNotIn("weight", CLARIFICATION)
