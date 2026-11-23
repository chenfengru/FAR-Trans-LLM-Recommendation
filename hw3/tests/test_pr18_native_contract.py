"""Exercise native attempts against the independent evaluator's input checks."""
import copy
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from hw3.evaluation import checks
from hw3.handoff.normalized_inputs import canonical, digest
from hw3.inference.attempt_journal import Journal, WorkerFailure, drive
from hw3.inference.paired_worker import WorkerClient
from hw3.tests import test_paired_runner as native


class NativeContractTests(unittest.TestCase):
    GOOD = ("returned", True, True, None)
    ERROR = ("error", False, False, "error")

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = self.root / "run"
        self.inputs, self.contract, self.bundles, _ = native.plan(
            [f"C{i:02d}" for i in range(1, 51)] + ["Z-SYN-EXTRA"])
        checks.validate_inputs(self.inputs)

    def journal(self):
        return Journal(self.path, self.contract, self.bundles)

    def files(self):
        return {str(p.relative_to(self.path)): p.read_bytes()
                for p in self.path.rglob("*") if p.is_file() and not p.name.endswith(".lock")}

    def verify(self, expected):
        files = self.files()
        with self.journal() as journal:
            self.assertTrue(journal.completed)
            raw_native = files["attempts-native.json"]
            raw_normalized = files["attempts-normalized.json"]
            native_doc, normalized = map(checks.loads, (raw_native, raw_normalized))
            self.assertEqual(raw_native, journal.native_bytes())
            self.assertEqual(raw_normalized, checks.canonical(normalized))
            self.assertEqual(native_doc["contract_sha256"], digest(canonical(self.contract)))
            self.assertEqual(normalized["inputs_sha256"], checks.sha(checks.canonical(self.inputs)))
            paired = checks.validate_attempts(normalized, self.inputs)
            users = {u["user_id"]: u for u in self.inputs["users"]}
            self.assertEqual(set(paired), {(u, a) for u in users for a in ("A0", "A1")})
            self.assertEqual(len(native_doc["records"]), len(expected))
            for a in ("A0", "A1"):
                self.assertEqual(sum(arm == a for _, arm in paired), len(users))
            for index, (record, bundle, want) in enumerate(zip(native_doc["records"], self.bundles, expected)):
                u, a = bundle["user_id"], bundle["arm"]
                self.assertEqual((record["user_id"], record["arm"]), (u, a))
                self.assertEqual(record["identity"], bundle["identity"])
                self.assertEqual(record["attempt_number"], 1)
                self.assertFalse(record["repaired"])
                projected = paired[u, a]
                arm = users[u]["arms"][a]
                valid, reason, aliases = checks.classify_raw(projected, arm["aliases_by_position"])
                status, complete, expected_valid, expected_reason = want
                self.assertEqual(record["status"], status)
                self.assertEqual(record["native_complete"], complete)
                self.assertEqual(record["raw_valid"], expected_valid)
                self.assertEqual(projected["status"], status)
                self.assertEqual((valid, reason), (expected_valid, expected_reason))
                self.assertEqual(projected["raw_text"], record["result"]["raw_text"])
                assets = checks.inverse_valid(aliases, arm) if valid else users[u]["control_asset_ids"]
                self.assertEqual(record["final_asset_ids"], assets)
                self.assertEqual(record["fallback"], None if valid else "deterministic_control")
                self.assertEqual(record["spool"]["spool_sha256"], digest(files[f"raw/{index:06d}.jsonl"]))
            event = json.loads(files[sorted(p for p in files if p.startswith("events/"))[-1]])
            self.assertEqual(event["payload"]["native_sha256"], digest(raw_native))
        evidence = os.environ.get("HW3_SYNTHETIC_CONTRACT_EVIDENCE")
        if evidence:
            with Path(evidence).open("a") as stream:
                stream.write(json.dumps(dict(case=self.id(), hashes={p: digest(b) for p, b in files.items()}),
                                        sort_keys=True) + "\n")
        return normalized

    def case(self, want, **options):
        self.path = self.root / f"run-{len(list(self.root.iterdir()))}"
        with self.journal() as journal:
            drive(journal, lambda b, p: native.answer(b, p, **options))
        self.verify([want] * len(self.bundles))

    def test_A_stop_eos(self):
        self.case(self.GOOD)

    def test_B_malformed_duplicate_out_of_pool(self):
        cases = [("{", "invalid_json"), (json.dumps(["C01"] * 10), "duplicate"),
                 (json.dumps([f"C{i:02d}" for i in range(1, 10)] + ["OUT"]), "out_of_pool")]
        for raw, reason in cases:
            with self.subTest(reason=reason):
                self.case(("returned", True, False, reason), raw=raw)

    def test_C_length_complete(self):
        self.case(("truncated", False, True, None), finish="length", eos=False)

    def test_D_length_partial(self):
        self.case(("truncated", False, False, "truncated"), finish="length", eos=False, raw="[")

    def test_E_stop_without_eos(self):
        for raw, valid in [(None, True), ("[", False)]:
            with self.subTest(valid=valid):
                self.case(("truncated", False, valid, None if valid else "truncated"), eos=False, raw=raw)

    def test_F_error_with_strict_text(self):
        self.case(self.ERROR, error="synthetic worker failure")

    def resume(self):
        before = self.files()
        calls = []

        def generate(bundle, path):
            calls.append(bundle["identity"])
            return native.answer(bundle, path)

        with self.journal() as journal:
            drive(journal, generate)
        self.assertEqual(calls, [b["identity"] for b in self.bundles[1:]])
        after = self.files()
        self.assertEqual({p: after[p] for p in before}, before)

    def test_G_hard_timeout_and_partial_spool(self):
        with self.journal() as journal:
            with WorkerClient("hang", timeout=0.5, startup_timeout=5, target=native.fake_worker) as client:
                with self.assertRaisesRegex(WorkerFailure, "hard_timeout"):
                    drive(journal, client.generate)
                self.assertFalse(client.process.is_alive())
            self.assertEqual(journal.sealed[0]["result"]["raw_text"], '["C01",')
            self.assertEqual(len(journal.sealed), 1)
        self.assertFalse(list(self.path.glob("attempts-*.json")))
        self.resume()
        self.verify([self.ERROR] + [self.GOOD] * 3)

    def test_H_interrupted_with_terminal_spool(self):
        with self.journal() as journal:
            bundle = journal.reserve()
            terminal = native.answer(bundle, journal.spool_path())
        self.resume()
        self.verify([self.ERROR] + [self.GOOD] * 3)
        record = checks.loads((self.path / "attempts-native.json").read_bytes())["records"][0]
        self.assertEqual(record["result"], terminal)
        self.assertEqual(record["parent_error"], "interrupted_completion_unknown_no_retry")

    def test_I_startup_failure_and_unreserved_arm(self):
        config = {"chat_template_sha256": "synthetic", "eos_token_ids": [123],
                  "settings": {"per_user_deadline_seconds": 1}}
        self.contract.update(model_inventory={}, source_sha256={}, packages={},
                             installed_packages={}, settings_preimage={"generation": {}, "python_version": "synthetic"})

        def factory(*args, **kwargs):
            return WorkerClient("startup_error", startup_timeout=5, target=native.fake_worker)

        with self.assertRaisesRegex(WorkerFailure, "startup"):
            native.runner.execute(self.path, config, self.contract, self.bundles,
                                  self.root, client_factory=factory)
        self.assertEqual(len(list((self.path / "worker-sessions").glob("*.json"))), 1)
        with self.journal() as journal:
            self.assertEqual(journal.seq, 0)
            with self.assertRaises(ValueError):
                journal.finish()
        self.assertFalse(list(self.path.glob("attempts-*.json")))
        with self.assertRaisesRegex(ValueError, "Missing user-arm"):
            checks.validate_attempts(dict(schema=checks.ATTEMPT_SCHEMA,
                protocol_hash=self.contract["protocol_hash"],
                inputs_sha256=self.contract["inputs_canonical_sha256"], records=[]), self.inputs)

    def test_J_resume_preserves_sealed_bytes(self):
        with self.journal() as journal:
            bundle = journal.reserve()
            journal.seal(native.answer(bundle, journal.spool_path()))
        self.resume()
        self.verify([self.GOOD] * 4)
        before = self.files()
        with self.journal() as journal:
            drive(journal, lambda *args: self.fail("completed attempt retried"))
        self.assertEqual(self.files(), before)

    def test_K_alias_shaped_control(self):
        user = self.inputs["users"][0]
        control = user["control_asset_ids"]
        self.assertNotEqual(control, checks.inverse_valid(control, user["arms"]["A1"]))
        with patch("hw3.inference.attempt_journal.decode_strict_completion",
                   side_effect=AssertionError("fallback passed to alias decoder")):
            self.case(self.ERROR, error="synthetic failure")

    def test_L_tampered_hash_identity_spool_and_mapping(self):
        with self.journal() as journal:
            b = journal.reserve()
            result = native.answer(b, journal.spool_path())
            with self.assertRaises(ValueError):
                journal.seal(dict(result, identity="0" * 64))
            journal.seal(result)
            drive(journal, native.answer)
        doc = self.verify([self.GOOD] * 4)
        with self.assertRaisesRegex(ValueError, "input binding"):
            checks.validate_attempts(dict(doc, inputs_sha256="0" * 64), self.inputs)
        bad = copy.deepcopy(doc)
        bad["records"][0]["mapping_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "mapping/settings"):
            checks.validate_attempts(bad, self.inputs)
        bad_inputs = copy.deepcopy(self.inputs)
        bad_inputs["users"][0]["arms"]["A0"]["mapping_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "[Mm]apping"):
            checks.validate_inputs(bad_inputs)
        path = self.path / "raw/000000.jsonl"
        raw = path.read_bytes()
        changed = raw.replace(b"C01", b"C99", 1)
        self.assertNotEqual(raw, changed)
        path.write_bytes(changed)
        with self.assertRaises(ValueError):
            with self.journal():
                self.fail("tampered spool accepted")
