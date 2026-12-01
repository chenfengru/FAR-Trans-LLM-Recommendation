"""Invented-only tests for PR37-compatible saved attempt normalization."""
import copy
import json
import unittest

from final.inference.official_saved_projection import (
    POLICY_SCHEMA, RECORD_KEYS, normalize_attempt,
)


def prepared():
    ids = tuple(f"SYN_ASSET_{i:03d}" for i in range(50))
    aliases = tuple(f"C{i:02d}" for i in range(1, 51))
    return dict(user_id="SYN_USER_001", mapping_sha256="a" * 64,
                candidate_ids=ids, aliases=aliases,
                inverse=dict(zip(aliases, ids)), control_top10=tuple(ids[::-1][:10]))


def policy():
    return {
        "schema": POLICY_SCHEMA, "status": "synthetic_test_only",
        "confirmation_reference": "invented-test-only-not-production",
        "method_label": "synthetic_acceptance_only", "require_eos": True,
        "invalid_returned": "control_top10",
        "incomplete_returned": "control_top10",
        "operational_failure": "unserved", "recovery": "single_attempt_no_retry",
    }


def valid_raw():
    return json.dumps([f"C{i:02d}" for i in range(1, 11)])


def outcome(status="completed", raw=None, finish="stop", eos=True,
            confirmed=True, exitcode=0, phase="finished"):
    complete = finish == "stop" and eos is True if finish is not None and eos is not None else None
    return {
        "status": status, "termination_confirmed": confirmed,
        "exitcode": exitcode, "failure_reason": None if status == "completed" else "invented_error",
        "state": {
            "identity": "attempt:0", "phase": phase,
            "raw": valid_raw() if raw is None else raw,
            "finish_reason": finish, "eos_observed": eos, "complete": complete,
        },
    }


class OfficialSavedProjectionTests(unittest.TestCase):
    def normalize(self, item=None, rules=None, prepared_item=None):
        return normalize_attempt(prepared_item or prepared(),
                                 item or outcome(), rules or policy(),
                                 "attempt:0", synthetic_only=True)

    def test_native_success_returns_exact_pr37_schema(self):
        result = self.normalize()
        self.assertEqual(set(result), RECORD_KEYS)
        self.assertEqual(result["status"], "returned")
        self.assertTrue(result["native_complete"])
        self.assertTrue(result["strict_raw_valid"])
        self.assertTrue(result["method_accepted"])
        self.assertFalse(result["operational_failure"])
        self.assertFalse(result["fallback_used"])
        self.assertEqual(result["final_asset_ids"],
                         list(prepared()["candidate_ids"][:10]))
        self.assertFalse(result["repaired"])
        self.assertEqual(result["retry_count"], 0)
        self.assertIsNone(result["error"])

    def test_completed_invalid_json_uses_original_control(self):
        item = outcome(raw="[not-json")
        result = self.normalize(item)
        self.assertEqual(result["status"], "returned")
        self.assertIs(result["strict_raw_valid"], False)
        self.assertFalse(result["method_accepted"])
        self.assertTrue(result["fallback_used"])
        self.assertEqual(result["final_asset_ids"],
                         list(prepared()["control_top10"]))

    def test_valid_json_without_eos_is_not_accepted(self):
        item = outcome(finish="length", eos=False)
        result = self.normalize(item)
        self.assertTrue(result["strict_raw_valid"])
        self.assertIs(result["native_complete"], False)
        self.assertFalse(result["method_accepted"])
        self.assertTrue(result["fallback_used"])

    def test_timeout_with_valid_partial_text_remains_unserved(self):
        item = outcome(status="timeout", confirmed=True)
        result = self.normalize(item)
        self.assertEqual(result["status"], "timeout")
        self.assertTrue(result["operational_failure"])
        self.assertFalse(result["method_accepted"])
        self.assertIsNone(result["strict_raw_valid"])
        self.assertFalse(result["fallback_used"])
        self.assertIsNone(result["final_asset_ids"])
        self.assertTrue(result["error"])

    def test_unconfirmed_termination_never_serves_fallback(self):
        rules = policy()
        rules["operational_failure"] = "control_top10"
        item = outcome(status="error", confirmed=False, raw="[bad")
        result = self.normalize(item, rules)
        self.assertFalse(result["termination_confirmed"])
        self.assertFalse(result["fallback_used"])
        self.assertIsNone(result["final_asset_ids"])

    def test_completed_without_native_evidence_is_operational_error(self):
        item = outcome(finish=None, eos=None)
        result = self.normalize(item)
        self.assertEqual(result["status"], "error")
        self.assertTrue(result["operational_failure"])
        self.assertIsNone(result["native_complete"])
        self.assertIsNone(result["final_asset_ids"])

    def test_completed_identity_or_phase_mismatch_is_operational_error(self):
        for name, value in (("identity", "wrong_attempt"), ("phase", "loading")):
            item = outcome()
            item["state"][name] = value
            with self.subTest(name=name):
                result = self.normalize(item)
                self.assertTrue(result["operational_failure"])
                self.assertIsNone(result["final_asset_ids"])

    def test_inconsistent_worker_complete_is_not_accepted(self):
        item = outcome()
        item["state"]["complete"] = False
        result = self.normalize(item)
        self.assertEqual(result["status"], "error")
        self.assertFalse(result["method_accepted"])
        self.assertIsNone(result["final_asset_ids"])

    def test_no_eos_rule_is_explicit_not_inferred(self):
        rules = policy()
        rules["require_eos"] = False
        result = self.normalize(outcome(finish="length", eos=False), rules)
        self.assertTrue(result["method_accepted"])
        self.assertFalse(result["fallback_used"])

    def test_invalid_returned_can_explicitly_be_unserved(self):
        rules = policy()
        rules["invalid_returned"] = "unserved"
        result = self.normalize(outcome(raw="[bad"), rules)
        self.assertFalse(result["fallback_used"])
        self.assertIsNone(result["final_asset_ids"])

    def test_pending_policy_refused(self):
        rules = policy()
        rules["status"] = "pending"
        with self.assertRaisesRegex(ValueError, "not jointly confirmed"):
            self.normalize(rules=rules)
        with self.assertRaisesRegex(ValueError, "not jointly confirmed"):
            normalize_attempt(prepared(), outcome(), policy(),
                              "attempt:0", synthetic_only=False)

    def test_mapping_and_native_status_fail_closed(self):
        bad = prepared()
        bad["inverse"]["C01"] = "SYN_ASSET_WRONG"
        with self.assertRaisesRegex(ValueError, "mapping/Control"):
            self.normalize(prepared_item=bad)
        item = outcome()
        item["status"] = "unknown"
        with self.assertRaisesRegex(ValueError, "Unknown Executor"):
            self.normalize(item)


if __name__ == "__main__":
    unittest.main()
