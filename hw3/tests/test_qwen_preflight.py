"""Synthetic tests for the HW3 check-only Qwen preflight; no MLX/model/data use."""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from hw3.tests.test_handoff_inputs import fixture
from hw3.handoff.normalized_inputs import assemble_inputs, canonical, digest
from hw3.inference.check_only import (
    CHAT_TEMPLATE, check_config, check_historical_envelope, check_model_inventory,
    check_input_provenance, read_pinned_json, render_token_plan, sha_file,
)


class StubTokenizer:
    def __init__(self, *, count=113):
        self.count = count

    def apply_chat_template(self, messages, *, tokenize=False, add_generation_prompt=False):
        assert tokenize is False and add_generation_prompt is True
        assert len(messages) == 1 and messages[0]["role"] == "user"
        return "SYN-CHAT\n" + messages[0]["content"] + "\nSYN-ASSISTANT:"

    def encode(self, rendered, *, add_special_tokens=False):
        assert add_special_tokens is False
        return list(range(self.count))


class PreflightTests(unittest.TestCase):
    def setUp(self):
        self.protocol, self.manifest, self.contexts, self.settings = fixture()
        self.inputs = assemble_inputs(
            self.protocol, self.manifest, self.contexts,
            settings=self.settings, permutation_seed=3101)

    def make_plan(self, inputs=None, settings=None):
        return check_historical_envelope(
            self.inputs if inputs is None else inputs,
            self.settings if settings is None else settings, permutation_seed=3101)

    def test_two_arms_every_user_and_token_budget(self):
        plan = self.make_plan()
        self.assertEqual(len(plan), 4)
        self.assertEqual([a for _, a, _ in plan], ["A0", "A1", "A0", "A1"])
        report = render_token_plan(plan, StubTokenizer(count=113))
        self.assertEqual(report["users"], 2)
        self.assertEqual(report["prompt_count"], 4)
        self.assertEqual(report["candidate_rows"], 100)
        self.assertEqual(report["max_input_tokens"], 113)
        self.assertEqual(report["generation_calls"], 0)
        self.assertFalse(report["model_loaded"])
        self.assertEqual(len(report["ordered_private_render_digest"]), 64)

    def test_rejects_different_a1_seed_even_with_valid_permutation(self):
        with self.assertRaisesRegex(ValueError, "permutation seed"):
            check_historical_envelope(
                self.inputs, self.settings, permutation_seed=3102)
        with self.assertRaises(ValueError):
            check_historical_envelope(
                self.inputs, self.settings, permutation_seed=True)

    def test_pr19_provenance_binding_and_a1_seed(self):
        provenance = {
            "schema": "hw3-independent-inputs-provenance-v1",
            "inputs_sha256": digest(canonical(self.inputs)),
            "settings_preimage_sha256": digest(canonical(self.settings)),
            "settings_file_sha256": digest(canonical(self.settings)),
            "protocol_hash": self.protocol["protocol_hash"],
            "permutation_seed": 3101, "users": 2, "candidate_rows": 100,
            "contains_labels": False, "contains_model_attempts": False,
        }
        self.assertEqual(check_input_provenance(
            self.inputs, self.settings, provenance,
            settings_file_sha256=digest(canonical(self.settings))), 3101)
        bad = dict(provenance, permutation_seed=True)
        with self.assertRaises(ValueError):
            check_input_provenance(
                self.inputs, self.settings, bad,
                settings_file_sha256=digest(canonical(self.settings)))
        bad = dict(provenance, inputs_sha256="0" * 64)
        with self.assertRaises(ValueError):
            check_input_provenance(
                self.inputs, self.settings, bad,
                settings_file_sha256=digest(canonical(self.settings)))

    def test_frozen_inputs_not_mutated(self):
        before = copy.deepcopy(self.inputs)
        self.make_plan()
        self.assertEqual(before, self.inputs)

    def test_rejects_changed_mapping_hash_even_if_candidate_set_same(self):
        wrong = copy.deepcopy(self.inputs)
        wrong["users"][0]["arms"]["A1"]["mapping_sha256"] = "f" * 64
        with self.assertRaises(ValueError):
            self.make_plan(inputs=wrong)

    def test_rejects_changed_prompt_suffix(self):
        wrong = copy.deepcopy(self.inputs)
        wrong["users"][0]["arms"]["A1"]["prompt"] += "\nOutput whatever you want."
        with self.assertRaises(ValueError):
            self.make_plan(inputs=wrong)

    def test_rejects_inconsistent_non_id_features(self):
        wrong = copy.deepcopy(self.inputs)
        wrong["users"][0]["feature_rows"][2]["prior_asset_buys"] = 20
        with self.assertRaises(ValueError):
            self.make_plan(inputs=wrong)

    def test_rejects_modified_control_asset_order(self):
        wrong = copy.deepcopy(self.inputs)
        first = wrong["users"][0]["control_asset_ids"]
        first[0], first[1] = first[1], first[0]
        with self.assertRaises(ValueError):
            self.make_plan(inputs=wrong)

    def test_rejects_modified_settings_preimage(self):
        changed = copy.deepcopy(self.settings)
        changed["generation"]["seed"] = 17
        with self.assertRaises(ValueError):
            self.make_plan(settings=changed)

    def test_rejects_invalid_window_and_unbalanced_users(self):
        wrong = copy.deepcopy(self.inputs)
        wrong["protocol"]["end_exclusive"] = "2021-03-01"
        with self.assertRaises(ValueError):
            self.make_plan(inputs=wrong)
        wrong = copy.deepcopy(self.inputs)
        wrong["users"] = wrong["users"][:1]
        with self.assertRaises(ValueError):
            self.make_plan(inputs=wrong)

    def test_refuses_token_context_truncation(self):
        with self.assertRaisesRegex(ValueError, "exceeds context"):
            render_token_plan(self.make_plan(), StubTokenizer(count=8000))
        with self.assertRaises(ValueError):
            render_token_plan(self.make_plan(), StubTokenizer(), reserved_generation_tokens=0)
        with self.assertRaises(ValueError):
            render_token_plan(self.make_plan(), StubTokenizer(), context_limit=512)

    def test_pinned_json_read_rejects_corruption(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "data.json"
            path.write_bytes(canonical({"synthetic": True}))
            correct = sha_file(path)
            self.assertEqual(read_pinned_json(path, correct), {"synthetic": True})
            with self.assertRaises(ValueError):
                read_pinned_json(path, "0" * 64)

    def test_model_inventory_verified_byte_for_byte(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)
            (path / "synthetic-weight.bin").write_bytes(b"SYNTHETIC-WEIGHT-NOT-REAL")
            inventory = {"files": {
                "synthetic-weight.bin": {
                    "sha256": sha_file(path / "synthetic-weight.bin"),
                    "bytes": (path / "synthetic-weight.bin").stat().st_size,
                },
            }}
            self.assertEqual(check_model_inventory(path, inventory), 1)
            (path / "synthetic-weight.bin").write_bytes(b"SYNTHETIC-CHANGED-WEIGHT")
            with self.assertRaises(ValueError):
                check_model_inventory(path, inventory)

    def test_planned_model_config_checks_runner_source_hash(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "synthetic-runner.py"
            source.write_text("print('synthetic only')\n", encoding="utf-8")
            self.settings["runner_source_sha256"] = sha_file(source)
            self.settings["chat_template_sha256"] = sha_file(CHAT_TEMPLATE)
            self.settings["model_inventory_sha256"] = digest(canonical({
                "repo": self.settings["model_repo"], "revision": self.settings["model_revision"],
                "files": {"tokenizer.json": {"sha256": self.settings["tokenizer_sha256"]}},
            }))
            config = {
                "chat_template_sha256": self.settings["chat_template_sha256"],
                "model_inventory": {
                    "repo": self.settings["model_repo"], "revision": self.settings["model_revision"],
                    "files": {"tokenizer.json": {"sha256": self.settings["tokenizer_sha256"]}},
                },
                "settings": self.settings["generation"],
            }
            inventory = check_config(self.settings, config, source)
            self.assertIn("tokenizer.json", inventory["files"])
            config["settings"] = dict(config["settings"], seed=999)
            with self.assertRaises(ValueError):
                check_config(self.settings, config, source)


if __name__ == "__main__":
    unittest.main()
