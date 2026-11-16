"""Team/original API and CLI parity using only existing invented-data fixtures."""
import contextlib
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import types
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

from hw2._yuqi_interfaces import IMPLEMENTATION_DIR, load_implementation
from hw2.evaluation import evaluate_runs as team_evaluator
from hw2.ranking import features

# The historical fixture module itself imports the original freeze orchestrator.
# Resolve that test-only flat import without changing production import paths.
_previous_path = sys.path[:]
try:
    sys.path.insert(0, str(IMPLEMENTATION_DIR))
    from individual.xiayuqi.hw2 import test_evaluation_handoff as evaluation_fixtures
    from individual.xiayuqi.hw2 import test_feature_interface_v2 as feature_fixtures
finally:
    sys.path[:] = _previous_path

original_features = load_implementation("feature_interface_v2")
original_evaluator = load_implementation("evaluate_runs")
ROOT = IMPLEMENTATION_DIR.parents[2]


class EntryPointTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)

    def fixture(self, cls):
        fixture = cls(methodName="runTest")
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        return fixture

    def launch(self, kind, entry, args, seed="0"):
        filename = "feature_interface_v2.py" if kind == "features" else "evaluate_runs.py"
        module = "hw2.ranking.features" if kind == "features" else "hw2.evaluation.evaluate_runs"
        if entry == "original":
            command = [str(IMPLEMENTATION_DIR / filename)]
        elif entry == "module":
            command = ["-m", module]
        else:
            command = [str(ROOT / Path(*module.split(".")).with_suffix(".py"))]
        environment = dict(os.environ, PYTHONHASHSEED=seed, PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")
        for secret in ("GH_TOKEN", "GITHUB_TOKEN"):
            environment.pop(secret, None)
        return subprocess.run([sys.executable, "-B", *command, *map(str, args)], cwd=ROOT,
                              env=environment, capture_output=True, text=True, encoding="utf-8", timeout=45)

    def evaluation_args(self, fixture, output):
        return ["--data-dir", fixture.data, "--baseline-run", fixture.baseline,
                "--control-run", fixture.control, "--llm-run", fixture.llm,
                "--feature-manifest", fixture.manifest, "--feature-manifest-sha256", fixture.manifest_sha,
                "--output-dir", output]

    def test_api_objects_are_originals_and_import_path_is_restored(self):
        previous = sys.path[:]
        self.assertIs(load_implementation("feature_interface_v2"), original_features)
        self.assertIs(load_implementation("evaluate_runs"), original_evaluator)
        self.assertEqual(sys.path, previous)
        for team, original in ((features, original_features), (team_evaluator, original_evaluator)):
            for name in team.__all__:
                self.assertIs(getattr(team, name), getattr(original, name), name)
        conflict = types.ModuleType("feature_manifest")
        conflict.__file__ = str(self.root / "unrelated.py")
        with patch.dict(sys.modules, {"feature_manifest": conflict}), self.assertRaisesRegex(ImportError, "Conflicting"):
            load_implementation("evaluate_runs")

    def test_feature_cli_freeze_consumers_and_digest_bytes_match(self):
        fixture = self.fixture(feature_fixtures.ConfigurableInterfaceTests)
        outputs, provenance = [], []
        for entry in ("original", "module", "script"):
            output = self.root / entry
            completed = self.launch("features", entry, ["freeze", "--data-dir", fixture.data,
                "--baseline-dir", fixture.baseline, "--output-dir", output])
            self.assertEqual(completed.returncode, 0, completed.stderr)
            outputs.append(output)
            record = json.loads((output / "provenance.json").read_bytes())
            for dynamic in ("pid", "elapsed_seconds"):
                record.pop(dynamic)
            provenance.append(record)
        self.assertEqual(provenance, [provenance[0]] * 3)
        for name in ("manifest.json", "frozen-baseline/protocol.json", "frozen-baseline/contexts.jsonl", "per-user-audit.json"):
            self.assertEqual([(output / name).read_bytes() for output in outputs], [(outputs[0] / name).read_bytes()] * 3)
        document = features.load_manifest(outputs[0] / "manifest.json", provenance[0]["manifest_sha256"],
                                          outputs[0] / "frozen-baseline")
        uid = document["users"][0]["user_id"]
        self.assertEqual(features.rows_for_user(document, uid), original_features.rows_for_user(document, uid))
        self.assertEqual(features.prompt_for_user(document, uid), original_features.prompt_for_user(document, uid))
        for entry in ("original", "module", "script"):
            completed = self.launch("features", entry, ["digests", "--manifest", outputs[0] / "manifest.json",
                "--baseline-dir", outputs[0] / "frozen-baseline", "--output-dir", self.root / f"digest-{entry}"])
            self.assertEqual(completed.returncode, 0, completed.stderr)
        for name in ("comparison-digests.json", "per-user-digest-audit.json"):
            contents = [(self.root / f"digest-{entry}" / name).read_bytes() for entry in ("original", "module", "script")]
            self.assertEqual(contents, [contents[0]] * 3)

    def test_six_method_cli_results_pairing_accounting_and_private_rows_match(self):
        fixture = self.fixture(evaluation_fixtures.ExplicitPathIntegrationTests)
        summaries, private, reports = [], [], []
        for entry in ("original", "module", "script"):
            output = self.root / entry
            completed = self.launch("evaluation", entry, self.evaluation_args(fixture, output))
            self.assertEqual(completed.returncode, 0, completed.stderr)
            summary = json.loads((output / "summary.json").read_bytes())
            elapsed = summary.pop("evaluation_elapsed_seconds")
            summaries.append(summary)
            private.append((output / "paired-per-user.jsonl").read_bytes())
            report = (output / "SUMMARY.md").read_text(encoding="utf-8")
            elapsed_line = f"Evaluation-only validation elapsed: {elapsed:.6f} s (not recommendation runtime)."
            self.assertEqual(report.count(elapsed_line), 1)
            reports.append(report.replace(elapsed_line, "Evaluation-only validation elapsed: <process-dependent>."))
            self.assertNotIn('"user_id"', json.dumps(summary))
            self.assertNotIn("U000", completed.stdout)
            execution = json.loads((output / "execution-private.json").read_bytes())
            self.assertEqual(execution["data_dir"], str(fixture.data.resolve()))
            again = self.launch("evaluation", entry, self.evaluation_args(fixture, output))
            self.assertNotEqual(again.returncode, 0)
            self.assertIn("output exists", again.stderr)
        self.assertEqual(summaries, [summaries[0]] * 3)
        self.assertEqual(private, [private[0]] * 3)
        self.assertEqual(reports, [reports[0]] * 3)
        self.assertEqual(summaries[0]["pairs_available"], 15)
        self.assertEqual(len(private[0].splitlines()), 1500)
        pair = next(row for row in summaries[0]["paired_comparisons"]
                    if row["method"] == "LLM" and row["comparator"] == "Deterministic control")
        self.assertEqual(pair["all_users"]["users"], 100)
        self.assertAlmostEqual(pair["all_users"]["mean_difference"], -0.005)
        self.assertEqual(pair["nonempty_truth_users"]["users"], 1)
        llm = summaries[0]["rows"][-1]
        self.assertEqual((llm["originally_valid_llm_outputs"], llm["valid_after_allowed_parsing"]), (98, 99))
        self.assertEqual(llm["deterministic_control_fallback_cases"], 1)

    def test_cli_invalid_manifest_and_candidate_order_errors_match_without_outputs(self):
        fixture = self.fixture(evaluation_fixtures.ExplicitPathIntegrationTests)
        for mutation in ("hash", "order", "accounting"):
            document = json.loads(fixture.manifest.read_bytes())
            metadata_path = fixture.llm / "evaluation-run.json"
            original_metadata = metadata_path.read_bytes()
            original_manifest = fixture.manifest.read_bytes()
            if mutation == "order":
                document["users"][0]["candidate_ids"].reverse()
                fixture.manifest.write_text(json.dumps(document), encoding="utf-8")
                fixture.manifest_sha = hashlib.sha256(fixture.manifest.read_bytes()).hexdigest()
            elif mutation == "hash":
                fixture.manifest_sha = "0" * 64
            else:
                metadata = json.loads(original_metadata)
                metadata.pop("event_schema_version")
                metadata_path.write_text(json.dumps(metadata), encoding="utf-8")
            errors = []
            for entry in ("original", "module", "script"):
                output = self.root / f"{mutation}-{entry}"
                completed = self.launch("evaluation", entry, self.evaluation_args(fixture, output))
                self.assertNotEqual(completed.returncode, 0)
                errors.append(completed.stderr.strip().splitlines()[-1])
                self.assertFalse(output.exists())
            self.assertEqual(errors, [errors[0]] * 3)
            self.assertIn({"hash": "byte hash differs", "order": "ordered pools differ",
                           "accounting": "event_schema_version=2"}[mutation], errors[0])
            fixture.manifest.write_bytes(original_manifest)
            metadata_path.write_bytes(original_metadata)
            fixture.manifest_sha = hashlib.sha256(original_manifest).hexdigest()

    def test_evaluation_main_ignored_output_and_no_overwrite_match(self):
        fixture = self.fixture(evaluation_fixtures.ExplicitPathIntegrationTests)
        repo = self.root / "git-sandbox"
        repo.mkdir()
        subprocess.run(["git", "-c", f"safe.directory={repo.as_posix()}", "-C", str(repo), "init", "--quiet"],
                       check=True, capture_output=True)
        (repo / ".gitignore").write_text("private/\n", encoding="utf-8")
        summaries, private = [], []
        with patch.object(original_evaluator, "ROOT", repo), patch.dict(os.environ, {"PYTHONHASHSEED": "0"}), \
             contextlib.redirect_stdout(io.StringIO()):
            for name, api in (("original", original_evaluator), ("team", team_evaluator)):
                output = repo / "private" / name
                args = [str(api.__file__), *map(str, self.evaluation_args(fixture, output))]
                with patch.object(sys, "argv", args):
                    api.main()
                    with self.assertRaisesRegex(ValueError, "output exists"):
                        api.main()
                summary = json.loads((output / "summary.json").read_bytes())
                summary.pop("evaluation_elapsed_seconds")
                summaries.append(summary)
                private.append((output / "paired-per-user.jsonl").read_bytes())
        self.assertEqual(summaries[0], summaries[1])
        self.assertEqual(private[0], private[1])

    def test_cli_help_and_missing_arguments_remain_available(self):
        for kind, expected_flag in (("features", "--baseline-dir"), ("evaluation", "--baseline-run")):
            errors = []
            for entry in ("original", "module", "script"):
                help_result = self.launch(kind, entry, ["--help"])
                self.assertEqual(help_result.returncode, 0, help_result.stderr)
                self.assertIn(expected_flag, help_result.stdout)
                missing = self.launch(kind, entry, [])
                self.assertEqual(missing.returncode, 2)
                errors.append(missing.stderr.strip().split(": error: ")[-1])
            self.assertEqual(errors, [errors[0]] * 3)

    def test_cli_unignored_destinations_fail_before_missing_input_reads(self):
        for kind in ("features", "evaluation"):
            errors = []
            for entry in ("original", "module", "script"):
                output = ROOT / f"team-entrypoint-rejected-{uuid.uuid4().hex}"
                if kind == "features":
                    args = ["digests", "--manifest", self.root / "missing", "--baseline-dir", self.root / "missing"]
                else:
                    args = ["--data-dir", self.root / "missing", "--baseline-run", self.root / "missing"]
                completed = self.launch(kind, entry, [*args, "--output-dir", output])
                self.assertNotEqual(completed.returncode, 0)
                self.assertIn("Git-ignored", completed.stderr)
                self.assertFalse(output.exists())
                errors.append(completed.stderr.strip().splitlines()[-1].split(": team-entrypoint")[0])
            self.assertEqual(errors, [errors[0]] * 3)

    def test_feature_git_ignored_and_child_exception_policies_are_shared(self):
        fixture = self.fixture(feature_fixtures.ConfigurableInterfaceTests)
        repo = self.root / "git-sandbox"
        repo.mkdir()
        command = ["git", "-c", f"safe.directory={repo.as_posix()}", "-C", str(repo)]
        subprocess.run([*command, "init", "--quiet"], check=True, capture_output=True)
        (repo / ".gitignore").write_text("private/\n", encoding="utf-8")
        with patch.object(original_features, "ROOT", repo), patch.dict(os.environ, {"PYTHONHASHSEED": "0"}), \
             contextlib.redirect_stdout(io.StringIO()):
            for name, api in (("original", original_features), ("team", features)):
                output = repo / "private" / name
                api.build_artifacts(fixture.data, fixture.baseline, output, regenerate_freeze=True)
                with self.assertRaisesRegex(ValueError, "Output exists"):
                    api.build_artifacts(fixture.data, fixture.baseline, output)
            self.assertEqual((repo / "private/original/manifest.json").read_bytes(),
                             (repo / "private/team/manifest.json").read_bytes())
            (repo / ".gitignore").write_text("private/*\n!private/rejected/\nprivate/rejected/*\n"
                                              "!private/rejected/manifest.json\n", encoding="utf-8")
            for api in (original_features, features):
                with self.assertRaisesRegex(ValueError, "not verifiably Git-ignored"):
                    api.build_artifacts(fixture.data, fixture.baseline, repo / "private/rejected")
                self.assertFalse((repo / "private/rejected").exists())

    def test_seed_guard_is_preserved_in_both_clis(self):
        for kind in ("features", "evaluation"):
            for entry in ("original", "module", "script"):
                output = self.root / f"{kind}-{entry}"
                args = (["freeze", "--data-dir", self.root, "--baseline-dir", self.root] if kind == "features"
                        else ["--data-dir", self.root, "--baseline-run", self.root])
                completed = self.launch(kind, entry, [*args, "--output-dir", output], seed="1")
                self.assertNotEqual(completed.returncode, 0)
                self.assertIn("fresh", completed.stderr)
                self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
