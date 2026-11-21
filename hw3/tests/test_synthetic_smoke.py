"""Synthetic-only contract tests; NEVER loads MLX or performs inference."""
from __future__ import annotations

import contextlib
import copy
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from hw3.handoff.normalized_inputs import assemble_inputs, canonical, digest
from hw3.tests.test_handoff_inputs import fixture
from hw3.inference import synthetic_smoke as smoke


def synthetic_inputs():
    # A single invented user and exactly the 50 fixed invented assets.
    p, m, contexts, s = fixture(asset_codes=smoke.SYN_ASSETS + ["Z-OUTSIDE-UNUSED"])
    p["users"] = [smoke.SYN_USER]
    p["eligible_assets"] = list(smoke.SYN_ASSETS)
    del p["protocol_hash"]
    p["protocol_hash"] = hashlib.sha256(json.dumps(p, sort_keys=True).encode()).hexdigest()
    m["protocol_hash"] = p["protocol_hash"]
    m["users"] = [m["users"][0]]
    m["users"][0]["user_id"] = smoke.SYN_USER
    contexts = [contexts[0]]
    contexts[0]["user_id"] = smoke.SYN_USER
    normalized = assemble_inputs(p, m, contexts, settings=s, permutation_seed=3101)
    provenance = {
        "schema": "hw3-independent-inputs-provenance-v1",
        "inputs_sha256": digest(canonical(normalized)),
        "settings_preimage_sha256": digest(canonical(s)),
        "settings_file_sha256": digest(canonical(s)),
        "protocol_hash": p["protocol_hash"],
        "permutation_seed": 3101, "users": 1, "candidate_rows": 50,
        "contains_labels": False, "contains_model_attempts": False,
    }
    return normalized, provenance


class SyntheticSmokeSafetyTests(unittest.TestCase):
    def setUp(self):
        self.inputs, self.provenance = synthetic_inputs()

    def test_fixed_synthetic_one_user_and_pool_accepted(self):
        smoke.verify_synthetic_scope(self.inputs, self.provenance)
        self.assertEqual(self.inputs["protocol"]["users"], [smoke.SYN_USER])
        self.assertEqual(self.inputs["users"][0]["candidate_ids"], smoke.SYN_ASSETS)

    def test_refuse_second_user_or_real_user(self):
        broken = copy.deepcopy(self.inputs)
        broken["protocol"]["users"] += ["SYN-USER-MLX-SMOKE-002"]
        with self.assertRaises(ValueError): smoke.verify_synthetic_scope(broken, self.provenance)
        broken = copy.deepcopy(self.inputs)
        broken["users"][0]["user_id"] = "REAL-USER"
        with self.assertRaises(ValueError): smoke.verify_synthetic_scope(broken, self.provenance)

    def test_refuse_non_synthetic_or_reordered_asset(self):
        broken = copy.deepcopy(self.inputs)
        broken["users"][0]["candidate_ids"][0] = "REAL-ASSET"
        with self.assertRaises(ValueError): smoke.verify_synthetic_scope(broken, self.provenance)
        broken = copy.deepcopy(self.inputs)
        broken["users"][0]["candidate_ids"].reverse()
        with self.assertRaises(ValueError): smoke.verify_synthetic_scope(broken, self.provenance)

    def test_refuse_wrong_protocol_asset_universe(self):
        broken = copy.deepcopy(self.inputs)
        broken["protocol"]["eligible_assets"] += ["EXTRA"]
        with self.assertRaises(ValueError): smoke.verify_synthetic_scope(broken, self.provenance)
        broken = copy.deepcopy(self.inputs)
        broken["protocol"]["candidate_count"] = 51
        with self.assertRaises(ValueError): smoke.verify_synthetic_scope(broken, self.provenance)

    def test_refuse_arm_or_provenance_data_mismatch(self):
        broken = copy.deepcopy(self.inputs)
        broken["users"][0]["arms"]["A1"]["candidate_ids"][0] = "OTHER-ASSET"
        with self.assertRaises(ValueError): smoke.verify_synthetic_scope(broken, self.provenance)
        bad = dict(self.provenance, contains_labels=True)
        with self.assertRaises(ValueError): smoke.verify_synthetic_scope(self.inputs, bad)
        bad = dict(self.provenance, candidate_rows=100)
        with self.assertRaises(ValueError): smoke.verify_synthetic_scope(self.inputs, bad)

    def test_two_bundles_must_be_one_pair_only(self):
        bundles = [
            {"user_id": smoke.SYN_USER, "arm": arm, "candidate_ids": list(smoke.SYN_ASSETS)}
            for arm in ("A0", "A1")
        ]
        smoke.verify_two_bundles(bundles)
        with self.assertRaises(ValueError): smoke.verify_two_bundles(bundles[:1])
        with self.assertRaises(ValueError): smoke.verify_two_bundles(bundles + [bundles[0]])
        with self.assertRaises(ValueError): smoke.verify_two_bundles(list(reversed(bundles)))

    def arguments(self):
        return [
            "--inputs", "SYN-inputs.json", "--inputs-sha256", "a" * 64,
            "--settings-preimage", "SYN-settings.json", "--settings-preimage-sha256", "b" * 64,
            "--input-provenance", "SYN-provenance.json", "--input-provenance-sha256", "c" * 64,
            "--model-dir", "SYN-model",
        ]

    def fake_scope(self):
        contract = {"source_sha256": {"source": "0" * 64}}
        bundles = [
            {"user_id": smoke.SYN_USER, "arm": arm, "candidate_ids": list(smoke.SYN_ASSETS)}
            for arm in ("A0", "A1")
        ]
        return {}, contract, bundles, {"users": 1, "candidate_rows": 50,
                                        "generation_calls": 0, "model_loaded": False}

    def test_default_only_checks_never_executes(self):
        stream = io.StringIO()
        with patch.object(smoke, "check_scope", return_value=self.fake_scope()) as check, \
             patch.object(smoke.runner, "execute") as execute, \
             patch.object(smoke.runner, "private_run_path") as path_guard, \
             contextlib.redirect_stdout(stream):
            smoke.main(self.arguments())
        check.assert_called_once()
        execute.assert_not_called()
        path_guard.assert_not_called()
        output = json.loads(stream.getvalue())
        self.assertEqual(output["generation_calls"], 0)
        self.assertFalse(output["model_loaded"])
        self.assertNotIn(smoke.SYN_USER, stream.getvalue())

    def test_execution_without_explicit_double_opt_in_refused_early(self):
        variants = [
            self.arguments() + ["--execute-synthetic-pair"],
            self.arguments() + ["--execute-synthetic-pair", "--run-dir", "outputs/fake"],
            self.arguments() + ["--execute-synthetic-pair", "--acknowledge", smoke.APPROVAL],
            self.arguments() + ["--run-dir", "outputs/fake"],
            self.arguments() + ["--acknowledge", smoke.APPROVAL],
        ]
        with patch.object(smoke, "check_scope") as check, \
             patch.object(smoke.runner, "execute") as execute, \
             contextlib.redirect_stderr(io.StringIO()):
            for argv in variants:
                with self.subTest(argv=argv), self.assertRaises(SystemExit) as exc:
                    smoke.main(argv)
                self.assertEqual(exc.exception.code, 2)
        check.assert_not_called()
        execute.assert_not_called()

    def test_summary_never_reveals_raw_tokens_ids_or_prompts(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            native = {"schema": "hw3-native-attempts-v1", "records": [
                {"status": "returned", "native_complete": True, "raw_valid": True,
                 "fallback": None, "result": {"raw_text": "SECRET-SYNTHETIC-RAW"}},
                {"status": "error", "native_complete": False, "raw_valid": False,
                 "fallback": "deterministic_control", "result": {"raw_text": "ANOTHER-RAW"}},
            ]}
            (directory / "attempts-native.json").write_bytes(canonical(native))
            (directory / "attempts-normalized.json").write_bytes(canonical({"synthetic": True}))
            summary = smoke.summarize_private_native(directory)
            self.assertEqual(summary["attempts_recorded"], 2)
            self.assertEqual(summary["statuses"], {"returned": 1, "error": 1})
            self.assertEqual(summary["proposed_raw_valid_count"], 1)
            self.assertEqual(summary["control_fallback_count"], 1)
            self.assertNotIn("SECRET", json.dumps(summary))
            self.assertNotIn("ANOTHER-RAW", json.dumps(summary))

    def test_complete_generation_dispatch_is_two_attempt_opt_in_only(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            def fake_execute(dest, config, contract, bundles, model_dir):
                self.assertEqual(len(bundles), 2)
                self.assertEqual([b["arm"] for b in bundles], ["A0", "A1"])
                self.assertEqual(contract["synthetic_smoke_scope"]["user_count"], 1)
                dest.mkdir(parents=True, exist_ok=False)
                (dest / "attempts-native.json").write_bytes(canonical({
                    "records": [
                        {"status": "returned", "native_complete": True, "raw_valid": True, "fallback": None},
                        {"status": "truncated", "native_complete": False, "raw_valid": False,
                         "fallback": "deterministic_control"},
                    ]
                }))
                (dest / "attempts-normalized.json").write_bytes(canonical({"synthetic": True}))
            # Stub preflight in this test; no model/worker is invoked.
            fake_contract = {"source_sha256": {}, "synthetic_smoke_scope": {"user_count": 1}}
            fake_bundles = [
                {"user_id": smoke.SYN_USER, "arm": arm, "candidate_ids": list(smoke.SYN_ASSETS)}
                for arm in ("A0", "A1")
            ]
            stdout = io.StringIO()
            args = (self.arguments() +
                    ["--execute-synthetic-pair", "--acknowledge", smoke.APPROVAL,
                     "--run-dir", str(directory / "smoke")])
            with patch.object(smoke, "check_scope",
                              return_value=({}, fake_contract, fake_bundles, {})), \
                 patch.object(smoke.runner, "private_run_path", return_value=directory / "smoke"), \
                 patch.object(smoke.runner, "execute", side_effect=fake_execute) as execute, \
                 contextlib.redirect_stdout(stdout):
                smoke.main(args)
            execute.assert_called_once()
            output = json.loads(stdout.getvalue())
            self.assertEqual(output["attempts_recorded"], 2)
            self.assertTrue(output["not_an_evaluation"])
            self.assertNotIn(smoke.SYN_USER, stdout.getvalue())


if __name__ == "__main__":
    unittest.main()
