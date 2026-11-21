"""Synthetic tests for the HW3 check-only Qwen preflight; no MLX/model/data use."""
from __future__ import annotations

import copy
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

from hw3.tests.test_handoff_inputs import fixture
from hw3.handoff.normalized_inputs import assemble_inputs, canonical, digest
from hw3.inference.check_only import (
    CHAT_TEMPLATE, check_config, check_historical_envelope, check_model_inventory,
    check_input_provenance, read_pinned_json, render_token_plan, sha_file,
)
from hw3.inference import check_only


class StubTokenizer:
    def __init__(self, *, count=113):
        self.count = count

    def apply_chat_template(self, messages, *, tokenize=False, add_generation_prompt=False):
        assert tokenize is False and add_generation_prompt is True
        assert len(messages) == 1 and messages[0]["role"] == "user"
        return "SYN-CHAT\n" + messages[0]["content"] + "\nSYN-ASSISTANT:"

    def encode(self, rendered, *, add_special_tokens=False, truncation=False):
        assert add_special_tokens is False and truncation is False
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

    def test_explicit_no_truncation_and_exact_budget_boundary(self):
        class ExplicitTokenizer(StubTokenizer):
            def encode(self, rendered, *, add_special_tokens, truncation):
                self.asserted_no_truncation = truncation is False
                return super().encode(rendered, add_special_tokens=add_special_tokens,
                                      truncation=truncation)
        tokenizer = ExplicitTokenizer(count=7680)
        self.assertEqual(render_token_plan(self.make_plan(), tokenizer)["max_input_tokens"], 7680)
        self.assertTrue(tokenizer.asserted_no_truncation)
        with self.assertRaisesRegex(ValueError, "exceeds context"):
            render_token_plan(self.make_plan(), ExplicitTokenizer(count=7681))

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
            (path / "synthetic-weight.bin").write_bytes(b"X" * inventory["files"]["synthetic-weight.bin"]["bytes"])
            with self.assertRaisesRegex(ValueError, "checksum"):
                check_model_inventory(path, inventory)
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
            source.write_text("# changed synthetic source\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "source pin"):
                check_config(self.settings, config, source)
            source.write_text("print('synthetic only')\n", encoding="utf-8")
            config["settings"] = dict(config["settings"], seed=999)
            with self.assertRaises(ValueError):
                check_config(self.settings, config, source)

    def cli_fixture(self, root):
        """All files/settings below are synthetic; never use them for real users."""
        model = root / "model"
        model.mkdir()
        (model / "tokenizer.json").write_bytes(b"SYNTHETIC TOKENIZER")
        (model / "synthetic-weight.bin").write_bytes(b"NOT MODEL WEIGHTS")
        inventory = {"repo": self.settings["model_repo"], "revision": self.settings["model_revision"],
                     "files": {p.name: {"bytes": p.stat().st_size, "sha256": sha_file(p)}
                               for p in model.iterdir()}}
        runner = root / "runner.py"
        runner.write_text("# Synthetic source; never executed.\n", encoding="utf-8")
        settings = copy.deepcopy(self.settings)
        settings.update(python_version="3.12.12", model_inventory_sha256=digest(canonical(inventory)),
                        tokenizer_sha256=inventory["files"]["tokenizer.json"]["sha256"],
                        chat_template_sha256=sha_file(CHAT_TEMPLATE), runner_source_sha256=sha_file(runner))
        inputs = assemble_inputs(self.protocol, self.manifest, self.contexts,
                                 settings=settings, permutation_seed=3101)
        provenance = {"schema": "hw3-independent-inputs-provenance-v1",
                      "inputs_sha256": digest(canonical(inputs)),
                      "settings_preimage_sha256": digest(canonical(settings)),
                      "settings_file_sha256": digest(canonical(settings)),
                      "protocol_hash": self.protocol["protocol_hash"], "permutation_seed": 3101,
                      "users": 2, "candidate_rows": 100,
                      "contains_labels": False, "contains_model_attempts": False}
        config = {"python_version": "3.12.12", "packages": {p: "SYN-VERSION" for p in check_only.CORE_PACKAGES},
                  "model_inventory": inventory, "settings": settings["generation"],
                  "chat_template_sha256": settings["chat_template_sha256"], "eos_token_ids": [123]}
        config_path = root / "config.json"
        config_path.write_bytes(canonical(config))
        args = ["check-only", "--model-dir", str(model), "--runner-source", str(runner)]
        for option, value in (("inputs", inputs), ("settings-preimage", settings), ("input-provenance", provenance)):
            path = root / (option + ".json")
            path.write_bytes(canonical(value))
            args += ["--" + option, str(path), "--" + option + "-sha256", sha_file(path)]
        return args, config_path

    def run_synthetic_cli(self, args, config, *, env=None, version="3.12.12", package="SYN-VERSION", eos=123):
        tokenizer = StubTokenizer()
        tokenizer.chat_template = CHAT_TEMPLATE.read_text(encoding="utf-8")
        tokenizer.eos_token_id = eos
        factory = unittest.mock.Mock(return_value=tokenizer)
        module = types.ModuleType("transformers")
        module.AutoTokenizer = types.SimpleNamespace(from_pretrained=factory)
        stdout, stderr = io.StringIO(), io.StringIO()
        with patch.object(sys, "argv", args), patch.object(check_only, "MODEL_CONFIG", config), \
             patch.dict(os.environ, env or {"PYTHONHASHSEED": "0", "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"}), \
             patch.object(check_only.platform, "python_version", return_value=version), \
             patch.object(check_only.importlib.metadata, "version", return_value=package), \
             patch.dict(sys.modules, {"transformers": module, "mlx": None, "mlx_lm": None}), \
             contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            try:
                check_only.main()
            except SystemExit as exc:
                return exc.code, stdout.getvalue(), stderr.getvalue(), factory
        return 0, stdout.getvalue(), stderr.getvalue(), factory

    def test_synthetic_cli_no_model_generation_or_file_writes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            args, config = self.cli_fixture(root)
            before = {p.relative_to(root): sha_file(p) for p in root.rglob("*") if p.is_file()}
            code, stdout, stderr, factory = self.run_synthetic_cli(args, config)
            self.assertEqual((code, stderr), (0, ""))
            report = json.loads(stdout)
            self.assertEqual(report["generation_calls"], 0)
            self.assertFalse(report["model_loaded"])
            self.assertEqual(report["prompt_count"], 4)
            factory.assert_called_once_with(str((root / "model").resolve()),
                                            local_files_only=True, trust_remote_code=False)
            self.assertEqual(before, {p.relative_to(root): sha_file(p) for p in root.rglob("*") if p.is_file()})
            self.assertNotIn("SYN-USER", stdout)
            self.assertNotIn("SYN-ASSET", stdout)

    def test_synthetic_cli_rejects_offline_runtime_dependency_and_eos_mismatch(self):
        with tempfile.TemporaryDirectory() as temporary:
            args, config = self.cli_fixture(Path(temporary))
            for options in ({"env": {"PYTHONHASHSEED": "0", "HF_HUB_OFFLINE": "0", "TRANSFORMERS_OFFLINE": "1"}},
                            {"version": "3.10.11"}, {"package": "SYN-WRONG"}, {"eos": 999}):
                with self.subTest(options=options):
                    code, stdout, stderr, _ = self.run_synthetic_cli(args, config, **options)
                    self.assertEqual(code, 2)
                    self.assertEqual(stdout, "")
                    self.assertEqual(stderr, "HW3 preflight refused: pin, history, model or prompt mismatch.\n")

    def test_synthetic_cli_rejects_file_and_provenance_tampering(self):
        for name in ("inputs", "settings-preimage", "input-provenance", "repinned-wrong-seed"):
            with self.subTest(file=name), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                args, config = self.cli_fixture(root)
                if name == "repinned-wrong-seed":
                    path = root / "input-provenance.json"
                    provenance = json.loads(path.read_bytes())
                    provenance["permutation_seed"] = 3102
                    path.write_bytes(canonical(provenance))
                    args[args.index("--input-provenance-sha256") + 1] = sha_file(path)
                else:
                    path = root / (name + ".json")
                    path.write_bytes(path.read_bytes() + b"\n")
                code, stdout, stderr, factory = self.run_synthetic_cli(args, config)
                self.assertEqual(code, 2)
                self.assertEqual(stdout, "")
                self.assertNotIn(temporary, stderr)
                factory.assert_not_called()


if __name__ == "__main__":
    unittest.main()
