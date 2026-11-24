"""Source-pinned synthetic regression for PR26; no private artifacts or real labels.

Set APRIL_LABEL_FREE_REVIEW_ROOT to a clean detached 89b409f checkout. The known
renderer defect is explicitly expectedFailure, not a passing acceptance check.
"""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import unittest


SOURCE = "89b409f337ab9c0330a6a7f8be27db9610bbca20"


class AprilResultsRendererReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        selected = os.environ.get("APRIL_LABEL_FREE_REVIEW_ROOT")
        if not selected:
            raise RuntimeError("Set APRIL_LABEL_FREE_REVIEW_ROOT to the clean pinned PR26 checkout")
        cls.root = Path(selected).resolve()
        git = ["git", "-c", f"safe.directory={cls.root.as_posix()}", "-C", str(cls.root)]
        head = subprocess.check_output(git + ["rev-parse", "HEAD"], text=True).strip()
        if head != SOURCE or subprocess.check_output(git + ["diff", "HEAD", "--"]):
            raise RuntimeError("Review source revision/content differs")
        cls.previous = sys.path[:]
        sys.path.append(str(cls.root))
        from hw3.analysis.april300_label_free import chinese_report
        from hw3.analysis.label_free_metrics import analyze
        from hw3.tests.test_april300_label_free import fixture, set_attempt
        for name in ("hw3.analysis.april300_label_free", "hw3.analysis.label_free_metrics",
                     "hw3.tests.test_april300_label_free"):
            module = sys.modules[name]
            if not Path(module.__file__).resolve().is_relative_to(cls.root):
                raise RuntimeError("Unexpected review module location")
        cls.report = staticmethod(chinese_report)
        cls.analyze = staticmethod(analyze)
        cls.fixture = staticmethod(fixture)
        cls.set_attempt = staticmethod(set_attempt)
        cls.source_bytes = {name: (cls.root / name).read_bytes() for name in (
            "hw3/analysis/april300_label_free.py", "hw3/analysis/label_free_metrics.py")}

    @classmethod
    def tearDownClass(cls):
        sys.path[:] = cls.previous
        for name, content in cls.source_bytes.items():
            if hashlib.sha256((cls.root / name).read_bytes()).digest() != hashlib.sha256(content).digest():
                raise AssertionError("Review source bytes were modified")

    def setUp(self):
        documents = self.fixture()
        self.set_attempt(*documents, 0, "A1", malformed=True)
        self.summary, _ = self.analyze(*documents)
        if (self.summary["both_raw_valid_ranking"]["users"] != 0
                or self.summary["both_raw_valid_ranking"]["mean_asset_overlap_at_10"] is not None):
            raise AssertionError("Synthetic empty-population precondition failed")
        self.summary.update(sealed_evidence=dict(manifest_entries=0, journal_events=0, raw_spools=0),
                            analysis_source_revision="SYNTHETIC-REVIEW-ONLY", synthetic_test_results=[])

    @unittest.expectedFailure
    def test_report_should_render_undefined_both_valid_values_without_exception(self):
        rendered = self.report(self.summary)
        self.assertIsInstance(rendered, bytes)
        self.assertTrue(rendered)


if __name__ == "__main__":
    unittest.main()
