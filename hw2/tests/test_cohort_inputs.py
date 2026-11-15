"""Synthetic 100-user input contracts only. No model, labels or evaluation."""
import copy
import csv
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from hw2.inference.cohort_runner import file_hash, validated_inputs


class FrozenInputTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.base=self.root/"baseline"
        self.control=self.root/"control"
        self.base.mkdir()
        self.control.mkdir()
        self.ids=[f"SYN{i:03d}" for i in range(50)]
        self.users=[f"SYN_USER_{i:03d}" for i in range(100)]
        self.protocol=dict(users=self.users,cutoff="2021-06-01",end_exclusive="2021-07-01",
            eligible_assets=self.ids,candidate_count=50,k=10,exclude_seen=False,cohort_selection="warm")
        self.protocol["protocol_hash"]=hashlib.sha256(json.dumps(self.protocol,sort_keys=True).encode()).hexdigest()
        self.manifest=dict(schema_version=1,cutoff_exclusive="2021-06-01",
            protocol_hash=self.protocol["protocol_hash"],users=[
                dict(user_id=u,candidate_ids=self.ids[:],feature_rows=[
                    dict(candidate_id=x,prior_asset_buys=0,category_affinity=0,
                         normalized_popularity=0) for x in self.ids]) for u in self.users])
        self.contexts=[dict(user_id=u,candidate_assets=[dict(id=x) for x in self.ids])
                       for u in self.users]
        self.manifest_path=self.root/"manifest.json"
        self.shared=self.root/"shared_prompt.py"
        self.shared.write_text("# Synthetic source stub; no inference function is invoked here.\n")
        self.fallback_rows=[dict(method="custom",user_id=u,rank=i+1,ISIN=x)
            for u in self.users for i,x in enumerate(reversed(self.ids[:10]))]
        self.write()

    def write(self):
        for directory in (self.base,self.control):
            (directory/"protocol.json").write_text(json.dumps(self.protocol))
            (directory/"contexts.jsonl").write_text("".join(json.dumps(c)+"\n" for c in self.contexts))
        self.manifest_path.write_text(json.dumps(self.manifest))
        with (self.control/"predictions.csv").open("w",newline="") as f:
            w=csv.DictWriter(f,fieldnames=["method","user_id","rank","ISIN"])
            w.writeheader()
            w.writerows(self.fallback_rows)
        self.pins=dict(protocol_hash=self.protocol["protocol_hash"],input_sha256={
            "manifest":file_hash(self.manifest_path),"contexts":file_hash(self.base/"contexts.jsonl"),
            "protocol":file_hash(self.base/"protocol.json"),"fallback":file_hash(self.control/"predictions.csv"),
            "shared_prompt":file_hash(self.shared)})

    def load(self):
        return validated_inputs(self.base,self.manifest_path,self.control,self.shared,self.pins)

    def test_all_synthetic_users_and_exact_saved_fallbacks(self):
        protocol,entries,fallbacks,_=self.load()
        self.assertEqual(len(entries),100)
        self.assertEqual(sum(len(e["feature_rows"]) for e in entries),5000)
        self.assertEqual(fallbacks[self.users[0]],list(reversed(self.ids[:10])))

    def test_changed_manifest_bytes_abort(self):
        self.manifest_path.write_text(self.manifest_path.read_text()+" ")
        with self.assertRaisesRegex(ValueError,"hash differs"):
            self.load()

    def test_changed_candidate_order_even_after_hash_reseal_aborts(self):
        e=self.manifest["users"][0]
        e["candidate_ids"].reverse()
        e["feature_rows"].reverse()
        self.write()
        with self.assertRaisesRegex(ValueError,"Ordered candidate"):
            self.load()

    def test_protocol_seal_mismatch_aborts(self):
        self.protocol["cutoff"]="2022-01-01"
        self.write()
        with self.assertRaisesRegex(ValueError,"Protocol seal"):
            self.load()

    def test_missing_fallback_user_row_aborts(self):
        self.fallback_rows.pop()
        self.write()
        with self.assertRaises(ValueError):
            self.load()

    def test_duplicate_fallback_ids_abort(self):
        self.fallback_rows[1]["ISIN"]=self.fallback_rows[0]["ISIN"]
        self.write()
        with self.assertRaises(ValueError):
            self.load()

    def test_extra_future_feature_rejected(self):
        self.manifest["users"][0]["feature_rows"][0]["synthetic_future_truth"]=True
        self.write()
        with self.assertRaises(ValueError):
            self.load()

    def test_extra_user_signal_rejected(self):
        self.manifest["users"][0]["synthetic_future_truth"]="DO_NOT_TRANSMIT"
        self.write()
        with self.assertRaises(ValueError):
            self.load()

    def test_manifest_cohort_reorder_rejected(self):
        self.manifest["users"].reverse()
        self.write()
        with self.assertRaisesRegex(ValueError,"Cohort/order"):
            self.load()
