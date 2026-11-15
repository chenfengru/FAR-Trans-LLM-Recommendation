"""Private-output policy regressions in disposable Git repositories; no real data."""
import argparse
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import feature_interface_v2 as api
import freeze_seed0_features as freeze


class PrivateOutputTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "repo"
        self.root.mkdir()
        self.git("init", "--quiet")
        self.ignore("local/\n")
        self.root_patch = patch.object(api, "ROOT", self.root)
        self.root_patch.start()
        self.addCleanup(self.root_patch.stop)

    def git(self, *args):
        return subprocess.run(["git", "-c", f"safe.directory={self.root.as_posix()}",
                               "-C", str(self.root), *args], check=True, capture_output=True)

    def ignore(self, rules):
        (self.root / ".gitignore").write_text(rules, encoding="utf-8")

    def test_nonexistent_ignored_children_and_explicit_external_are_allowed(self):
        private = self.root / "local/new/nested/audit.json"
        external = Path(self.temp.name) / "external/new/audit.json"
        api.preflight_private_paths([private, external], [self.root / "public-summary.json"])
        self.assertFalse(private.parent.exists())
        self.assertFalse(external.parent.exists())

    def test_unignored_nonexistent_children_rejected_without_creating_parent(self):
        output = self.root / "publishable/new"
        with self.assertRaisesRegex(ValueError, "not verifiably Git-ignored"):
            api.preflight_private_paths(api.build_private_paths(output))
        self.assertFalse(output.parent.exists())

    def test_tracked_but_ignored_target_rejected_even_if_deleted_from_disk(self):
        target = self.root / "local/new/audit.json"
        target.parent.mkdir(parents=True)
        target.write_text("synthetic", encoding="utf-8")
        self.git("add", "--force", "--", "local/new/audit.json")
        target.unlink()
        with self.assertRaisesRegex(ValueError, "Git-tracked"):
            api.preflight_private_paths([target])
        self.assertFalse(target.exists())

    def test_ignored_parent_does_not_hide_child_exception(self):
        self.ignore("local/*\n!local/new/\nlocal/new/*\n!local/new/manifest.json\n")
        output = self.root / "local/new"
        with self.assertRaisesRegex(ValueError, "not verifiably Git-ignored"):
            api.preflight_private_paths(api.build_private_paths(output))
        self.assertFalse(output.exists())

    def test_publishable_tracked_aggregate_is_allowed_but_private_alias_is_not(self):
        report = self.root / "summary.json"
        report.write_text("{}", encoding="utf-8")
        self.git("add", "--", "summary.json")
        private = self.root / "local/new/audit.json"
        api.preflight_private_paths([private], [report])
        with self.assertRaisesRegex(ValueError, "aliases a private"):
            api.preflight_private_paths([private], [private])
        with self.assertRaisesRegex(ValueError, "aliases a private"):
            api.preflight_private_paths([private], [private.parent])
        self.assertFalse(private.parent.exists())

    def test_invalid_aggregate_parent_rejected_before_private_outputs(self):
        parent = self.root / "public-file"
        parent.write_bytes(b"preserve")
        private = self.root / "local/new/audit.json"
        with self.assertRaisesRegex(ValueError, "Aggregate output parent"):
            api.preflight_private_paths([private], [parent / "summary.json"])
        self.assertFalse(private.parent.exists())
        self.assertEqual(parent.read_bytes(), b"preserve")

    def test_build_and_export_reject_unsafe_paths_before_reading_inputs(self):
        for operation in ("build", "digests"):
            with self.subTest(operation=operation):
                output = self.root / operation
                with patch.dict(os.environ, {"PYTHONHASHSEED": "0"}), \
                     self.assertRaisesRegex(ValueError, "not verifiably Git-ignored"):
                    if operation == "build":
                        api.build_artifacts(self.root / "missing-data", self.root / "missing-baseline", output)
                    else:
                        api.export_comparison_digests(self.root / "missing-manifest", self.root / "missing-baseline", output)
                self.assertFalse(output.exists())

    def test_existing_output_is_preserved(self):
        output = self.root / "local/existing"
        output.mkdir(parents=True)
        marker = output / "marker"
        marker.write_bytes(b"preserve")
        with self.assertRaisesRegex(ValueError, "exists"):
            api.export_comparison_digests(self.root / "missing", self.root / "missing", output)
        self.assertEqual(marker.read_bytes(), b"preserve")
        self.assertEqual(list(output.iterdir()), [marker])

    def test_normal_orchestrator_preflights_second_worker_and_parent_logs(self):
        for exception in ("run-b/manifest.json", "run-a.stderr.log", "pr10-contract/reference.json",
                          "run-a/.historical-only/transactions.csv"):
            with self.subTest(exception=exception):
                parts = ("local/freeze/" + exception).split("/")
                # Keep directories traversable, ignore other children, expose just one concrete file.
                rules = "local/*\n"
                for index in range(1, len(parts) - 1):
                    directory = "/".join(parts[:index + 1])
                    rules += f"!{directory}/\n{directory}/*\n"
                self.ignore(rules + "!" + "/".join(parts) + "\n")
                output = self.root / "local/freeze"
                args = ["freeze_seed0_features.py", "--data-dir", str(self.root / "missing-data"),
                        "--baseline-dir", str(self.root / "missing-baseline"), "--old-manifest",
                        str(self.root / "missing-manifest"), "--output-dir", str(output),
                        "--summary-path", str(self.root / "summary.json"), "--gh", "unused-gh"]
                with patch.object(sys, "argv", args), patch.object(freeze, "cache_contract") as cache, \
                     patch.object(freeze, "file_sha") as read_source, \
                     self.assertRaisesRegex(ValueError, "not verifiably Git-ignored"):
                    freeze.main()
                cache.assert_not_called()
                read_source.assert_not_called()
                self.assertFalse(output.exists())
                self.assertFalse((self.root / "summary.json").exists())

    def test_digest_existing_checks_both_children_before_backup_or_input_reads(self):
        self.ignore("local/*\n!local/audit/\nlocal/audit/*\n!local/audit/seed0-v2/\n"
                    "local/audit/seed0-v2/*\n!local/audit/seed0-v2/per-user-digest-audit.json\n")
        args = argparse.Namespace(baseline_dir=self.root / "missing-baseline",
            old_manifest=self.root / "missing-manifest", output_dir=self.root / "local/freeze",
            digest_audit_dir=self.root / "local/audit", summary_path=self.root / "missing-summary")
        with self.assertRaisesRegex(ValueError, "not verifiably Git-ignored"):
            freeze.digest_existing(args)
        self.assertFalse(args.digest_audit_dir.exists())

    def test_git_verification_failure_is_closed(self):
        with patch.object(api.subprocess, "run", return_value=subprocess.CompletedProcess([], 128, b"", b"failure")), \
             self.assertRaisesRegex(ValueError, "Cannot verify Git tracking"):
            api.preflight_private_paths([self.root / "local/new/audit.json"])
        self.assertFalse((self.root / "local").exists())


if __name__ == "__main__":
    unittest.main()
