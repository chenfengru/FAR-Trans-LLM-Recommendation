"""Model-free tests for eight invented-only Qwen3-MLX stress cases."""
import contextlib
from io import StringIO
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from . import synthetic_stress as s


class StressTests(unittest.TestCase):
    def setUp(self):
        self.suite = s.cases()

    def test_exact_eight_invented_event_lengths(self):
        self.assertEqual(len(self.suite), 8)
        self.assertEqual(tuple(n for n, _ in self.suite), s.CASE_COUNTS)
        self.assertEqual(s.CASE_COUNTS, (0, 1, 5, 19, 20, 21, 60, 300))

    def test_event_history_cap_and_user_independence(self):
        ids = set()
        for n, p in self.suite:
            self.assertEqual(p.original_sequence_length, n)
            self.assertEqual(p.selected_sequence_length, min(n, 20))
            self.assertEqual(len(p.canonical_assets), 50)
            self.assertNotIn(p.user_id, p.user_message)
            self.assertNotIn("INVENTED-ASSET-", p.user_message)
            self.assertNotIn("reference_only", p.user_message)
            ids.add(p.user_id)
        self.assertEqual(len(ids), 8)

    def test_all_cases_two_role_messages(self):
        for _, p in self.suite:
            self.assertEqual([m["role"] for m in p.to_messages()], ["system", "user"])

    def test_case_hashes_deterministic(self):
        for (_, a), (_, b) in zip(s.cases(), s.cases()):
            self.assertEqual(a.prompt_sha256, b.prompt_sha256)
            self.assertEqual(a.alias_assignment_sha256, b.alias_assignment_sha256)

    def test_contract_phase_no_model_or_tokenizer_required(self):
        buf = StringIO()
        with patch.object(s, "_model_snapshot", side_effect=AssertionError("unexpected load")):
            with contextlib.redirect_stdout(buf):
                status = s.main(["--phase", "contract", "--model", "/nonexistent"])
        self.assertEqual(status, 0)
        data = json.loads(buf.getvalue())
        self.assertFalse(data["model_loaded"])
        self.assertEqual(data["case_count"], 8)
        self.assertEqual(data["shown_event_counts"], [0, 1, 5, 19, 20, 20, 20, 20])

    def test_tokens_phase_profiles_without_spawning(self):
        token_profiles = [{
            "case_index": i, "invented_event_count": n,
            "shown_event_count": min(n, 20),
            "user_prompt_sha256": p.prompt_sha256,
            "input_tokens": 2000+i,
            "rendered_token_ids_sha256": str(i).zfill(64),
            "chat_template_sha256": "a"*64,
            "message_roles": ["system", "user"],
            "thinking_disabled": True,
        } for i, (n, p) in enumerate(self.suite)]
        with patch.object(s, "_model_snapshot", return_value=Path("/fake")):
            with patch.object(s, "_tokens", return_value=token_profiles):
                with patch.object(s, "_supervised", side_effect=AssertionError("MLX launched")):
                    buf = StringIO()
                    with contextlib.redirect_stdout(buf):
                        code = s.main(["--phase", "tokens"])
        self.assertEqual(code, 0)
        data = json.loads(buf.getvalue())
        self.assertEqual(len(data["token_profiles"]), 8)
        self.assertFalse(data["model_loaded"])

    def test_config_pin_rejects_different_checkpoint(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            (base / "config.json").write_text('{"quantization":{"bits":4}}')
            with self.assertRaisesRegex(ValueError, "EXACT pinned"):
                s._model_snapshot(str(base), need_weights=False)

    def test_strict_weight_file_size_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            path = (Path(d) / "models--Qwen--Qwen3-4B-MLX-4bit"
                    / "snapshots" / s.PINNED_REVISION)
            path.mkdir(parents=True)
            (path / "config.json").write_text('{"fake":true}')
            with patch.object(s, "EXPECTED_CONFIG_SHA256",
                              s.preflight.sha_bytes((path/"config.json").read_bytes())):
                with self.assertRaisesRegex(ValueError, "Missing or incomplete"):
                    s._model_snapshot(str(path), need_weights=True)

    def test_timeout_unserved_with_no_retry(self):
        args = type("Args", (), dict(
            model="/fake", timeout_seconds=30,
            max_input_tokens=8192, max_output_tokens=256))()
        with patch.object(s, "_model_snapshot", return_value=Path("/fake")):
            with patch.object(s.subprocess, "run",
                              side_effect=subprocess.TimeoutExpired("synthetic", 30)) as run:
                result = s._supervised(args, self.suite, [])
        self.assertEqual(run.call_count, 1)
        self.assertEqual(result["status"], "timeout")
        self.assertTrue(result["operational_failure"])
        self.assertFalse(result["all_accepted"])
        self.assertFalse(result["fallback_used"])

    def test_worker_failure_is_not_accepted(self):
        args = type("Args", (), dict(
            model="/fake", timeout_seconds=30,
            max_input_tokens=8192, max_output_tokens=256))()
        fake = type("Process", (), dict(returncode=1, stderr="invented error"))()
        with patch.object(s, "_model_snapshot", return_value=Path("/fake")):
            with patch.object(s.subprocess, "run", return_value=fake):
                result = s._supervised(args, self.suite, [])
        self.assertEqual(result["status"], "worker_error")
        self.assertTrue(result["operational_failure"])
        self.assertFalse(result["all_accepted"])

    def test_token_count_limit_unchanged(self):
        with self.assertRaises(SystemExit):
            s.main(["--phase", "contract", "--max-input-tokens", "0"])
        with self.assertRaises(SystemExit):
            s.main(["--phase", "contract", "--max-output-tokens", "513"])

    def test_no_real_label_or_data_loader_code(self):
        # Structural regression; no source URL/file reader accepts a real cohort.
        import inspect
        source = inspect.getsource(s)
        self.assertNotIn("transaction.csv", source)
        self.assertNotIn("read_sources(", source)
        self.assertNotIn("May label", source)
        self.assertNotIn("eval_truth", source)


if __name__ == "__main__":
    unittest.main()
