"""Invented responses/tokenizers and spawned fake workers only. Never run MLX."""
import copy
import contextlib
import fcntl
import json
import os
from pathlib import Path
import tempfile
import time
import types
import unittest
from unittest.mock import patch, Mock

from hw3.tests.test_handoff_inputs import fixture
from hw3.tests.test_qwen_preflight import StubTokenizer
from hw3.tests import test_qwen_preflight as preflight_tests
from hw3.handoff.normalized_inputs import assemble_inputs, canonical, digest
from hw3.inference.attempt_journal import Journal, Spool, WorkerFailure, drive, read_spool
from hw3.inference.paired_worker import WorkerClient, ProducerStillAlive, deny_labels, verify_worker_spec
from hw3.inference import paired_runner as runner


def plan(codes=None):
    p, m, c, s = fixture(asset_codes=codes)
    inputs = assemble_inputs(p, m, c, settings=s, permutation_seed=3101)
    bundles, summary = runner.make_bundles(inputs, s, {"permutation_seed": 3101}, StubTokenizer())
    contract = dict(schema="hw3-mlx-run-v1", protocol_hash=p["protocol_hash"],
                    inputs_canonical_sha256=digest(canonical(inputs)),
                    eos_token_ids=[123],
                    bundle_identities=[b["identity"] for b in bundles])
    return inputs, contract, bundles, summary


def answer(bundle, path, raw=None, *, finish="stop", eos=True, error=None):
    raw = json.dumps(bundle["aliases_by_position"][:10]) if raw is None else raw
    spool = Spool(path, bundle["identity"], input_tokens_sha256=digest(canonical(bundle["tokens"])))
    try:
        token = 123 if eos else 124
        spool.write("chunk", dict(text=raw, token=token))
        result = dict(identity=bundle["identity"], raw_text=raw, error=error,
                      finish_reason=finish, terminal_token_is_eos=eos,
                      terminal_token_id=token, stats={"synthetic": True})
        spool.write("terminal", result)
        return result
    finally:
        spool.close()


def fake_worker(connection, mode, *unused):
    if mode == "startup_error":
        connection.send(dict(type="startup_error", error="synthetic startup"))
        return
    connection.send(dict(type="ready", synthetic=True))
    if mode == "never_receive":
        time.sleep(30)
        return
    request = connection.recv()
    spool = Spool(request["raw_path"], request["identity"])
    spool.write("chunk", dict(text='["C01",', token=123))
    if mode == "hang":
        time.sleep(30)
    elif mode == "crash":
        os._exit(7)
    elif mode == "wrong_identity":
        connection.send(dict(identity="wrong", raw_text="synthetic"))
        time.sleep(30)
    spool.close()


class JournalTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "run"
        self.inputs, self.contract, self.bundles, self.summary = plan()

    def test_paired_order_exactly_one_attempt_and_normalized_export(self):
        calls = []
        with Journal(self.path, self.contract, self.bundles) as j:
            drive(j, lambda b, p: (calls.append((b["user_id"], b["arm"])) or answer(b, p)))
            self.assertTrue(j.completed)
            self.assertTrue(all(r["raw_valid"] and r["native_complete"] for r in j.sealed))
            self.assertEqual([r["final_asset_ids"] for r in j.sealed], [b["candidate_ids"][:10] for b in self.bundles])
        self.assertEqual(calls, [(b["user_id"], b["arm"]) for b in self.bundles])
        normalized = json.loads((self.path / "attempts-normalized.json").read_bytes())
        self.assertEqual(normalized["inputs_sha256"], digest(canonical(self.inputs)))
        self.assertEqual(len(normalized["records"]), 4)
        self.assertTrue(all(set(r) == {"user_id", "arm", "mapping_sha256", "settings_sha256", "status", "raw_text"}
                            for r in normalized["records"]))

    def test_strict_invalid_alias_outputs_use_original_control_without_repairs(self):
        texts = ['not JSON', json.dumps(["C01"]*10), json.dumps([f"C{i:02d}" for i in range(1,10)]),
                 json.dumps([f"C{i:02d}" for i in range(1,10)]+["OUTSIDE"]),
                 '```json\n["C01"]\n```']
        for i, raw in enumerate(texts):
            with self.subTest(case=i), Journal(self.path / str(i), self.contract, self.bundles) as j:
                b = j.reserve()
                record = j.seal(answer(b, j.spool_path(), raw))
                self.assertFalse(record["raw_valid"])
                self.assertFalse(record["repaired"])
                self.assertEqual(record["result"]["raw_text"], raw)
                self.assertEqual(record["final_asset_ids"], b["control_asset_ids"])

    def test_truncated_complete_json_is_raw_valid_per_pr18_not_native_complete(self):
        with Journal(self.path, self.contract, self.bundles) as j:
            b = j.reserve()
            record = j.seal(answer(b, j.spool_path(), finish="length", eos=False))
            self.assertEqual(record["status"], "truncated")
            self.assertTrue(record["raw_valid"])
            self.assertFalse(record["native_complete"])
            self.assertIsNone(record["fallback"])

    def test_truncated_partial_and_worker_errors_keep_raw_and_fallback(self):
        with Journal(self.path, self.contract, self.bundles) as j:
            b = j.reserve()
            r = j.seal(answer(b, j.spool_path(), '["C01",', finish="length", eos=False))
            self.assertFalse(r["raw_valid"])
            self.assertEqual(r["status"], "truncated")
            b = j.reserve()
            r = j.seal(answer(b, j.spool_path(), error="synthetic error"))
            self.assertFalse(r["raw_valid"])
            self.assertEqual(r["status"], "error")
            self.assertEqual(r["result"]["error"], "synthetic error")
            b = j.reserve()
            r = j.seal(answer(b, j.spool_path(), finish=None, eos=False))
            self.assertEqual(r["status"], "error")
            self.assertEqual(r["failure_reason"], "unknown_native_completion")

    def test_control_alias_namespace_collision_never_inverse_maps_fallback(self):
        codes = [f"C{i:02d}" for i in range(1,51)] + [f"A{i:02d}" for i in range(10)]
        _, c, bundles, _ = plan(codes)
        with Journal(self.path, c, bundles) as j:
            b = j.reserve()
            with patch("hw3.inference.attempt_journal.decode_strict_completion", side_effect=AssertionError("fallback mapped")):
                r = j.seal(answer(b, j.spool_path(), error="synthetic error"))
            self.assertEqual(r["final_asset_ids"], b["control_asset_ids"])

    def test_idempotent_resume_and_exports_never_regenerate(self):
        with Journal(self.path, self.contract, self.bundles) as j:
            drive(j, answer)
        before = {p.relative_to(self.path): p.read_bytes() for p in self.path.rglob("*") if p.is_file()}
        with Journal(self.path, self.contract, self.bundles) as j:
            drive(j, lambda *a: self.fail("retried sealed attempt"))
        self.assertEqual(before, {p.relative_to(self.path): p.read_bytes() for p in self.path.rglob("*") if p.is_file()})

    def test_reserved_interruption_and_torn_tail_are_preserved_not_retried(self):
        with Journal(self.path, self.contract, self.bundles) as j:
            b = j.reserve()
            path = j.spool_path()
            spool = Spool(path, b["identity"])
            spool.write("chunk", dict(text='["C01",', token=1))
            spool.close()
            with path.open("ab") as f:
                f.write(b'{"torn":')
        raw_before = path.read_bytes()
        calls = []
        with Journal(self.path, self.contract, self.bundles) as j:
            drive(j, lambda b, p: (calls.append(b["identity"]) or answer(b,p)))
            self.assertEqual(j.sealed[0]["parent_error"], "interrupted_completion_unknown_no_retry")
            self.assertTrue(j.sealed[0]["spool"]["damaged_tail"])
            self.assertEqual(j.sealed[0]["result"]["raw_text"], '["C01",')
        self.assertNotIn(self.bundles[0]["identity"], calls)
        self.assertEqual(raw_before, path.read_bytes())

    def test_crash_before_dispatch_consumes_reserved_slot(self):
        with Journal(self.path, self.contract, self.bundles) as j:
            j.reserve()
        with Journal(self.path, self.contract, self.bundles) as j:
            j.recover()
            self.assertEqual(len(j.sealed), 1)
            self.assertEqual(j.sealed[0]["spool"]["spool_bytes"], 0)
            self.assertEqual(j.sealed[0]["status"], "error")

    def test_complete_worker_spool_after_parent_interruption_still_never_retried(self):
        with Journal(self.path, self.contract, self.bundles) as j:
            b = j.reserve()
            answer(b, j.spool_path())
        with Journal(self.path, self.contract, self.bundles) as j:
            j.recover()
            self.assertFalse(j.sealed[0]["raw_valid"])
            self.assertEqual(j.sealed[0]["result"]["finish_reason"], "stop")

    def test_keyboard_interruption_leaves_reservation_for_explicit_resume(self):
        def interrupted(b, path):
            spool = Spool(path, b["identity"])
            spool.write("chunk", dict(text="partial", token=1))
            spool.close()
            raise KeyboardInterrupt
        with Journal(self.path, self.contract, self.bundles) as j:
            with self.assertRaises(KeyboardInterrupt):
                drive(j, interrupted)
        with Journal(self.path, self.contract, self.bundles) as j:
            j.recover()
            self.assertEqual(j.sealed[0]["result"]["raw_text"], "partial")

    def test_active_orphan_producer_blocks_recovery(self):
        with Journal(self.path, self.contract, self.bundles) as j:
            j.reserve()
            with (self.path / ".producer.lock").open("a+") as producer:
                fcntl.flock(producer, fcntl.LOCK_EX | fcntl.LOCK_NB)
                with self.assertRaises(BlockingIOError):
                    j.recover()
                self.assertIsNotNone(j.pending)
            j.recover()
            self.assertEqual(len(j.sealed), 1)

    def test_concurrent_parent_and_duplicate_reservation_rejected(self):
        with Journal(self.path, self.contract, self.bundles) as j:
            with self.assertRaises(BlockingIOError):
                Journal(self.path, self.contract, self.bundles)
            j.reserve()
            with self.assertRaises(ValueError):
                j.reserve()

    def test_changed_contract_bundles_and_incomplete_exports_rejected(self):
        with Journal(self.path, self.contract, self.bundles) as j:
            with self.assertRaises(ValueError):
                j.finish()
        with self.assertRaises(ValueError):
            Journal(self.path, dict(self.contract, protocol_hash="0"*64), self.bundles)
        bundles = copy.deepcopy(self.bundles)
        bundles[0]["tokens"].append(987)
        with self.assertRaises(ValueError):
            Journal(self.path, self.contract, bundles)

    def test_missing_terminal_and_result_spool_mismatch_rejected(self):
        with Journal(self.path, self.contract, self.bundles) as j:
            b = j.reserve()
            with self.assertRaises(ValueError):
                j.seal(dict(identity=b["identity"], raw_text="", finish_reason="stop", terminal_token_is_eos=True))
            result = answer(b, j.spool_path())
            with self.assertRaises(ValueError):
                j.seal(dict(result, raw_text="tampered"))

    def test_spool_symlink_and_false_terminal_eos_claim_rejected(self):
        target = Path(self.temp.name)/"unrelated"
        target.write_text("never read")
        link = Path(self.temp.name)/"link"
        link.symlink_to(target)
        with patch.object(Path, "read_bytes", side_effect=AssertionError("followed symlink")):
            with self.assertRaises(ValueError): read_spool(link, "synthetic")
        with Journal(self.path, self.contract, self.bundles) as j:
            b = j.reserve()
            spool = Spool(j.spool_path(), b["identity"])
            spool.write("chunk", dict(text="[]", token=124))
            result = dict(identity=b["identity"], raw_text="[]", finish_reason="stop", error=None,
                          terminal_token_id=124, terminal_token_is_eos=True)
            spool.write("terminal", result)
            spool.close()
            with self.assertRaisesRegex(ValueError, "EOS claim"): j.seal(result)

    def test_wrong_actual_token_pin_aborts_even_for_forced_failure(self):
        with Journal(self.path,self.contract,self.bundles) as j:
            b=j.reserve()
            spool=Spool(j.spool_path(),b["identity"],input_tokens_sha256="0"*64)
            spool.close()
            result=dict(identity=b["identity"],raw_text="",finish_reason=None,terminal_token_is_eos=None,error=None)
            with self.assertRaisesRegex(ValueError,"actual tokens"):j.seal(result,"synthetic failure")

    def test_modified_spool_and_journal_replay_fail_closed(self):
        with Journal(self.path, self.contract, self.bundles) as j:
            b = j.reserve()
            j.seal(answer(b, j.spool_path()))
        spool = self.path / "raw/000000.jsonl"
        raw = spool.read_bytes()
        spool.write_bytes(raw.replace(b"C01", b"C99"))
        with self.assertRaises(ValueError):
            Journal(self.path, self.contract, self.bundles)
        spool.write_bytes(raw)
        event = self.path / "events/000000.json"
        event.write_bytes(event.read_bytes().replace(b'"attempt_number":1', b'"attempt_number":2'))
        with self.assertRaises(ValueError):
            Journal(self.path, self.contract, self.bundles)

    def test_foreign_spool_gap_and_modified_export_rejected(self):
        with Journal(self.path, self.contract, self.bundles) as j:
            drive(j, answer)
        export = self.path / "attempts-native.json"
        original = export.read_bytes()
        export.write_bytes(b"tampered")
        with Journal(self.path, self.contract, self.bundles) as j:
            with self.assertRaises(ValueError): j.finish()
        export.write_bytes(original)
        (self.path / "raw/999999.jsonl").write_bytes(b"")
        with self.assertRaises(ValueError): Journal(self.path, self.contract, self.bundles)
        (self.path / "raw/999999.jsonl").unlink()
        (self.path / "events/000000.json").unlink()
        with self.assertRaises(ValueError): Journal(self.path, self.contract, self.bundles)

    def test_failure_stops_run_without_reserving_remaining_arms(self):
        def fail(b, path):
            answer(b, path, '["C01",', finish="length", eos=False)
            raise WorkerFailure("synthetic_transport_error", {"synthetic": True})
        with Journal(self.path, self.contract, self.bundles) as j:
            with self.assertRaises(WorkerFailure): drive(j, fail)
            self.assertEqual(len(j.sealed), 1)
            self.assertIsNone(j.pending)
            self.assertEqual(j.sealed[0]["result"]["parent_failure_details"], {"synthetic": True})

    def test_unstoppable_producer_never_reads_or_seals_inflight_spool(self):
        with Journal(self.path, self.contract, self.bundles) as j:
            def failed_stop(*a):raise ProducerStillAlive("synthetic unkillable producer")
            with patch("hw3.inference.attempt_journal.read_spool",side_effect=AssertionError("raced writer")):
                with self.assertRaises(ProducerStillAlive):drive(j,failed_stop)
            self.assertIsNotNone(j.pending)
            self.assertEqual(j.sealed,[])

    def test_crash_after_event_publication_replays_durable_reservation_or_seal(self):
        for stage in ("reserve","seal"):
            with self.subTest(stage=stage):
                directory=self.path/stage
                with Journal(directory,self.contract,self.bundles) as j:
                    if stage=="seal":
                        b=j.reserve()
                        result=answer(b,j.spool_path())
                    original=j._accept
                    calls=[]
                    def crash_after_publish(payload):
                        calls.append(1)
                        if len(calls)==2:raise KeyboardInterrupt
                        return original(payload)
                    with patch.object(j,"_accept",side_effect=crash_after_publish):
                        with self.assertRaises(KeyboardInterrupt):
                            j.reserve() if stage=="reserve" else j.seal(result)
                with Journal(directory,self.contract,self.bundles) as j:
                    j.recover()
                    self.assertEqual(len(j.sealed),1)
                    self.assertEqual(j.sealed[0]["raw_valid"],stage=="seal")

    def test_interrupted_final_export_finishes_without_model_calls(self):
        from hw3.inference import attempt_journal as module
        original=module.publish
        def interrupted(path,data):
            if Path(path).name=="attempts-normalized.json":raise KeyboardInterrupt
            return original(path,data)
        with Journal(self.path,self.contract,self.bundles) as j:
            with patch.object(module,"publish",side_effect=interrupted):
                with self.assertRaises(KeyboardInterrupt):drive(j,answer)
        before=(self.path/"attempts-native.json").read_bytes()
        with Journal(self.path,self.contract,self.bundles) as j:
            drive(j,lambda *a:self.fail("reran finalized attempts"))
            self.assertTrue(j.completed)
        self.assertEqual((self.path/"attempts-native.json").read_bytes(),before)


class WorkerAndRunnerTests(unittest.TestCase):
    def test_failed_termination_is_distinct_from_sealable_worker_failure(self):
        client=WorkerClient.__new__(WorkerClient)
        client._closed=False
        client.process=Mock()
        client.process.is_alive.return_value=True
        client.connection=Mock()
        with self.assertRaises(ProducerStillAlive):client.close()
        client.connection.close.assert_not_called()

    def preflight_fixture(self, root, *, seed=0):
        fixture_case = preflight_tests.PreflightTests()
        fixture_case.setUp()
        _, config = fixture_case.cli_fixture(root)
        settings_path = root/"settings-preimage.json"
        settings = json.loads(settings_path.read_bytes())
        settings["runner_source_sha256"] = runner.check_only.sha_file(Path(runner.__file__))
        settings["generation"]["seed"] = seed
        inputs = assemble_inputs(fixture_case.protocol, fixture_case.manifest, fixture_case.contexts,
                                 settings=settings, permutation_seed=3101)
        provenance_path = root/"input-provenance.json"
        provenance = json.loads(provenance_path.read_bytes())
        provenance.update(inputs_sha256=digest(canonical(inputs)),
                          settings_preimage_sha256=digest(canonical(settings)),
                          settings_file_sha256=digest(canonical(settings)))
        for name, value in (("inputs",inputs),("settings-preimage",settings),("input-provenance",provenance)):
            (root/(name+".json")).write_bytes(canonical(value))
        return types.SimpleNamespace(inputs=root/"inputs.json", inputs_sha256=digest(canonical(inputs)),
            settings_preimage=settings_path, settings_preimage_sha256=digest(canonical(settings)),
            input_provenance=provenance_path, input_provenance_sha256=digest(canonical(provenance)),
            model_dir=root/"model"), config

    @contextlib.contextmanager
    def preflight_context(self, config):
        tokenizer = StubTokenizer()
        tokenizer.chat_template = runner.check_only.CHAT_TEMPLATE.read_text(encoding="utf-8")
        tokenizer.eos_token_id = 123
        factory = Mock(return_value=tokenizer)
        module = types.ModuleType("transformers")
        module.AutoTokenizer = types.SimpleNamespace(from_pretrained=factory)
        with patch.dict(os.environ,{"PYTHONHASHSEED":"0","HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1"}), \
             patch.object(runner.check_only,"MODEL_CONFIG",config), \
             patch.object(runner.platform,"python_version",return_value="3.12.12"), \
             patch.object(runner.importlib.metadata,"version",return_value="SYN-VERSION"), \
             patch.object(runner,"package_snapshot",return_value={}), \
             patch.dict(runner.sys.modules,{"transformers":module,"mlx":None,"mlx_lm":None}):
            yield factory

    def test_full_synthetic_preflight_binds_sources_settings_inputs_without_writes(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            args, config = self.preflight_fixture(root)
            before = {p.relative_to(root):p.read_bytes() for p in root.rglob("*") if p.is_file()}
            with self.preflight_context(config) as factory:
                _, contract, bundles, summary = runner.preflight(args)
                factory.assert_called_once_with(str(args.model_dir.resolve()),local_files_only=True,trust_remote_code=False)
            self.assertEqual(len(bundles),4)
            self.assertEqual(contract["input_provenance_file_sha256"],args.input_provenance_sha256)
            self.assertEqual(set(contract["source_sha256"]),set(runner.SOURCE_FILES))
            self.assertEqual(summary["generation_calls"],0)
            self.assertEqual(before,{p.relative_to(root):p.read_bytes() for p in root.rglob("*") if p.is_file()})

    def test_generation_json_types_must_match_exact_config(self):
        with tempfile.TemporaryDirectory() as d:
            args, config = self.preflight_fixture(Path(d), seed=False)
            with self.preflight_context(config) as factory:
                with self.assertRaisesRegex(ValueError,"Exact generation"):runner.preflight(args)
                factory.assert_not_called()

    def test_execute_fake_client_and_completed_resume_do_not_reload_or_regenerate(self):
        calls = []
        class FakeClient:
            startup = dict(type="ready",synthetic=True)
            def __init__(self,*args,**kwargs): calls.append("startup")
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def generate(self,b,path):
                calls.append(b["identity"])
                return answer(b,path)
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            args, config_path = self.preflight_fixture(root)
            with self.preflight_context(config_path):
                config, contract, bundles, _ = runner.preflight(args)
            config["settings"]["per_user_deadline_seconds"]=120
            runner.execute(root/"run",config,contract,bundles,args.model_dir,client_factory=FakeClient)
            runner.execute(root/"run",config,contract,bundles,args.model_dir,client_factory=FakeClient)
            self.assertEqual(calls,["startup"]+[b["identity"] for b in bundles])
            self.assertEqual(len(list((root/"run/worker-sessions").iterdir())),1)

    def test_execute_preserves_startup_failure_without_consuming_arm(self):
        def failed(*a,**k):raise WorkerFailure("synthetic startup failure")
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            args, config_path = self.preflight_fixture(root)
            with self.preflight_context(config_path):
                config, contract, bundles, _ = runner.preflight(args)
            config["settings"]["per_user_deadline_seconds"]=120
            with self.assertRaises(WorkerFailure):
                runner.execute(root/"run",config,contract,bundles,args.model_dir,client_factory=failed)
            self.assertEqual(list((root/"run/events").iterdir()),[])
            sessions=list((root/"run/worker-sessions").iterdir())
            self.assertEqual(json.loads(sessions[0].read_bytes())["type"],"startup_failure")

    def test_blocked_ipc_send_is_also_under_hard_deadline(self):
        with tempfile.TemporaryDirectory() as d:
            bundle = dict(identity="synthetic", tokens=[1]*1000000)
            began = time.monotonic()
            with WorkerClient("never_receive", timeout=0.15, startup_timeout=5, target=fake_worker) as client:
                with self.assertRaisesRegex(WorkerFailure, "hard_timeout"):
                    client.generate(bundle, Path(d)/"raw.jsonl")
                self.assertFalse(client.process.is_alive())
            self.assertLess(time.monotonic()-began, 5)

    def test_hard_timeout_kills_producer_and_preserves_partial_spool(self):
        _, c, bundles, _ = plan()
        with tempfile.TemporaryDirectory() as d, Journal(Path(d)/"run", c, bundles) as j:
            began = time.monotonic()
            with WorkerClient("hang", timeout=0.15, startup_timeout=5, target=fake_worker) as client:
                with self.assertRaisesRegex(WorkerFailure, "hard_timeout"):
                    drive(j, client.generate)
                self.assertFalse(client.process.is_alive())
            self.assertLess(time.monotonic()-began, 5)
            self.assertEqual(j.sealed[0]["result"]["raw_text"], '["C01",')
            self.assertEqual(j.sealed[0]["status"], "error")

    def test_worker_loss_and_wrong_identity_stop_before_seal(self):
        for mode in ("crash", "wrong_identity"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as d:
                _, c, bundles, _ = plan()
                with Journal(Path(d)/"run", c, bundles) as j:
                    with WorkerClient(mode, timeout=1, startup_timeout=5, target=fake_worker) as client:
                        with self.assertRaises(WorkerFailure): drive(j, client.generate)
                        self.assertFalse(client.process.is_alive())
                    self.assertEqual(len(j.sealed), 1)
                    self.assertEqual(j.sealed[0]["status"], "error")

    def test_startup_failure_makes_no_reserved_attempt(self):
        _, c, bundles, _ = plan()
        with tempfile.TemporaryDirectory() as d, Journal(Path(d)/"run", c, bundles) as j:
            with self.assertRaises(WorkerFailure):
                WorkerClient("startup_error", startup_timeout=5, target=fake_worker)
            self.assertEqual(j.seq, 0)

    def test_default_cli_is_check_only_and_never_constructs_worker_or_run(self):
        _, c, bundles, summary = plan()
        argv = ["paired-runner", "--inputs", "SYN-input", "--inputs-sha256", "a"*64,
                "--settings-preimage", "SYN-settings", "--settings-preimage-sha256", "b"*64,
                "--input-provenance", "SYN-provenance", "--input-provenance-sha256", "c"*64,
                "--model-dir", "SYN-model"]
        with patch.object(runner.sys, "argv", argv), patch.object(runner.sys, "addaudithook"), \
             patch.object(runner, "preflight", return_value=({},c,bundles,summary)), \
             patch.object(runner, "execute", side_effect=AssertionError("executed")), \
             patch("builtins.print") as output:
            runner.main()
            self.assertIn("check-only", output.call_args.args[0])

    def test_offline_guard_and_strict_duplicate_key_rejection(self):
        with patch.dict(os.environ, {"PYTHONHASHSEED":"0", "HF_HUB_OFFLINE":"0", "TRANSFORMERS_OFFLINE":"1"}):
            with self.assertRaises(ValueError): runner.preflight(None)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"input.json"
            raw = b'{"a":1,"a":2}'
            p.write_bytes(raw)
            with self.assertRaises(ValueError): runner.pinned_document(p, digest(raw))

    def test_outside_existing_and_symlink_output_paths_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError): runner.private_run_path(Path(d)/"run", resume=False)
            link = Path(d)/"link"
            link.symlink_to(Path(d), target_is_directory=True)
            with self.assertRaises(ValueError): runner.private_run_path(link, resume=True)

    def test_private_output_is_new_or_owned_resume_and_disk_guarded(self):
        parent=runner.ROOT/"outputs"
        parent.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="synthetic-run-policy-",dir=parent) as d, \
             patch.object(runner.shutil,"disk_usage",return_value=types.SimpleNamespace(free=6*1024**3)):
            dest=Path(d)/"new"
            self.assertEqual(runner.private_run_path(dest,resume=False),dest.resolve())
            self.assertFalse(dest.exists())
            with self.assertRaises(ValueError):runner.private_run_path(Path(d),resume=True)
            _,contract,bundles,_=plan()
            with Journal(dest,contract,bundles):pass
            self.assertEqual(runner.private_run_path(dest,resume=True),dest.resolve())
            with self.assertRaises(ValueError):runner.private_run_path(dest,resume=False)
            with patch.object(runner.shutil,"disk_usage",return_value=types.SimpleNamespace(free=1)):
                with self.assertRaisesRegex(ValueError,"five GiB"):runner.private_run_path(dest,resume=True)

    def test_label_guard_never_opens_evaluation_artifacts(self):
        for name in ("transactions.csv", "truth.json", "metrics.json", "predictions.csv"):
            with self.assertRaises(PermissionError): deny_labels("open", (name,))
        deny_labels("open", ("inputs.json",))

    def test_changed_source_rejected_before_model_inventory_check(self):
        from hw3.inference.check_only import sha_file
        with tempfile.TemporaryDirectory() as d:
            source = Path(d)/"runner.py"
            source.write_text("# synthetic\n")
            spec = dict(python_version="3.12.12", packages={p:"SYN" for p in runner.check_only.CORE_PACKAGES},
                        source_files={str(source):sha_file(source)}, model_dir="SYN", model_inventory={}, installed_packages={})
            source.write_text("# modified\n")
            with patch("hw3.inference.paired_worker.platform.python_version", return_value="3.12.12"), \
                 patch("hw3.inference.paired_worker.importlib.metadata.version", return_value="SYN"), \
                 patch("hw3.inference.paired_worker.package_snapshot", return_value={}), \
                 patch.dict(os.environ, {"PYTHONHASHSEED":"0", "HF_HUB_OFFLINE":"1", "TRANSFORMERS_OFFLINE":"1"}), \
                 patch("hw3.inference.paired_worker.check_model_inventory", side_effect=AssertionError("loaded")):
                with self.assertRaisesRegex(ValueError, "source bytes"): verify_worker_spec(spec)


if __name__ == "__main__":
    unittest.main()
