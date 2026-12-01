"""Invented-only P1 regression: seal real-path native bytes before projection.

No MLX/model, official user inputs, network, or scoring is used.
"""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from final.inference import official_a0_live as live
from final.inference.tests.test_official_pr37_bridge import (
    native_outcome, prepared_from_case,
)
from individual.xiayuqi.final_integration.test_saved_acceptance import invented_case


class FakeNativeExecutor:
    calls = 0

    def run(self, state_path, identity, snapshot, prompt, timeout):
        type(self).calls += 1
        return native_outcome(identity, raw='["C01","C02","C03","C04","C05","C06","C07","C08","C09","C10"]')


class SingleUserNativeEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case = invented_case()

    def test_native_sidecar_is_sealed_before_rejected_projection(self):
        document, mappings, policy, _config, _attempts = self.case
        prepared = prepared_from_case(self.case, index=0)
        mapping = mappings["users"][0]
        prepared.update(
            inventory_sha256=live.INVENTORY_SHA256,
            prompt="Invented alias-only three-feature input",
            prompt_sha256="a" * 64,
        )
        with TemporaryDirectory() as directory:
            root = Path(directory)
            mapping_path = root / "synthetic-mapping.json"
            mapping_path.write_text("{}")
            destination = root / "official-one-native-projection"
            FakeNativeExecutor.calls = 0
            real_policy = dict(policy)
            real_policy.update(status="jointly_confirmed",
                               method_label=live.METHOD_PROPOSED)
            summary = {
                "snapshot_revision": live.PINNED_SNAPSHOT_REVISION,
                "file_count": 9,
                "total_bytes": 8060896617,
                "inventory_file_sha256": live.PINNED_MODEL_INVENTORY_SHA256,
            }
            with (
                patch.object(live, "PRIVATE_ROOT", root),
                patch.object(live, "checked_policy_file", return_value=real_policy),
                patch.object(live, "verify_snapshot_bytes", return_value=summary),
                patch.object(live, "read_verified_model_view",
                             return_value=(prepared, mapping, {"users": 500})),
                patch.object(live, "strict_load",
                             return_value={"input_manifest_sha256": "b" * 64}),
                patch.object(live, "source_byte_pins",
                             return_value={"invented_source": "c" * 64}),
                patch.object(live.independent, "check_config"),
                patch.object(live, "Executor", FakeNativeExecutor),
                patch.object(live, "normalize_attempt",
                             side_effect=ValueError("invented projection rejection")),
            ):
                with self.assertRaisesRegex(ValueError, "invented projection rejection"):
                    live.execute_pinned_one(
                        bundle_dir="/invented",
                        mappings_path=mapping_path,
                        policy_path="/invented",
                        output_dir=destination,
                        snapshot="/invented",
                        model_inventory_path="/invented",
                        authorization_reference=(
                            "owner-chat-explicit-a0-one-and-500-2026-12-01"
                        ),
                        user_index=0,
                    )
            self.assertEqual(FakeNativeExecutor.calls, 1)
            native_path = destination / "native_outcome.json"
            receipt_path = destination / "receipt.json"
            self.assertTrue(native_path.is_file())
            receipt = json.loads(receipt_path.read_text())
            native_bytes = native_path.read_bytes()
            self.assertEqual(receipt["native_outcome_file_sha256"],
                             hashlib.sha256(native_bytes).hexdigest())
            self.assertEqual(receipt["stage"], "failed_closed_after_native")
            self.assertEqual(receipt["failure_type"], "ValueError")
            self.assertEqual(receipt["native_status"], "completed")
            self.assertTrue(receipt["termination_confirmed"])
            self.assertIsNotNone(receipt["finished_at"])
            self.assertFalse((destination / "a0_one_user_predictions.csv").exists())
            self.assertEqual(json.loads(native_bytes)["state"]["phase"], "finished")
            self.assertEqual(native_path.stat().st_mode & 0o777, 0o600)


if __name__ == "__main__":
    unittest.main()
