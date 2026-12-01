"""Minimum A0 launch-gate and frozen-policy tests; no model/data is opened."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from final.inference import official_a0_live as live
from final.inference import official_one_user_runner as gate


class OfficialA0LiveReadinessTests(unittest.TestCase):
    def test_confirmed_policy_bytes_and_contract(self):
        policy_path = (
            Path(__file__).resolve().parents[1]
            / "policies" / "official_a0_policy_v1.json"
        )
        self.assertEqual(live.file_sha256(policy_path),
                         live.PINNED_POLICY_FILE_SHA256)
        policy = live.checked_policy_file(policy_path)
        self.assertEqual(policy["method_label"], "final_qwen3_feature_only")
        self.assertEqual(policy["status"], "jointly_confirmed")
        self.assertTrue(policy["require_eos"])
        self.assertEqual(policy["operational_failure"], "unserved")
        self.assertEqual(policy["recovery"], "single_attempt_no_retry")
        self.assertNotIn("execution_authorized", policy)

    def test_single_user_real_gateway_defaults_to_refusal(self):
        self.assertEqual(
            gate.REVIEWED_RUN_AUTHORIZATION_REF,
            "owner-chat-explicit-a0-one-and-500-2026-12-01",
        )
        self.assertEqual(gate.REVIEWED_POLICY_FILE_SHA256,
                         live.PINNED_POLICY_FILE_SHA256)
        self.assertEqual(gate.REVIEWED_SNAPSHOT_FILE_MANIFEST_SHA256,
                         live.PINNED_MODEL_INVENTORY_SHA256)
        with patch.object(gate, "read_verified_model_view",
                          side_effect=AssertionError("data must not open")) as reader:
            with self.assertRaisesRegex(PermissionError, "do not match reviewed authorization"):
                gate.launch_one_real(
                    bundle_dir="/no-inputs", mappings_path="/no-mapping",
                    policy_path="/no-policy", output_dir="/no-output",
                    snapshot="/no-model", model_inventory_path="/no-inventory",
                    snapshot_manifest_sha256=live.PINNED_MODEL_INVENTORY_SHA256,
                    authorization_reference="policy-does-not-authorize-execution",
                )
            reader.assert_not_called()

    def test_wiring_also_refuses_outside_main_entrypoint(self):
        with patch.object(
            gate, "require_real_approval",
            side_effect=PermissionError("approval absent"),
        ) as authorization:
            with patch.object(
                live, "read_verified_model_view",
                side_effect=AssertionError("must not read input"),
            ) as reader:
                with self.assertRaisesRegex(PermissionError, "approval absent"):
                    live.execute_pinned_one(
                        bundle_dir="/no-inputs", mappings_path="/no-mapping",
                        policy_path="/no-policy", output_dir="/no-output",
                        snapshot="/no-model", model_inventory_path="/no-inventory",
                        authorization_reference="not-approved",
                    )
                authorization.assert_called_once()
                reader.assert_not_called()

    def test_policy_alone_never_counted_as_run_authorization(self):
        policy_path = (Path(__file__).resolve().parents[1]
                       / "policies" / "official_a0_policy_v1.json")
        policy = json.loads(policy_path.read_text())
        self.assertEqual(policy["confirmation_reference"],
                         live.PINNED_POLICY_CONFIRMATION)
        self.assertNotEqual(policy["confirmation_reference"],
                            gate.REVIEWED_RUN_AUTHORIZATION_REF)


if __name__ == "__main__":
    unittest.main()
