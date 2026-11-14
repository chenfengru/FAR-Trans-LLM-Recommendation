"""Invented IDs and numbers only: these tests are not inference results."""
import json
import unittest
import copy
import tempfile
from pathlib import Path
from unittest.mock import patch
from hw2.inference.output_validation import parse_ranking
from hw2.inference import run_smoke


class CompletionTests(unittest.TestCase):
    def setUp(self):
        self.ids = [f"SYN{i:03d}" for i in range(50)]

    def test_valid_json_array(self):
        self.assertEqual(parse_ranking(json.dumps(self.ids[:10]), self.ids), self.ids[:10])

    def test_outer_whitespace_is_json_whitespace(self):
        self.assertEqual(parse_ranking(" \n" + json.dumps(self.ids[:10]) + "\n", self.ids), self.ids[:10])

    def test_no_fence_or_commentary_repair(self):
        for text in ("Here: " + json.dumps(self.ids[:10]),
                     "```json\n" + json.dumps(self.ids[:10]) + "\n```"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                parse_ranking(text, self.ids)

    def test_reject_duplicate_outside_and_wrong_count(self):
        for ids in (self.ids[:9], self.ids[:11], [self.ids[0]]*10,
                    self.ids[:9] + ["OUTSIDE"]):
            with self.subTest(ids=ids), self.assertRaises(ValueError):
                parse_ranking(json.dumps(ids), self.ids)

    def test_reject_nonstring_and_wrong_container(self):
        for obj in ({"ranked_ids": self.ids[:10]}, self.ids[:9]+[True],
                    self.ids[:9]+[1], None):
            with self.subTest(obj=obj), self.assertRaises(ValueError):
                parse_ranking(json.dumps(obj), self.ids)

    def test_reject_truncated_json(self):
        with self.assertRaises(ValueError):
            parse_ranking(json.dumps(self.ids[:10])[:-1], self.ids)

    def test_nonmutation(self):
        before = self.ids[:]
        parse_ranking(json.dumps(self.ids[:10]), self.ids)
        self.assertEqual(self.ids, before)


class SyntheticContractTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.ids = [f"SYN{i:03d}" for i in range(50)]
        self.rows = [dict(candidate_id=i, prior_asset_buys=0, category_affinity=0,
                          normalized_popularity=0) for i in self.ids]
        self.protocol = dict(cutoff="2021-06-01", users=[f"SYN_USER_{i:03d}" for i in range(100)])
        self.protocol["protocol_hash"] = run_smoke.hashlib.sha256(
            json.dumps(self.protocol, sort_keys=True).encode()).hexdigest()
        self.manifest = dict(schema_version=1, cutoff_exclusive="2021-06-01",
            protocol_hash=self.protocol["protocol_hash"],
            users=[dict(user_id=u, candidate_ids=self.ids[:], feature_rows=copy.deepcopy(self.rows))
                   for u in self.protocol["users"]])
        self.contexts = [dict(user_id=u, candidate_assets=[dict(id=i) for i in self.ids],
                             profile={"SYNTHETIC_EXTRA_CONTEXT": "NEVER_TRANSMIT"})
                         for u in self.protocol["users"]]
        self.prompt_path = self.directory / "feature_prompt.py"
        self.prompt_path.write_text(
            'import json\nFEATURE_FIELDS=("candidate_id","prior_asset_buys","category_affinity","normalized_popularity")\n'
            'def build_feature_prompt(ids, rows):\n'
            '    return "Rows:\\n"+json.dumps([[r[k] for k in FEATURE_FIELDS] for r in rows])\n')
        self.write_contract()

    def write_contract(self):
        (self.directory / "protocol.json").write_text(json.dumps(self.protocol))
        self.manifest_path = self.directory / "manifest.json"
        self.manifest_path.write_text(json.dumps(self.manifest))
        (self.directory / "contexts.jsonl").write_text(
            "".join(json.dumps(c)+"\n" for c in self.contexts))

    def load(self):
        with patch.multiple(run_smoke,
                MANIFEST_SHA=run_smoke.sha(self.manifest_path),
                PROMPT_SHA=run_smoke.sha(self.prompt_path),
                CONTEXT_SHA=run_smoke.sha(self.directory / "contexts.jsonl"),
                PROTOCOL_SHA=self.protocol["protocol_hash"]):
            return run_smoke.load_inputs(self.directory, self.manifest_path, self.prompt_path)

    def test_exactly_first_three_and_no_extra_context(self):
        entries, shared = self.load()
        self.assertEqual([e["user_id"] for e in entries], self.protocol["users"][:3])
        for e in entries:
            self.assertNotIn("NEVER_TRANSMIT",
                             shared.build_feature_prompt(e["candidate_ids"], e["feature_rows"]))

    def test_reject_candidate_order_mismatch(self):
        self.manifest["users"][0]["candidate_ids"].reverse()
        self.write_contract()
        with self.assertRaisesRegex(ValueError, "Ordered candidate"):
            self.load()

    def test_reject_extra_feature_label(self):
        self.manifest["users"][0]["feature_rows"][0]["synthetic_future_truth"] = True
        self.write_contract()
        with self.assertRaises(ValueError):
            self.load()

    def test_reject_unquantized_feature(self):
        self.manifest["users"][0]["feature_rows"][0]["category_affinity"] = 0.1234567
        self.write_contract()
        with self.assertRaises(ValueError):
            self.load()


class ReadIsolationTests(unittest.TestCase):
    def test_reject_evaluation_artifact_open_events(self):
        for name in ("transactions.csv", "per_user.csv", "metrics.json", "verification-example.json"):
            with self.subTest(name=name), self.assertRaises(PermissionError):
                run_smoke.deny_evaluation_artifacts("open", (name, "r", 0))

    def test_allow_manifest_protocol_and_library_access(self):
        for name in ("manifest.json", "protocol.json", "tokenizer.json", "model.safetensors"):
            run_smoke.deny_evaluation_artifacts("open", (name, "r", 0))
