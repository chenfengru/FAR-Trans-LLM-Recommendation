"""All cohort/journal/worker fixtures are synthetic. No real model is loaded."""
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import time
import unittest

from hw2.inference.cohort_journal import (
    Journal, WorkerFailure, append_chunk, canonical, digest, drive, publish)
from hw2.inference.cohort_worker import WorkerClient
from hw2.inference.cohort_runner import deny_labels


def fixture(count=3):
    bundles=[]
    for i in range(count):
        ids=[f"SYN{j:03d}" for j in range(50)]
        b=dict(user_id=f"SYN_USER_{i:03d}",candidate_ids=ids,
            feature_rows=[dict(candidate_id=x,prior_asset_buys=0,
                              category_affinity=0,normalized_popularity=0) for x in ids],
            fallback_ids=list(reversed(ids[:10])),prompt="SYNTHETIC INPUT ONLY",tokens=[1,2])
        b["identity"]=digest(b)
        bundles.append(b)
    return dict(protocol_hash="a"*64,prompt_hash="b"*64,
                bundle_identities=[b["identity"] for b in bundles]),bundles


def answer(b, raw=None, **changes):
    result=dict(identity=b["identity"],raw_response=json.dumps(b["candidate_ids"][:10]) if raw is None else raw,
                finish_reason="stop",terminal_token_is_eos=True,
                stats={"synthetic_fixture":True})
    result.update(changes)
    return result


def fake_worker(connection, *unused):
    connection.send(dict(type="ready",synthetic_fixture=True,model_load_count=1))
    while True:
        req=connection.recv()
        if req is None:
            return
        append_chunk(Path(req["raw_path"]),dict(type="chunk",text="SYNTHETIC"))
        connection.send(dict(identity=req["identity"],
            raw_response=json.dumps([f"SYN{i:03d}" for i in range(10)]),
            finish_reason="stop",terminal_token_is_eos=True))


def hanging_worker(connection, *unused):
    connection.send(dict(type="ready",synthetic_fixture=True))
    req=connection.recv()
    append_chunk(Path(req["raw_path"]),dict(type="chunk",text='["SYN000",'))
    time.sleep(10)


def crashing_worker(connection, *unused):
    connection.send(dict(type="ready",synthetic_fixture=True))
    req=connection.recv()
    append_chunk(Path(req["raw_path"]),dict(type="chunk",text="partial synthetic"))
    os._exit(7)


class JournalTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory=Path(self.temp.name)/"run"
        self.contract,self.bundles=fixture()

    def test_valid_cohort_and_exact_starter_schema(self):
        with Journal(self.directory,self.contract,self.bundles) as journal:
            path=drive(journal,lambda b,p:answer(b))
            rows=[json.loads(x) for x in path.read_text().splitlines()]
            self.assertEqual([r["user_id"] for r in rows],[b["user_id"] for b in self.bundles])
            self.assertTrue(all(set(r)=={"user_id","stage","protocol_hash","ranked_ids"} for r in rows))
            self.assertTrue(all(r["stage"]=="ranker" and r["protocol_hash"]=="a"*64 for r in rows))
            self.assertTrue(journal.completed)
            # Exercise only unchanged Starter parsing/validation, never its evaluation.
            root=Path(__file__).resolve().parents[2]
            spec=importlib.util.spec_from_file_location("teacher_response_contract",
                root/"third_party/teacher_far_trans/starter.py")
            teacher=importlib.util.module_from_spec(spec)
            spec.loader.exec_module(teacher)
            parsed=teacher.read_responses(path)
            self.assertEqual(len(parsed),3)
            for b in self.bundles:
                teacher.validate_ranking(parsed[b["user_id"]]["ranked_ids"],b["candidate_ids"])

    def test_invalid_output_cases_use_frozen_fallback(self):
        ids=self.bundles[0]["candidate_ids"]
        cases=[json.dumps([ids[0]]*10),json.dumps(ids[:9]+["OUTSIDE"]),
               json.dumps(ids[:9]),json.dumps(ids[:10])[:-1],
               "Reasoning "+json.dumps(ids[:10]),json.dumps(ids[:9]+[True])]
        for i,text in enumerate(cases):
            with self.subTest(case=i),Journal(self.directory.parent/str(i),self.contract,self.bundles) as journal:
                journal.start()
                sealed=journal.seal(answer(self.bundles[0],text))
                self.assertFalse(sealed["llm_valid"])
                self.assertTrue(sealed["failed"])
                self.assertFalse(sealed["repaired"])
                self.assertEqual(sealed["fallback"],"deterministic_control")
                self.assertEqual(sealed["final_ranked_ids"],self.bundles[0]["fallback_ids"])
                self.assertEqual(sealed["raw_response"],text)

    def test_truncated_even_complete_json_is_not_success(self):
        with Journal(self.directory,self.contract,self.bundles) as journal:
            journal.start()
            sealed=journal.seal(answer(self.bundles[0],finish_reason="length",terminal_token_is_eos=False))
            self.assertEqual(sealed["failure_reason"],"truncated_or_missing_eos")

    def test_missing_ranking_has_explicit_failure(self):
        with Journal(self.directory,self.contract,self.bundles) as journal:
            journal.start()
            sealed=journal.seal(dict(identity=self.bundles[0]["identity"],
                                    finish_reason="stop",terminal_token_is_eos=True))
            self.assertTrue(sealed["failed"])

    def test_incomplete_cohort_cannot_export(self):
        with Journal(self.directory,self.contract,self.bundles) as journal:
            journal.start()
            journal.seal(answer(self.bundles[0]))
            with self.assertRaises(ValueError):
                journal.finish()
            self.assertFalse((self.directory/"responses.jsonl").exists())

    def test_resume_never_regenerates_sealed_success_or_failure(self):
        with Journal(self.directory,self.contract,self.bundles) as journal:
            journal.start()
            journal.seal(answer(self.bundles[0]))
            journal.start()
            journal.seal(answer(self.bundles[1],"invalid"))
        preserved={p.name:p.read_bytes() for p in (self.directory/"events").glob("*.json")}
        calls=[]
        with Journal(self.directory,self.contract,self.bundles) as journal:
            drive(journal,lambda b,p:(calls.append(b["user_id"]) or answer(b)))
        self.assertEqual(calls,[self.bundles[2]["user_id"]])
        for name,data in preserved.items():
            self.assertEqual((self.directory/"events"/name).read_bytes(),data)

    def test_reserved_interruption_preserves_partial_and_uses_no_retry(self):
        with Journal(self.directory,self.contract,self.bundles) as journal:
            journal.start()
            append_chunk(self.directory/"raw/000.jsonl",dict(type="chunk",text='["SYN000",'))
        calls=[]
        with Journal(self.directory,self.contract,self.bundles) as journal:
            drive(journal,lambda b,p:(calls.append(b["user_id"]) or answer(b)))
            self.assertEqual(journal.sealed[0]["raw_response"],'["SYN000",')
            self.assertEqual(journal.sealed[0]["failure_reason"],"interrupted_completion_unknown_no_retry")
        self.assertEqual(calls,[b["user_id"] for b in self.bundles[1:]])

    def test_reserved_before_call_is_conservatively_accounted(self):
        with Journal(self.directory,self.contract,self.bundles) as journal:
            journal.start()
        with Journal(self.directory,self.contract,self.bundles) as journal:
            journal.recover()
            self.assertTrue(journal.sealed[0]["result"]["partial_raw_spool"])
            self.assertNotIn("generated_tokens",journal.sealed[0]["result"])

    def test_contract_hash_change_aborts(self):
        with Journal(self.directory,self.contract,self.bundles):
            pass
        for key in ("prompt_hash","protocol_hash"):
            changed=dict(self.contract,**{key:"c"*64})
            with self.subTest(key=key),self.assertRaises(ValueError):
                Journal(self.directory,changed,self.bundles)

    def test_changed_candidate_order_aborts(self):
        changed=copy.deepcopy(self.bundles)
        changed[0]["candidate_ids"].reverse()
        with self.assertRaises(ValueError):
            Journal(self.directory,self.contract,changed)

    def test_changed_attempt_identity_aborts(self):
        with Journal(self.directory,self.contract,self.bundles) as journal:
            journal.start()
            with self.assertRaises(ValueError):
                journal.seal(answer(self.bundles[0],identity="d"*64))

    def test_modified_journal_and_gap_are_rejected(self):
        with Journal(self.directory,self.contract,self.bundles) as journal:
            journal.start()
        p=self.directory/"events/000000.json"
        event=json.loads(p.read_text())
        event["payload"]["user_id"]="SYN_TAMPERED"
        p.write_text(json.dumps(event))
        with self.assertRaises(ValueError):
            Journal(self.directory,self.contract,self.bundles)

    def test_concurrent_runner_is_rejected(self):
        with Journal(self.directory,self.contract,self.bundles):
            with self.assertRaises(BlockingIOError):
                Journal(self.directory,self.contract,self.bundles)

    def test_completed_resume_does_not_call_generator(self):
        with Journal(self.directory,self.contract,self.bundles) as journal:
            drive(journal,lambda b,p:answer(b))
        before=(self.directory/"responses.jsonl").read_bytes()
        with Journal(self.directory,self.contract,self.bundles) as journal:
            def forbidden(*args):
                self.fail("Sealed user was regenerated")
            drive(journal,forbidden)
        self.assertEqual((self.directory/"responses.jsonl").read_bytes(),before)

    def test_no_clobber_publication(self):
        p=self.directory.parent/"immutable"
        publish(p,b"first")
        with self.assertRaises(FileExistsError):
            publish(p,b"second")
        self.assertEqual(p.read_bytes(),b"first")

    def test_foreign_run_directory_is_rejected_before_contract_creation(self):
        self.directory.mkdir()
        (self.directory/"responses.jsonl").write_text("SYNTHETIC FOREIGN RUN")
        with self.assertRaisesRegex(ValueError,"Unowned artifacts"):
            Journal(self.directory,self.contract,self.bundles)
        self.assertFalse((self.directory/"run.json").exists())

    def test_duplicate_users_are_rejected(self):
        changed=copy.deepcopy(self.bundles)
        changed[1]["user_id"]=changed[0]["user_id"]
        with self.assertRaises(ValueError):
            Journal(self.directory,self.contract,changed)


    def test_hundred_invented_users_export_exactly_once(self):
        contract,bundles=fixture(100)
        calls=[]
        with Journal(self.directory,contract,bundles) as journal:
            path=drive(journal,lambda b,p:(calls.append(b["user_id"]) or answer(b)))
            self.assertEqual(len(path.read_text().splitlines()),100)
            self.assertEqual(calls,[b["user_id"] for b in bundles])
            self.assertEqual(len(journal.sealed),100)

    def test_damaged_partial_spool_is_preserved_without_repair(self):
        with Journal(self.directory,self.contract,self.bundles) as journal:
            journal.start()
            raw=self.directory/"raw/000.jsonl"
            append_chunk(raw,dict(type="chunk",token=123,text="partial"))
            with raw.open("ab") as f:
                f.write(b'{"unfinished":')
            before=raw.read_bytes()
        with Journal(self.directory,self.contract,self.bundles) as journal:
            journal.recover()
            self.assertTrue(journal.sealed[0]["result"]["damaged_spool_tail"])
            self.assertEqual(journal.sealed[0]["result"]["observed_token_count"],1)
            self.assertEqual(raw.read_bytes(),before)

    def test_existing_final_responses_cannot_be_overwritten(self):
        with Journal(self.directory,self.contract,self.bundles) as journal:
            drive(journal,lambda b,p:answer(b))
        (self.directory/"responses.jsonl").write_text("SYNTHETIC TAMPERING")
        with Journal(self.directory,self.contract,self.bundles) as journal:
            with self.assertRaises(ValueError):
                journal.finish()

    def test_event_gap_is_rejected(self):
        with Journal(self.directory,self.contract,self.bundles) as journal:
            journal.start()
            journal.seal(answer(self.bundles[0]))
        (self.directory/"events/000000.json").unlink()
        with self.assertRaises(ValueError):
            Journal(self.directory,self.contract,self.bundles)


class WatchdogTests(unittest.TestCase):
    def test_one_fake_worker_serves_all_synthetic_users(self):
        with tempfile.TemporaryDirectory() as directory:
            contract,bundles=fixture()
            with Journal(Path(directory)/"run",contract,bundles) as journal:
                with WorkerClient(target=fake_worker) as worker:
                    pid=worker.process.pid
                    drive(journal,worker.generate)
                    self.assertEqual(worker.process.pid,pid)
                    self.assertEqual(worker.startup["model_load_count"],1)

    def test_external_timeout_seals_failure_and_stops_remaining_users(self):
        with tempfile.TemporaryDirectory() as directory:
            contract,bundles=fixture()
            path=Path(directory)/"run"
            with Journal(path,contract,bundles) as journal:
                with WorkerClient(target=hanging_worker,timeout=0.1) as worker:
                    with self.assertRaises(WorkerFailure):
                        drive(journal,worker.generate)
                    self.assertFalse(worker.process.is_alive())
                self.assertEqual(len(journal.sealed),1)
                self.assertEqual(journal.sealed[0]["result"]["error"],"generation_hard_timeout")
                self.assertTrue(journal.sealed[0]["failed"])
            with Journal(path,contract,bundles) as journal:
                drive(journal,lambda b,p:answer(b))
                self.assertEqual(len(journal.sealed),3)

    def test_worker_crash_preserves_partial_raw(self):
        with tempfile.TemporaryDirectory() as directory:
            contract,bundles=fixture()
            with Journal(Path(directory)/"run",contract,bundles) as journal:
                with WorkerClient(target=crashing_worker) as worker:
                    with self.assertRaises(WorkerFailure):
                        drive(journal,worker.generate)
                self.assertEqual(journal.sealed[0]["raw_response"],"partial synthetic")


class InputIsolationTests(unittest.TestCase):
    def test_guard_blocks_labels_and_other_predictions(self):
        guard=deny_labels(Path("/synthetic/frozen-control/predictions.csv"))
        for name in ("transactions.csv","per_user.csv","metrics.json",
                     "/synthetic/other/predictions.csv"):
            with self.subTest(name=name),self.assertRaises(PermissionError):
                guard("open",(name,"r",0))
        guard("open",("/synthetic/frozen-control/predictions.csv","r",0))
        guard("open",("manifest.json","r",0))
