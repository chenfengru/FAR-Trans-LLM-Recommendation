"""Cross-implementation, invented-only PR #37 acceptance of Chen projection.

This test intentionally depends on Yuqi's independent saved_acceptance module
in Draft PR #37. It does not touch the private 500-user input package, launch
a model, create saved production files, or claim authorization.
"""
import json
import unittest

from final.inference.official_saved_projection import normalize_attempt
from individual.xiayuqi.final_integration import saved_acceptance as independent
from individual.xiayuqi.final_integration.test_saved_acceptance import (
    csv_for, invented_case, reseal,
)


def prepared_from_case(case, index=0):
    document, mappings, policy, config, attempts = case
    user = document["manifest"]["users"][index]
    mapping = mappings["users"][index]
    control = document["controls"][index]
    return {
        "user_id": user["user_id"],
        "candidate_ids": tuple(user["candidate_ids"]),
        "aliases": tuple(p["alias"] for p in mapping["forward"]),
        "inverse": dict(mapping["inverse"]),
        "mapping_sha256": mapping["mapping_sha256"],
        "control_top10": tuple(control["control_top10"]),
    }


def native_outcome(attempt_id, *, status="completed", raw=None,
                   finish="stop", eos=True, terminated=True, phase="finished"):
    if raw is None:
        raw = json.dumps([f"C{i:02d}" for i in range(1, 11)])
    native_complete = (
        (finish == "stop" and eos is True)
        if (finish is not None and eos is not None)
        else None
    )
    return {
        "status": status, "termination_confirmed": terminated,
        "exitcode": 0 if status == "completed" else -15,
        "failure_reason": None if status == "completed" else "invented_timeout",
        "state": {
            "identity": attempt_id, "phase": phase, "raw": raw,
            "finish_reason": finish, "eos_observed": eos,
            "complete": native_complete,
        },
    }


class IndependentPR37ProjectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.verified_synthetic_template = invented_case()

    def case(self):
        # Use a fresh in-memory invented 500-user document for each test;
        # never import real input bytes or reuse production policy.
        import copy
        return copy.deepcopy(self.verified_synthetic_template)

    def project(self, case, index=0, **kwargs):
        attempt_id = case[4]["records"][index]["attempt_id"]
        projected = normalize_attempt(
            prepared_from_case(case, index),
            native_outcome(attempt_id, **kwargs),
            case[2], attempt_id, synthetic_only=True,
        )
        case[4]["records"][index] = projected
        return projected

    def test_native_valid_aliases_pass_independent_500_user_acceptance(self):
        case = self.case()
        output = self.project(case)
        self.assertEqual(output["status"], "returned")
        result = independent.validate_saved(*case, csv_for(case))
        self.assertEqual(result["users_accounted_for"], 500)
        self.assertEqual(result["prediction_rows"], 5000)
        self.assertEqual(result["accepted_users"], 500)
        self.assertTrue(result["complete_submission"])

    def test_invalid_json_control_stays_in_original_space_with_name_collision(self):
        case = self.case()
        output = self.project(case, raw="[bad")
        self.assertTrue(output["fallback_used"])
        self.assertEqual(output["final_asset_ids"], case[0]["controls"][0]["control_top10"])
        result = independent.validate_saved(*case, csv_for(case))
        self.assertEqual(result["fallback_users"], 1)
        self.assertTrue(result["complete_submission"])

    def test_no_eos_is_valid_text_but_not_method_accepted(self):
        case = self.case()
        output = self.project(case, finish="length", eos=False)
        self.assertTrue(output["strict_raw_valid"])
        self.assertFalse(output["native_complete"])
        self.assertFalse(output["method_accepted"])
        result = independent.validate_saved(*case, csv_for(case))
        self.assertEqual(result["accepted_users"], 499)
        self.assertEqual(result["fallback_users"], 1)

    def test_timeout_preserves_unserved_and_fails_complete_submission(self):
        case = self.case()
        output = self.project(case, status="timeout", phase="generating",
                              finish=None, eos=None)
        self.assertTrue(output["operational_failure"])
        self.assertFalse(output["fallback_used"])
        self.assertIsNone(output["final_asset_ids"])
        result = independent.validate_saved(*case, csv_for(case))
        self.assertEqual(result["unserved_users"], 1)
        self.assertEqual(result["prediction_rows"], 4990)
        self.assertFalse(result["complete_submission"])

    def test_unconfirmed_worker_never_passes_as_returned(self):
        case = self.case()
        output = self.project(case, terminated=False)
        self.assertEqual(output["status"], "error")
        self.assertTrue(output["operational_failure"])
        self.assertIsNone(output["final_asset_ids"])
        result = independent.validate_saved(*case, csv_for(case))
        self.assertEqual(result["unserved_users"], 1)
        self.assertFalse(result["complete_submission"])


if __name__ == "__main__":
    unittest.main()
