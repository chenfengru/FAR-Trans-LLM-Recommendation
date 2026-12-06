"""Model-free tests for offline synthetic two-message tokenizer/MLX preflight."""
import contextlib
from io import StringIO
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from . import preflight as pf


class FakeTokenizer:
    chat_template = "Qwen chat template synthetic TEST (not a real tokenizer)"
    name_or_path = "SYNTHETIC-tokenizer"
    def __init__(self, token_count=4):
        self.token_count = token_count
        self.calls = []
    def apply_chat_template(self, messages, **kwargs):
        self.calls.append((messages, kwargs))
        return list(range(self.token_count))


class PreflightTests(unittest.TestCase):
    def test_contract_uses_two_messages_and_fake_ids_only(self):
        prepared, messages = pf.synthetic_prompt()
        self.assertEqual([x["role"] for x in messages], ["system", "user"])
        self.assertEqual(len(prepared.alias_to_asset), 50)
        self.assertEqual(prepared.selected_sequence_length, 20)
        self.assertNotIn("INVENTED-ASSET", prepared.user_message)
        self.assertNotIn("reference_only", prepared.user_message)

    def test_tokenizer_receives_exact_two_messages_thinking_disabled(self):
        prepared, messages = pf.synthetic_prompt()
        tokenizer = FakeTokenizer()
        summary = pf.token_summary(tokenizer, messages, limit=8)
        self.assertEqual(summary["input_tokens"], 4)
        transmitted, opts = tokenizer.calls[0]
        self.assertEqual(transmitted, messages)
        self.assertTrue(opts["tokenize"])
        self.assertTrue(opts["add_generation_prompt"])
        self.assertIs(opts["enable_thinking"], False)
        self.assertEqual(summary["message_roles"], ["system", "user"])

    def test_model_input_token_limit_rejects(self):
        prepared, messages = pf.synthetic_prompt()
        with self.assertRaises(ValueError):
            pf.token_summary(FakeTokenizer(10), messages, limit=9)

    def test_empty_template_rejects(self):
        fake = FakeTokenizer()
        fake.chat_template = ""
        with self.assertRaises(ValueError):
            pf.token_summary(fake, pf.synthetic_prompt()[1], limit=8)

    def test_token_hash_deterministic(self):
        msg = pf.synthetic_prompt()[1]
        a = pf.token_summary(FakeTokenizer(), msg, limit=8)
        b = pf.token_summary(FakeTokenizer(), msg, limit=8)
        self.assertEqual(a["rendered_token_ids_sha256"], b["rendered_token_ids_sha256"])

    def test_contract_phase_no_model_path_or_external_import(self):
        buf = StringIO()
        with patch.object(pf, "safe_model_path", side_effect=AssertionError("not allowed")):
            with contextlib.redirect_stdout(buf):
                status = pf.main(["--phase", "contract", "--model", "/nonexistent"])
        self.assertEqual(status, 0)
        parsed = json.loads(buf.getvalue())
        self.assertTrue(parsed["no_model_run"])
        self.assertEqual(parsed["candidate_count"], 50)

    def test_token_phase_uses_offline_local_only(self):
        with tempfile.TemporaryDirectory() as d:
            snapshot = Path(d)
            (snapshot / "config.json").write_text('{"model_type":"synthetic"}')
            fake = {"input_tokens": 40,
                    "rendered_token_ids_sha256": "a" * 64,
                    "chat_template_sha256": "b" * 64,
                    "tokenizer_identity": "mock", "message_roles": ["system", "user"],
                    "thinking_disabled": True}
            buf = StringIO()
            with patch.object(pf, "tokenizer_preflight", return_value=fake):
                with patch.object(pf, "_run_supervised", side_effect=AssertionError("MLX not authorized")):
                    with contextlib.redirect_stdout(buf):
                        exit_code = pf.main(["--phase", "tokens", "--model", str(snapshot)])
            self.assertEqual(exit_code, 0)
            self.assertEqual(json.loads(buf.getvalue())["tokenizer_preflight"]["input_tokens"], 40)

    def test_absent_local_snapshot_rejected(self):
        with self.assertRaises(FileNotFoundError):
            pf.safe_model_path("/this/does/not/exist/qwen3-synthetic-model")

    def test_timeout_marks_unserved_and_never_accepted(self):
        prepared = pf.synthetic_prompt()[0]
        tokens = {"rendered_token_ids_sha256": "a" * 64}
        args = type("Args", (), dict(phase="mlx", model="/fake/snapshot",
                                      timeout_seconds=2, max_input_tokens=4096,
                                      max_output_tokens=128))()
        with patch.object(pf, "safe_model_path", return_value=Path("/fake/snapshot")):
            with patch.object(pf.subprocess, "run",
                              side_effect=subprocess.TimeoutExpired("synthetic", 2)) as mock:
                outcome = pf._run_supervised(args, prepared, tokens)
        self.assertEqual(mock.call_count, 1)
        self.assertEqual(outcome["status"], "timeout")
        self.assertTrue(outcome["operational_failure"])
        self.assertFalse(outcome["method_accepted"])
        self.assertFalse(outcome["fallback_used"])

    def test_nonzero_child_fails_closed(self):
        prepared = pf.synthetic_prompt()[0]
        args = type("Args", (), dict(phase="mlx", model="/fake/snapshot",
                                      timeout_seconds=2, max_input_tokens=4096,
                                      max_output_tokens=128))()
        fake_process = type("Completed", (), dict(returncode=1, stderr="invented mock error"))()
        with patch.object(pf, "safe_model_path", return_value=Path("/fake/snapshot")):
            with patch.object(pf.subprocess, "run", return_value=fake_process):
                outcome = pf._run_supervised(args, prepared,
                        {"rendered_token_ids_sha256": "a" * 64})
        self.assertEqual(outcome["status"], "worker_error")
        self.assertFalse(outcome["method_accepted"])
        self.assertTrue(outcome["operational_failure"])

    def test_invalid_budget_rejected_without_real_model(self):
        with self.assertRaises(SystemExit):
            pf.main(["--phase", "contract", "--max-input-tokens", "0"])
        with self.assertRaises(SystemExit):
            pf.main(["--phase", "contract", "--max-output-tokens", "513"])

    def test_no_model_generation_on_contract_phase(self):
        with patch.object(pf, "_worker", side_effect=AssertionError("worker reached")):
            with contextlib.redirect_stdout(StringIO()):
                self.assertEqual(pf.main(["--phase", "contract"]), 0)


if __name__ == "__main__":
    unittest.main()
