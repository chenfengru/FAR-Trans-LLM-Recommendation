"""April300 authorization gate tests with synthetic GitHub replies and model bytes."""

import hashlib
from pathlib import Path
import tempfile
import unittest

from hw3.authorization import april300 as gate


class AuthorizationTests(unittest.TestCase):
    def setUp(self):
        self.policy_sha = "a" * 64
        self.record = {
            "schema": "april300-authorization-record-v2",
            "scope": gate.SCOPE,
            "protocol_spec_sha256": gate.PROTOCOL_SHA,
            "authorization_policy_sha256": self.policy_sha,
            "planned_calls": 600,
            "authorization": gate.AUTHORIZE,
            "guidance_reference": gate.GUIDANCE,
            "chen_provenance_reference": gate.CHEN_PROVENANCE,
            "provenance_decision": gate.PROVENANCE,
            "execution_authorization_reference": f"{gate.PR}#issuecomment-2",
        }
        self.replies = {}
        self.policy = {}
        for field, key, body in (
            ("guidance_reference", "guidance", "synthetic historical-use guidance"),
            ("chen_provenance_reference", "chen_provenance", "synthetic Chen disposition"),
        ):
            ref = self.record[field]
            self.add_reply(ref, body, "01")
            self.policy[key] = {"reference": ref, "body_sha256": hashlib.sha256(body.encode()).hexdigest()}
        self.add_reply(self.record["execution_authorization_reference"],
                       gate.execution_statement(self.policy_sha), "02")
        self.execution_reply = self.replies["2"]

    def add_reply(self, ref, body, second):
        key = ref.split("-")[-1]
        self.replies[key] = {
            "id": int(key), "html_url": ref, "issue_url": gate.ISSUE_API,
            "user": {"login": gate.CHEN_LOGIN, "id": gate.CHEN_ACCOUNT_ID},
            "body": body, "created_at": f"2026-01-01T00:00:{second}Z",
            "updated_at": f"2026-01-01T00:00:{second}Z",
        }

    def fetch(self, key):
        if key not in self.replies:
            raise ValueError("Comment does not exist")
        return self.replies[key]

    def validate(self):
        gate.verify_authorization(self.record, self.policy, self.policy_sha, fetch=self.fetch)

    def test_accepts_independent_chen_receipt_without_team_or_yuqi(self):
        self.assertEqual(len(self.replies), 3)
        self.validate()

    def test_absent_execution_reference(self):
        del self.record["execution_authorization_reference"]
        with self.assertRaisesRegex(ValueError, "missing"):
            self.validate()

    def test_blank_execution_reference(self):
        self.record["execution_authorization_reference"] = None
        with self.assertRaisesRegex(ValueError, "references"):
            self.validate()

    def test_previous_record_format_is_rejected(self):
        self.record["schema"] = "april300-authorization-record-v1"
        with self.assertRaisesRegex(ValueError, "unexpected fields"):
            self.validate()

    def test_wrong_spec_hash(self):
        self.record["protocol_spec_sha256"] = "b" * 64
        with self.assertRaisesRegex(ValueError, "hashes"):
            self.validate()

    def test_wrong_policy_hash(self):
        self.record["authorization_policy_sha256"] = "b" * 64
        with self.assertRaisesRegex(ValueError, "hashes"):
            self.validate()

    def test_fabricated_reference(self):
        self.record["execution_authorization_reference"] = f"{gate.PR}#issuecomment-999"
        with self.assertRaisesRegex(ValueError, "does not exist"):
            self.validate()

    def test_empty_reference(self):
        self.record["execution_authorization_reference"] = ""
        with self.assertRaisesRegex(ValueError, "references"):
            self.validate()

    def test_reference_reuse(self):
        self.record["execution_authorization_reference"] = self.record["chen_provenance_reference"]
        with self.assertRaisesRegex(ValueError, "distinct"):
            self.validate()

    def test_reference_from_wrong_issue_or_author(self):
        with self.subTest("wrong issue"):
            self.execution_reply["issue_url"] = gate.ISSUE_API + "9"
            with self.assertRaisesRegex(ValueError, "identity"):
                self.validate()
        self.execution_reply["issue_url"] = gate.ISSUE_API
        self.execution_reply["user"]["login"] = "Uuu-7"
        with self.subTest("reviewer cannot authorize"):
            with self.assertRaisesRegex(ValueError, "author"):
                self.validate()

        self.execution_reply["user"] = {"login": gate.CHEN_LOGIN, "id": 2}
        with self.subTest("wrong account behind matching login"):
            with self.assertRaisesRegex(ValueError, "author"):
                self.validate()

    def test_wrong_scope_or_count(self):
        self.record["scope"] = "official_final_evaluation"
        with self.assertRaisesRegex(ValueError, "Scope"):
            self.validate()
        self.record["scope"] = gate.SCOPE
        self.record["planned_calls"] = 601
        with self.assertRaisesRegex(ValueError, "call count"):
            self.validate()

    def test_missing_user_authorization(self):
        self.record["authorization"] = None
        with self.assertRaisesRegex(ValueError, "explicit authorization"):
            self.validate()

    def test_quoted_or_nonaccepting_user_authorization(self):
        self.execution_reply["body"] = "Example only:\n" + self.execution_reply["body"]
        with self.assertRaisesRegex(ValueError, "Explicit Chen execution"):
            self.validate()

    def test_receipt_must_bind_current_pins_and_historical_scope(self):
        receipt = self.execution_reply["body"]
        for old, new in (
            (self.policy_sha, "b" * 64),
            (gate.PROTOCOL_SHA, "b" * 64),
            (gate.SCOPE, "official_final_evaluation"),
            (gate.SCOPE_CONFIRMATION, ""),
        ):
            with self.subTest(field=old):
                self.execution_reply["body"] = receipt.replace(old, new)
                with self.assertRaisesRegex(ValueError, "historical scope confirmation"):
                    self.validate()

    def test_execution_authorization_precedes_current_provenance_decision(self):
        key = gate.CHEN_PROVENANCE.split("-")[-1]
        self.replies[key]["updated_at"] = "2026-01-01T00:00:05Z"
        with self.assertRaisesRegex(ValueError, "must follow"):
            self.validate()

    def test_pinned_guidance_or_provenance_text_changed(self):
        for ref in (gate.GUIDANCE, gate.CHEN_PROVENANCE):
            with self.subTest(reference=ref):
                reply = self.replies[ref.split("-")[-1]]
                original = reply["body"]
                reply["body"] += " edited"
                with self.assertRaisesRegex(ValueError, "text differs"):
                    self.validate()
                reply["body"] = original

    def test_strict_windows_parity_claim_is_rejected(self):
        self.record["provenance_decision"] = "strict_comparator_passed"
        with self.assertRaisesRegex(ValueError, "explicit authorization differ"):
            self.validate()


class IntegrityTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.packet = self.root / "packet"
        self.packet.mkdir()
        self.inputs = self.packet / "inputs.json"
        self.inputs.write_bytes(b"synthetic inputs")
        self.source = self.root / "runner.py"
        self.source.write_bytes(b"synthetic source")
        self.model = self.root / "synthetic-revision"
        self.model.mkdir()
        self.weights = self.model / "model.safetensors"
        self.weights.write_bytes(b"fabricated bytes, no model")
        self.protocol = {
            "private_preflight_artifacts_sha256": {"inputs.json": gate.sha_file(self.inputs)},
            "native_sources_sha256": {"runner.py": gate.sha_file(self.source)},
            "inference": {"model_inventory": {"revision": self.model.name, "files": {
                self.weights.name: {"bytes": self.weights.stat().st_size, "sha256": gate.sha_file(self.weights)},
            }}},
        }

    def verify(self):
        gate.verify_packet(self.root, self.packet, self.model, self.protocol)

    def test_accepts_synthetic_pins(self):
        self.verify()

    def test_existing_snapshot_cache_is_excluded_from_inventory(self):
        (self.model / ".cache").mkdir()
        self.verify()

    def test_modified_input(self):
        self.inputs.write_bytes(b"changed inputs")
        with self.assertRaisesRegex(ValueError, "packet hash differs"):
            self.verify()

    def test_modified_source(self):
        self.source.write_bytes(b"changed code")
        with self.assertRaisesRegex(ValueError, "source hash differs"):
            self.verify()

    def test_modified_model_bytes_same_size(self):
        self.weights.write_bytes(b"x" * self.weights.stat().st_size)
        with self.assertRaisesRegex(ValueError, "Model file differs"):
            self.verify()

    def test_modified_model_inventory(self):
        (self.model / "unreviewed-file").touch()
        with self.assertRaisesRegex(ValueError, "inventory differs"):
            self.verify()
