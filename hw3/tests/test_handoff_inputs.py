"""Synthetic-only normalized input handoff tests. Never opens FAR-Trans datasets."""
import copy
import hashlib
import json
import unittest

from hw2.ranking.scoring import rank_top10
from hw3.handoff.normalized_inputs import (
    INPUT_SCHEMA, SETTINGS_SCHEMA, assemble_inputs, canonical, digest
)


def fixture(*, asset_codes=None):
    assets = asset_codes or [f"SYN-ASSET-{i:03d}" for i in range(60)]
    users = ["SYN-USER-A", "SYN-USER-B"]
    protocol = {
        "schema": "fkn-hw3-development-window-v1",
        "cutoff": "2021-03-01", "end_exclusive": "2021-04-01",
        "users": users, "eligible_assets": sorted(assets),
        "candidate_count": 50, "k": 10, "exclude_seen": False,
    }
    protocol["protocol_hash"] = hashlib.sha256(json.dumps(
        protocol, sort_keys=True).encode()).hexdigest()
    entries, contexts = [], []
    for ui, uid in enumerate(users):
        selected = sorted(assets)[ui:ui + 50]
        rows = [
            {"candidate_id": aid, "prior_asset_buys": i % 6,
             "category_affinity": round(i / 50, 6),
             "normalized_popularity": round((50 - i) / 50, 6)}
            for i, aid in enumerate(selected)
        ]
        entries.append({"user_id": uid, "candidate_ids": selected, "feature_rows": rows})
        contexts.append({"user_id": uid, "candidate_assets": [{"id": a} for a in selected]})
    manifest = {"cutoff_exclusive": "2021-03-01", "protocol_hash": protocol["protocol_hash"],
                "users": entries}
    settings = {
        "schema": SETTINGS_SCHEMA, "model_repo": "SYN-only-frozen-model",
        "model_revision": "SYN-only-version",
        "model_inventory_sha256": "1" * 64, "tokenizer_sha256": "2" * 64,
        "chat_template_sha256": "3" * 64, "runner_source_sha256": "4" * 64,
        "python_version": "3.10.11",
        "generation": {"temperature": 0.0, "max_tokens": 512, "seed": 0},
    }
    return protocol, manifest, contexts, settings


class NormalizedInputTests(unittest.TestCase):
    def setUp(self):
        self.protocol, self.manifest, self.contexts, self.settings = fixture()

    def create(self, **overrides):
        return assemble_inputs(
            overrides.get("protocol", self.protocol),
            overrides.get("manifest", self.manifest),
            overrides.get("contexts", self.contexts),
            settings=overrides.get("settings", self.settings),
            permutation_seed=overrides.get("permutation_seed", 3101))

    def test_schema_frozen_users_and_same_control(self):
        doc = self.create()
        self.assertEqual(doc["schema"], INPUT_SCHEMA)
        self.assertEqual(doc["protocol"]["users"], self.protocol["users"])
        self.assertEqual(len(doc["users"]), 2)
        for entry, original in zip(doc["users"], self.manifest["users"]):
            self.assertEqual(entry["candidate_ids"], original["candidate_ids"])
            self.assertEqual(entry["feature_rows"], original["feature_rows"])
            self.assertEqual(entry["control_asset_ids"],
                             rank_top10(original["candidate_ids"], original["feature_rows"]))
            self.assertEqual(set(entry["arms"]), {"A0", "A1"})
            self.assertEqual(entry["arms"]["A0"]["candidate_ids"], entry["arms"]["A1"]["candidate_ids"])
            self.assertEqual(entry["arms"]["A0"]["settings_sha256"],
                             entry["arms"]["A1"]["settings_sha256"])
            self.assertNotEqual(entry["arms"]["A0"]["mapping_sha256"],
                                entry["arms"]["A1"]["mapping_sha256"])

    def test_exact_prompt_pair_non_id_parity(self):
        doc = self.create()
        for entry in doc["users"]:
            a0, a1 = (entry["arms"][arm] for arm in ("A0", "A1"))
            self.assertEqual(a0["aliases_by_position"], [f"C{i:02d}" for i in range(1, 51)])
            self.assertEqual(set(a0["aliases_by_position"]), set(a1["aliases_by_position"]))
            self.assertEqual([r[1:] for r in json.loads(a0["feature_payload"].split("Rows:\n")[1])],
                             [r[1:] for r in json.loads(a1["feature_payload"].split("Rows:\n")[1])])
            self.assertEqual(a0["prompt"][len(a0["feature_payload"]):],
                             a1["prompt"][len(a1["feature_payload"]):])
            self.assertFalse(any(c in a0["prompt"] for c in entry["candidate_ids"]))
        self.assertEqual(len(digest(canonical(doc))), 64)

    def test_does_not_mutate_history_or_settings(self):
        before = copy.deepcopy((self.protocol, self.manifest, self.contexts, self.settings))
        self.create()
        self.assertEqual((self.protocol, self.manifest, self.contexts, self.settings), before)

    def test_rejects_protocol_hash_mutation(self):
        altered = copy.deepcopy(self.protocol)
        altered["users"] = list(reversed(altered["users"]))
        with self.assertRaises(ValueError):
            self.create(protocol=altered)

    def test_rejects_invalid_historical_window_with_valid_hash(self):
        for start, end in (("2021-02-30", "2021-04-01"),
                           ("2021-3-1", "2021-04-01"),
                           (None, "2021-04-01"),
                           ("2021-03-01", "2021-03-01"),
                           ("2021-04-01", "2021-03-01")):
            with self.subTest(cutoff=start, end_exclusive=end):
                protocol = copy.deepcopy(self.protocol)
                protocol.update(cutoff=start, end_exclusive=end)
                del protocol["protocol_hash"]
                protocol["protocol_hash"] = digest(json.dumps(protocol, sort_keys=True).encode())
                manifest = copy.deepcopy(self.manifest)
                manifest.update(protocol_hash=protocol["protocol_hash"], cutoff_exclusive=start)
                with self.assertRaises(ValueError):
                    self.create(protocol=protocol, manifest=manifest)

    def test_rejects_reordered_candidates_or_wrong_features(self):
        contexts = copy.deepcopy(self.contexts)
        contexts[0]["candidate_assets"][0], contexts[0]["candidate_assets"][1] = (
            contexts[0]["candidate_assets"][1], contexts[0]["candidate_assets"][0])
        with self.assertRaises(ValueError):
            self.create(contexts=contexts)
        manifest = copy.deepcopy(self.manifest)
        manifest["users"][0]["feature_rows"][0]["category_affinity"] = 0.1234567
        with self.assertRaises(ValueError):
            self.create(manifest=manifest)

    def test_rejects_incomplete_or_fake_settings(self):
        settings = copy.deepcopy(self.settings)
        del settings["model_inventory_sha256"]
        with self.assertRaises(ValueError):
            self.create(settings=settings)
        settings = copy.deepcopy(self.settings)
        settings["chat_template_sha256"] = "not-a-real-hash"
        with self.assertRaises(ValueError):
            self.create(settings=settings)
        with self.assertRaises(ValueError):
            self.create(permutation_seed=True)

    def test_control_namespace_collision_still_asset_space(self):
        codes = [f"C{i:02d}" for i in range(1, 51)] + [f"A{i:02d}" for i in range(10)]
        p, m, ctx, s = fixture(asset_codes=codes)
        doc = assemble_inputs(p, m, ctx, settings=s, permutation_seed=3101)
        for row in doc["users"]:
            self.assertTrue(set(row["control_asset_ids"]) <= set(row["candidate_ids"]))
            self.assertEqual(row["control_asset_ids"],
                             rank_top10(row["candidate_ids"], row["feature_rows"]))
            # No alias mapping is applied to fallback IDs, even when asset IDs look like C01.
            self.assertTrue(all(type(x) is str for x in row["control_asset_ids"]))


if __name__ == "__main__":
    unittest.main()
