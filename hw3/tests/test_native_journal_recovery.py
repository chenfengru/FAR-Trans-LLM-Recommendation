"""Actual pinned Journal/export/recovery integration: MUST run on Chen's Mac.

Windows reports explicit skips. No fcntl/fsync/publish compatibility mocks exist.
Injected exceptions surround real native publication; no model is ever invoked.
"""
import copy
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from hw3.evaluation import checks as c
from hw3.evaluation import independent_eval as e
from hw3.evaluation.audit_saved_native import audit_saved_native, inventory, IncompleteNativeRun
from hw3.tests.native_status_support import (
    MAC_SUPPORTED, ROOT, CASES, answer, native_environment, native_plan,
)


@unittest.skipUnless(MAC_SUPPORTED, "Actual Journal POSIX checks UNEXECUTED here: requires macOS; no locking/durability mocks")
class ActualJournalRecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = os.environ.get("HW3_NATIVE_ROOT")
        if not root:
            raise RuntimeError("Set HW3_NATIVE_ROOT to the exact clean b268b8f worktree")
        cls.environment = native_environment(root)
        cls.native = cls.environment.__enter__()
        output = os.environ.get("HW3_NATIVE_AUDIT_OUTPUT")
        if output:
            cls.output = Path(output).resolve()
            c.require(cls.output.is_relative_to((ROOT / "outputs").resolve()) and cls.output.is_dir(), "Use driver-owned ignored outputs")
            cls.temporary = None
        else:
            (ROOT / "outputs").mkdir(exist_ok=True)
            cls.temporary = tempfile.TemporaryDirectory(prefix="synthetic-native-journal-", dir=ROOT / "outputs")
            cls.output = Path(cls.temporary.name)

    @classmethod
    def tearDownClass(cls):
        try:
            cls.environment.__exit__(None, None, None)
        finally:
            if cls.temporary:
                cls.temporary.cleanup()

    def setUp(self):
        self.directory = self.output / self._testMethodName
        self.directory.mkdir(exist_ok=False)
        self.path = self.directory / "run"
        self.inputs, self.contract, self.bundles = native_plan(self.native)
        (self.directory / "inputs.json").write_bytes(c.canonical(self.inputs))

    def journal(self, path=None):
        return self.native.journal.Journal(path or self.path, self.contract, self.bundles)

    def success(self, bundle, path):
        return answer(self.native, bundle, path)

    def audit(self, path=None, inputs=None):
        root = path or self.path
        before = inventory(root)
        result = audit_saved_native(root, inputs or self.inputs, before)
        self.assertEqual(inventory(root), before)
        return result

    def assert_preserved(self, before, path=None):
        after = inventory(path or self.path)
        self.assertTrue(all(after.get(name) == checksum for name, checksum in before.items()))

    def assert_incomplete(self, journal):
        before = inventory(journal.directory)
        with self.assertRaises(ValueError):
            journal.finish()
        self.assertEqual(inventory(journal.directory), before)
        self.assertFalse((journal.directory / "attempts-normalized.json").exists())
        with self.assertRaises(IncompleteNativeRun):
            audit_saved_native(journal.directory, self.inputs, before)

    def test_saved_status_matrix_actual_native_exports_match_independent_reader(self):
        inputs, contract, bundles = native_plan(self.native, users=len(CASES))
        (self.directory / "matrix-inputs.json").write_bytes(c.canonical(inputs))
        with self.native.journal.Journal(self.path, contract, bundles) as journal:
            for observation in CASES:
                for _ in c.ARMS:
                    bundle = journal.reserve()
                    result = answer(self.native, bundle, journal.spool_path(), observation)
                    if observation["status"] == "error":
                        with patch.object(self.native.journal, "decode_strict_completion",
                                          side_effect=AssertionError("Error fallback inverse mapped")):
                            record = journal.seal(result, observation["forced"])
                    else:
                        record = journal.seal(result, observation["forced"])
                    self.assertEqual((record["status"], record["native_complete"], record["raw_valid"]),
                                     (observation["status"], observation["native_complete"], observation["raw_valid"]))
                    if not record["raw_valid"]:
                        self.assertEqual(record["final_asset_ids"], bundle["control_asset_ids"])
            journal.finish()
        result = self.audit(inputs=inputs)
        self.assertEqual((result["users"], result["paired_records"], result["native_complete"],
                          result["raw_valid"], result["fallback"]), (15, 30, 10, 8, 22))
        before = inventory(self.path)
        with self.native.journal.Journal(self.path, contract, bundles) as journal:
            self.native.journal.drive(journal, lambda *args: self.fail("Regenerated sealed matrix"))
        self.assertEqual(inventory(self.path), before)

    def test_completed_execute_resume_starts_no_worker_and_changes_no_artifact(self):
        calls = []
        native = self.native
        class Client:
            startup = {"type": "ready", "synthetic": True}
            def __init__(self, *args, **kwargs): calls.append("startup")
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def generate(self, bundle, path):
                calls.append(bundle["identity"])
                return answer(native, bundle, path)
        config = dict(chat_template_sha256="3"*64, eos_token_ids=[123], settings={"per_user_deadline_seconds": 1})
        self.native.runner.execute(self.path, config, self.contract, self.bundles, "SYN-no-model", client_factory=Client)
        before = inventory(self.path)
        self.native.runner.execute(self.path, config, self.contract, self.bundles, "SYN-no-model",
                                   client_factory=lambda *a, **k: self.fail("Restarted completed worker"))
        self.assertEqual(calls, ["startup"] + [b["identity"] for b in self.bundles])
        self.assertEqual(inventory(self.path), before)
        self.assertEqual(self.audit()["paired_records"], 4)

    def test_worker_error_timeout_valid_text_abort_then_only_unreserved_resume(self):
        for reason in ("generation_hard_timeout", "worker_process_lost"):
            with self.subTest(reason=reason):
                path = self.directory / reason
                calls = []
                def failed(bundle, spool_path):
                    calls.append(bundle["identity"])
                    self.success(bundle, spool_path)
                    raise self.native.journal.WorkerFailure(reason, {"synthetic": True})
                with self.journal(path) as journal:
                    with self.assertRaises(self.native.journal.WorkerFailure):
                        self.native.journal.drive(journal, failed)
                    self.assertEqual(len(journal.sealed), 1)
                    self.assertIsNone(journal.pending)
                    self.assertFalse(journal.sealed[0]["raw_valid"])
                    self.assertFalse(journal.sealed[0]["native_complete"])
                    self.assertEqual(journal.sealed[0]["final_asset_ids"], self.bundles[0]["control_asset_ids"])
                    self.assert_incomplete(journal)
                before = inventory(path)
                with self.journal(path) as journal:
                    self.native.journal.drive(journal, lambda b, p: (calls.append(b["identity"]) or self.success(b, p)))
                self.assertEqual(calls, [b["identity"] for b in self.bundles])
                self.assert_preserved(before, path)
                self.assertEqual(self.audit(path)["paired_records"], 4)

    def test_startup_failure_reserves_nothing_and_keeps_original_startup_evidence(self):
        config = dict(chat_template_sha256="3"*64, eos_token_ids=[123], settings={"per_user_deadline_seconds": 1})
        def failed(*args, **kwargs):
            raise self.native.journal.WorkerFailure("SYN-startup-failure")
        with self.assertRaises(self.native.journal.WorkerFailure):
            self.native.runner.execute(self.path, config, self.contract, self.bundles, "SYN-no-model", client_factory=failed)
        with self.journal() as journal:
            self.assertEqual((journal.seq, len(journal.sealed), journal.pending), (0, 0, None))
            self.assert_incomplete(journal)
        before = inventory(self.path)
        calls = []
        with self.journal() as journal:
            self.native.journal.drive(journal, lambda b, p: (calls.append(b["identity"]) or self.success(b, p)))
        self.assertEqual(calls, [b["identity"] for b in self.bundles])
        self.assert_preserved(before)
        self.audit()

    def test_reserved_complete_terminal_is_uncertain_and_never_regenerated(self):
        with self.journal() as journal:
            bundle = journal.reserve()
            self.success(bundle, journal.spool_path())  # no seal: synthetic parent interruption
        before = inventory(self.path)
        calls = []
        with self.journal() as journal:
            self.native.journal.drive(journal, lambda b, p: (calls.append(b["identity"]) or self.success(b, p)))
            first = journal.sealed[0]
            self.assertEqual(first["parent_error"], "interrupted_completion_unknown_no_retry")
            self.assertFalse(first["raw_valid"])
            self.assertFalse(first["native_complete"])
        self.assertEqual(calls, [b["identity"] for b in self.bundles[1:]])
        self.assert_preserved(before)
        self.audit()

    def test_reserved_before_dispatch_consumes_slot_without_inventing_raw_spool(self):
        with self.journal() as journal:
            journal.reserve()
        self.assertFalse((self.path / "raw/000000.jsonl").exists())
        with self.journal() as journal:
            self.native.journal.drive(journal, self.success)
            self.assertEqual(journal.sealed[0]["spool"]["spool_bytes"], 0)
            self.assertEqual(journal.sealed[0]["status"], "error")
        self.assertFalse((self.path / "raw/000000.jsonl").exists())
        self.audit()

    def test_partial_torn_spool_bytes_survive_recovery(self):
        with self.journal() as journal:
            bundle = journal.reserve()
            path = journal.spool_path()
            spool = self.native.journal.Spool(path, bundle["identity"])
            spool.write("chunk", dict(text='["C01",', token=124))
            spool.close()
            with path.open("ab") as stream: stream.write(b'{"torn":')
        before = inventory(self.path)
        with self.journal() as journal:
            self.native.journal.drive(journal, self.success)
            self.assertTrue(journal.sealed[0]["spool"]["damaged_tail"])
            self.assertEqual(journal.sealed[0]["result"]["raw_text"], '["C01",')
        self.assert_preserved(before)
        self.audit()

    def test_before_reservation_publication_dispatches_nothing_and_can_resume(self):
        original = self.native.journal.publish
        calls = []
        def fail_before(path, data):
            if Path(path).name == "000000.json": raise KeyboardInterrupt
            return original(path, data)
        with self.journal() as journal:
            with patch.object(self.native.journal, "publish", side_effect=fail_before), self.assertRaises(KeyboardInterrupt):
                self.native.journal.drive(journal, lambda b, p: (calls.append(b["identity"]) or self.success(b, p)))
        self.assertEqual(calls, [])
        before = inventory(self.path)
        with self.journal() as journal:
            self.native.journal.drive(journal, lambda b, p: (calls.append(b["identity"]) or self.success(b, p)))
        self.assertEqual(calls, [b["identity"] for b in self.bundles])
        self.assert_preserved(before)
        self.audit()

    def test_after_durable_reservation_or_seal_replay_never_duplicates_attempt(self):
        for stage, event in (("reservation", "000000.json"), ("seal", "000001.json")):
            path = self.directory / stage
            original = self.native.journal.publish
            def interrupted(dest, data):
                original(dest, data)  # REAL native publication/durability, then injected crash
                if Path(dest).name == event: raise KeyboardInterrupt
            with self.journal(path) as journal:
                with patch.object(self.native.journal, "publish", side_effect=interrupted), self.assertRaises(KeyboardInterrupt):
                    self.native.journal.drive(journal, self.success)
            before = inventory(path)
            calls = []
            with self.journal(path) as journal:
                self.native.journal.drive(journal, lambda b, p: (calls.append(b["identity"]) or self.success(b, p)))
                self.assertEqual(journal.sealed[0]["raw_valid"], stage == "seal")
            self.assertEqual(calls, [b["identity"] for b in self.bundles[1:]])
            self.assert_preserved(before, path)
            self.audit(path)

    def test_interrupted_final_export_resumes_without_generation(self):
        original = self.native.journal.publish
        def interrupted(path, data):
            if Path(path).name == "attempts-normalized.json": raise KeyboardInterrupt
            return original(path, data)
        with self.journal() as journal:
            with patch.object(self.native.journal, "publish", side_effect=interrupted), self.assertRaises(KeyboardInterrupt):
                self.native.journal.drive(journal, self.success)
        before = inventory(self.path)
        with self.journal() as journal:
            self.native.journal.drive(journal, lambda *args: self.fail("Regenerated finalized attempt"))
        self.assert_preserved(before)
        self.audit()

    def test_real_producer_lock_blocks_recovery_before_any_spool_read(self):
        import fcntl
        with self.journal() as journal:
            bundle = journal.reserve()
            self.success(bundle, journal.spool_path())
            with (self.path / ".producer.lock").open("a+") as producer:
                fcntl.flock(producer, fcntl.LOCK_EX | fcntl.LOCK_NB)
                before = inventory(self.path)
                with patch.object(self.native.journal, "read_spool", side_effect=AssertionError("Read active producer spool")), \
                     self.assertRaises(BlockingIOError):
                    journal.recover()
                self.assertEqual(inventory(self.path), before)
                self.assertIsNotNone(journal.pending)
            self.native.journal.drive(journal, self.success)
            self.assertFalse(journal.sealed[0]["raw_valid"])
        self.audit()

    def test_duplicate_reservation_and_old_attempt_identity_are_rejected(self):
        with self.journal() as journal:
            first = journal.reserve()
            before = inventory(self.path)
            with self.assertRaises(ValueError): journal.reserve()
            self.assertEqual(inventory(self.path), before)
            journal.seal(self.success(first, journal.spool_path()))
            before = inventory(self.path)
            with self.assertRaises(ValueError):
                journal.append(dict(type="reserved", identity=first["identity"], attempt_number=1))
            self.assertEqual(inventory(self.path), before)
            self.native.journal.drive(journal, self.success)
            self.assertTrue(all(r["attempt_number"] == 1 for r in journal.sealed))
        self.audit()

    def test_saved_missing_duplicate_pair_copies_rejected_before_truth_or_scores(self):
        with self.journal() as journal: self.native.journal.drive(journal, self.success)
        before = inventory(self.path)
        saved = c.loads((self.path / "attempts-normalized.json").read_bytes())
        for mode in ("missing", "duplicate"):
            derivative = copy.deepcopy(saved)  # original saved export is never edited
            if mode == "missing": derivative["records"].pop()
            else: derivative["records"].append(copy.deepcopy(derivative["records"][0]))
            with patch.object(c, "validate_truth", side_effect=AssertionError("Truth touched for incomplete pairs")), \
                 patch.object(e, "ndcg10", side_effect=AssertionError("Scored incomplete pairs")), \
                 self.assertRaisesRegex(c.InputError, "Missing user-arm|duplicate user-arm"):
                e.evaluate(self.inputs, derivative, None, bootstrap_resamples=2)
        self.assertEqual(inventory(self.path), before)
        self.audit()

    def test_unstopped_producer_exception_leaves_pending_without_read_or_seal(self):
        def unstopped(*args): raise self.native.worker.ProducerStillAlive("SYN-termination-unconfirmed")
        with self.journal() as journal:
            with patch.object(self.native.journal, "read_spool", side_effect=AssertionError("Raced live producer")), \
                 self.assertRaises(self.native.worker.ProducerStillAlive):
                self.native.journal.drive(journal, unstopped)
            self.assertIsNotNone(journal.pending)
            self.assertEqual(journal.sealed, [])
            self.assert_incomplete(journal)

    def test_checksum_bound_reader_rejects_tampered_copy_without_touching_original(self):
        with self.journal() as journal: self.native.journal.drive(journal, self.success)
        before = inventory(self.path)
        copied = self.directory / "negative-copy"
        shutil.copytree(self.path, copied)
        (copied / "attempts-normalized.json").write_bytes(b"SYN-tampered")
        with self.assertRaises(c.InputError): audit_saved_native(copied, self.inputs, before)
        self.assertEqual(inventory(self.path), before)
        self.audit()


if __name__ == "__main__":
    unittest.main()
