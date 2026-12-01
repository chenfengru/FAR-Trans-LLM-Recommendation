"""Invented-only mapping export checks; no real identifiers, models or scores."""
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from individual.xiayuqi.final_integration.fixture import canonical, digest
from final.inference.official_input_adapter import VerifiedOfficialInputs, INVENTORY_SHA256
from final.inference.official_mapping_export import (
    POLICY, SCHEMA, build_mapping_document, save_private,
)


def invented_bundle():
    users = [f"SYN_USER_{i:03d}" for i in range(500)]
    ids = [f"SYN_ASSET_{i:03d}" for i in range(50)]
    rows = [
        {"candidate_id": asset, "prior_asset_buys": i % 6,
         "category_affinity": .5, "normalized_popularity": .25}
        for i, asset in enumerate(ids)
    ]
    entries = [
        {"user_id": user, "candidate_ids": list(ids), "feature_rows": list(rows)}
        for user in users
    ]
    controls = [
        {"user_id": user, "control_order": list(ids[::-1]),
         "control_top10": list(ids[::-1][:10])}
        for user in users
    ]
    bundle = VerifiedOfficialInputs(
        INVENTORY_SHA256, tuple(users), tuple(entries), tuple(controls),
        "2021-09-01", {"feature_rows": 25000, "control_orders": 500},
    )
    manifest = {"schema": "fkn-final-original-asset-features-v1",
                "input_protocol_sha256": "a" * 64,
                "cutoff_exclusive": "2021-09-01", "users": entries}
    return bundle, manifest


class MappingExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle, cls.manifest = invented_bundle()
        cls.doc = build_mapping_document(cls.bundle, cls.manifest)

    def test_500_routes_match_yuqi_proposed_schema_and_order(self):
        doc = self.doc
        self.assertEqual(set(doc), {
            "schema", "input_inventory_sha256", "input_manifest_sha256",
            "policy", "users", "ordered_mappings_sha256",
        })
        self.assertEqual(doc["schema"], SCHEMA)
        self.assertEqual(doc["policy"], POLICY)
        self.assertEqual(doc["input_manifest_sha256"], digest(self.manifest))
        self.assertEqual(len(doc["users"]), 500)
        ordered = [{"user_id": u["user_id"], "mapping_sha256": u["mapping_sha256"]}
                   for u in doc["users"]]
        self.assertEqual(doc["ordered_mappings_sha256"], digest(ordered))

    def test_forward_inverse_seals_match_canonical_plus_lf(self):
        for route in (self.doc["users"][0], self.doc["users"][499]):
            self.assertEqual(set(route), {"user_id", "forward", "inverse", "mapping_sha256"})
            pairs = route["forward"]
            self.assertEqual(len(pairs), 50)
            self.assertEqual([p["alias"] for p in pairs],
                             [f"C{i:02d}" for i in range(1, 51)])
            self.assertEqual(route["mapping_sha256"], digest(pairs))
            self.assertEqual(route["inverse"],
                             {p["alias"]: p["asset_id"] for p in pairs})
            self.assertNotIn("SYN_USER_", str(route["mapping_sha256"]))

    def test_write_private_only_and_pin_actual_file_bytes(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            target = root / "official-model-mappings-v1.json"
            report = save_private(self.doc, target, private_root=root)
            raw = target.read_bytes()
            self.assertEqual(raw, canonical(self.doc))
            self.assertEqual(report["users"], 500)
            self.assertEqual(report["mappings_file_sha256"],
                             hashlib.sha256(raw).hexdigest())
            self.assertEqual(report["mappings_canonical_sha256"], digest(self.doc))
            self.assertEqual(report["model_calls"], 0)
            self.assertEqual(report["prediction_rows_written"], 0)
            self.assertNotIn("SYN_USER_", json.dumps(report))
            self.assertEqual(os.stat(target).st_mode & 0o777, 0o600)

    def test_overwrite_refused(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            target = root / "official-model-mappings-v1.json"
            save_private(self.doc, target, private_root=root)
            with self.assertRaises(FileExistsError):
                save_private(self.doc, target, private_root=root)

    def test_outside_private_root_refused(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            child = root / "private"
            child.mkdir()
            with self.assertRaises(ValueError):
                save_private(self.doc, root / "official-model-mappings-v1.json", private_root=child)

    def test_tampered_manifest_refused(self):
        corrupted = dict(self.manifest)
        corrupted["users"] = self.manifest["users"][:-1]
        with self.assertRaises(ValueError):
            build_mapping_document(self.bundle, corrupted)

    def test_nonvalidated_bundle_refused(self):
        with self.assertRaises(ValueError):
            build_mapping_document(None, self.manifest)


if __name__ == "__main__":
    unittest.main()
