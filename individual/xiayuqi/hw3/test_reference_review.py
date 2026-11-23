"""Source-backed synthetic integration review of pinned PR #16 (no real data).

Set HW3_REFERENCE_ROOT to its isolated ef63dd5 checkout; required, never skipped.
"""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import independent_builder as own
from test_independent_builder import fixture
from validate_builders import PINS, revision


class ReferenceReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(os.environ["HW3_REFERENCE_ROOT"]).resolve()
        own.require(revision(cls.root) == PINS["reference"], "Reference revision differs")
        sys.path.insert(0, str(cls.root))
        from hw3.manifest import build
        cls.ref = build
        cls.teacher = own.load_module(own.ROOT / "third_party/teacher_far_trans/starter.py", "reference_test_teacher")

    def make(self, root):
        fixture(root)
        return self.ref.build_window(root, "2021-03-01", "2021-04-01", 3)

    def test_full_pipeline_features_and_pool_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            expected = self.make(root)
            independent = own.build(root, "2021-03-01", "2021-04-01", 3, self.teacher)
            result, differences = own.compare(independent, expected)
            self.assertEqual(result["same_serialized_features"], 3)
            self.assertEqual(result["same_order"], 3)
            self.assertFalse(differences)
            self.assertEqual(own.fingerprints(independent), own.fingerprints(expected))

    def test_future_mutation_and_physical_removal_keep_payload(self):
        with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
            clean = self.make(Path(first))
            fixture(Path(second), future=True)
            future = self.ref.build_window(Path(second), "2021-03-01", "2021-04-01", 3)
            self.assertNotEqual(clean["protocol"]["source_sha256"], future["protocol"]["source_sha256"])
            self.assertEqual(own.canonical(clean["manifest"]["users"]), own.canonical(future["manifest"]["users"]))
            self.assertEqual(clean["payload_digests"], future["payload_digests"])

    def test_pr16_rejects_existing_and_public_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bundle = self.make(root)
            existing = root / "existing"
            existing.mkdir()
            sentinel = existing / "keep.txt"
            sentinel.write_text("synthetic sentinel", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                self.ref.save_window(bundle, existing)
            self.assertEqual(sentinel.read_text(encoding="utf-8"), "synthetic sentinel")
            with self.assertRaises(ValueError):
                self.ref.save_window(bundle, self.root / "docs/synthetic-unignored-output")

    def test_pr16_external_output_exception_is_explicit_review_finding(self):
        # Reproduce the inherited external-path allowance, do not weaken our guard.
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bundle = self.make(root)
            target = root / "external-not-git-ignored"
            provenance = self.ref.save_window(bundle, target)
            self.assertTrue((target / "manifest.json").is_file())
            self.assertEqual(provenance["selected_users"], 3)
            with self.assertRaises(ValueError):
                own.private_directory(root / "our-external-rejected")

    def test_cli_exclusion_checksum_and_temporal_guards(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            prior = root / "prior.json"
            prior.write_text(json.dumps({"cutoff_exclusive": "2021-04-01", "users": [{"user_id": "SYN-U"}]}))
            checksum = hashlib.sha256(prior.read_bytes()).hexdigest()
            argv = ["build", "--data-dir", str(root), "--cutoff", "2021-04-01", "--end-exclusive", "2021-05-01",
                    "--size", "3", "--exclude-manifest", str(prior), "--output-dir", str(root / "unused")]
            for pin in ("0" * 64, checksum):
                with patch.object(sys, "argv", argv + ["--exclude-manifest-sha256", pin]), \
                     contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                    self.ref.main()
                self.assertEqual(error.exception.code, 2)
            self.assertFalse((root / "unused").exists())

    def test_cli_valid_earlier_manifest_excludes_exact_users(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fixture(root)
            prior = self.ref.build_window(root, "2021-03-01", "2021-04-01", 1)
            prior_file = root / "prior.json"
            own.save(prior_file, prior["manifest"])
            output = root / "april"
            argv = ["build", "--data-dir", str(root), "--cutoff", "2021-04-01", "--end-exclusive", "2021-05-01",
                    "--size", "2", "--exclude-manifest", str(prior_file), "--exclude-manifest-sha256",
                    own.sha(prior_file.read_bytes()), "--output-dir", str(output)]
            with patch.object(sys, "argv", argv), contextlib.redirect_stdout(io.StringIO()):
                self.ref.main()
            protocol = json.loads((output / "protocol.json").read_bytes())
            self.assertEqual(protocol["users"], own.select({"SYN-U0", "SYN-U1", "SYN-U2"}, 2,
                                                          excluded=prior["protocol"]["users"]))
            self.assertEqual(protocol["excluded_user_count"], 1)


if __name__ == "__main__":
    unittest.main()
