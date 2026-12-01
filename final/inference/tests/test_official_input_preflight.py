"""Invented-only tests for read-only official-input alias preflight."""
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from final.inference import official_input_preflight as audit


def fake_context(n=3):
    ids = [f"SYN_ASSET_{i:03d}" for i in range(50)]
    users = [f"SYN_USER_{i:03d}" for i in range(n)]
    bundle = SimpleNamespace(
        users=users,
        entries=[{"candidate_ids": list(ids)} for _ in users],
        controls=[{"control_top10": list(reversed(ids))[:10]} for _ in users],
        inventory_sha256=audit.INVENTORY_SHA256,
        validation={"feature_rows": n * 50, "control_orders": n},
    )
    def prepare(_bundle, index):
        aliases = tuple(f"C{i:02d}" for i in range(1, 51))
        return {
            "aliases": aliases,
            "inverse": dict(zip(aliases, ids)),
            "control_top10": tuple(reversed(ids))[:10],
            "prompt": 'Rank C01..C50 using numerical features only',
            "mapping_sha256": "a" * 64,
            "prompt_sha256": "b" * 64,
        }
    return bundle, prepare


class OfficialInputPreflightTests(unittest.TestCase):
    def setUp(self):
        self.bundle, self.prepare = fake_context()
        p = patch.object(audit, "load_verified_bundle", return_value=self.bundle)
        self.loader = p.start()
        self.addCleanup(p.stop)
        p = patch.object(audit, "prepare_user", side_effect=self.prepare)
        self.prepare_mock = p.start()
        self.addCleanup(p.stop)

    def test_single_user_audit_is_input_only(self):
        result = audit.preflight("/private/invented", user_index=0)
        self.loader.assert_called_once_with("/private/invented", audit.INVENTORY_SHA256)
        self.prepare_mock.assert_called_once_with(self.bundle, 0)
        self.assertEqual(result["prepared_users"], 1)
        self.assertEqual(result["model_calls"], 0)
        self.assertEqual(result["prediction_rows_written"], 0)
        self.assertEqual(result["method_label_proposed"], "final_qwen3_feature_only")
        self.assertNotIn("SYN_USER_", str(result))
        self.assertNotIn("SYN_ASSET_", str(result))
        self.assertNotIn("/private", str(result))

    def test_all_users_audits_every_mapping_without_output_ids(self):
        result = audit.preflight("/invented", all_users=True)
        self.assertEqual(result["prepared_users"], 3)
        self.assertEqual(self.prepare_mock.call_count, 3)
        self.assertEqual(len(result["ordered_view_digests_sha256"]), 64)
        self.assertEqual(result["first_prepared_index"], 0)

    def test_rejects_invalid_index(self):
        for idx in (-1, 3, True, "0"):
            with self.subTest(idx=idx), self.assertRaises(ValueError):
                audit.preflight("/invented", user_index=idx)

    def test_rejects_tampered_inverse_mapping(self):
        def swapped(bundle, index):
            prepared = self.prepare(bundle, index)
            prepared["inverse"] = dict(prepared["inverse"])
            prepared["inverse"]["C01"] = "SYN_ASSET_999"
            return prepared
        self.prepare_mock.side_effect = swapped
        with self.assertRaisesRegex(ValueError, "Alias/original"):
            audit.preflight("/invented")

    def test_rejects_original_id_exposure_in_prompt(self):
        def leaks(bundle, index):
            prepared = self.prepare(bundle, index)
            prepared["prompt"] += ' "SYN_ASSET_000"'
            return prepared
        self.prepare_mock.side_effect = leaks
        with self.assertRaisesRegex(ValueError, "Alias/original"):
            audit.preflight("/invented")

    def test_validator_error_stops_before_user_preparation(self):
        self.loader.side_effect = ValueError("invented wrong bundle hash")
        with self.assertRaisesRegex(ValueError, "wrong bundle hash"):
            audit.preflight("/invented")
        self.prepare_mock.assert_not_called()


if __name__ == "__main__":
    unittest.main()
