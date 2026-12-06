"""Synthetic-only regression tests for Chen's v1 May LLM prompt contract."""
import copy
from datetime import datetime
import json
import unittest
from . import prompt_contract as c


def fixture(event_count=60):
    assets = [f"INVENTED-ASSET-{i:02}" for i in range(50)]
    events = sorted(({"asset_id": assets[(i*3)%8],
                      "timestamp": datetime(2021, 4, 1+(i%28), 12, 0).isoformat(timespec="microseconds")}
                     for i in range(event_count)), key=lambda r:(r["timestamp"],r["asset_id"]))
    counts = {a:0 for a in assets}
    dates = {a:None for a in assets}
    for e in events:
        a,day = e["asset_id"],e["timestamp"][:10]
        counts[a] += 1
        dates[a] = max(dates[a] or day,day)
    features = [{"asset_id": a, "historical_buy_count": counts[a],
                 "latest_buy_day": dates[a],
                 "buy_age_days": ((c.as_day(c.CUTOFF)-c.as_day(dates[a])).days if dates[a] else None),
                 "distinct_buyers": 1+(i%7)} for i,a in enumerate(assets)]
    payload = {"user_id":"invented-user-1","ordered_candidates":assets,
               "features":features,"candidate_buy_sequence":events}
    return seal(payload)


def seal(payload):
    return {"payload":payload,
            "reference_only":{"restricted_latest_buy_top10":payload["ordered_candidates"][:10]},
            "sha256":c.digest(payload),"ordered_pool_sha256":c.digest(payload["ordered_candidates"]),
            "features_sha256":c.digest(payload["features"]),
            "sequence_sha256":c.digest(payload["candidate_buy_sequence"])}


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.record = fixture()
        self.prepared = c.prepare_prompt(self.record)

    def reject_modified(self, fn, reseal=False):
        r = copy.deepcopy(self.record)
        fn(r)
        if reseal:
            r.update(seal(r["payload"]))
        with self.assertRaises(ValueError):
            c.prepare_prompt(r)

    def test_strict_source_shape_and_no_reference_in_prompt(self):
        m = json.loads(self.prepared.user_message)
        self.assertEqual(len(m["candidate_rows"]),50)
        self.assertEqual(len(m["recent_candidate_buy_events_oldest_to_newest"]),20)
        for forbidden in ("reference_only","restricted_latest_buy","invented-user-1","INVENTED-ASSET"):
            self.assertNotIn(forbidden,self.prepared.user_message)

    def test_mapping_bijection_and_no_canonical_order_shortcut(self):
        p = self.prepared
        self.assertEqual(set(p.display_assets),set(p.canonical_assets))
        self.assertEqual(set(dict(p.alias_to_asset).values()),set(p.canonical_assets))
        self.assertNotEqual(p.display_assets[:10],p.canonical_assets[:10])
        self.assertNotEqual([dict(p.alias_to_asset)[f"C{i:02}"] for i in range(1,11)],list(p.canonical_assets[:10]))

    def test_separate_alias_and_display_seeds(self):
        alias = c.prepare_prompt(self.record, alias_seed=123)
        display = c.prepare_prompt(self.record, display_seed=123)
        self.assertEqual(alias.display_assets,self.prepared.display_assets)
        self.assertNotEqual(alias.alias_to_asset,self.prepared.alias_to_asset)
        self.assertEqual(display.alias_to_asset,self.prepared.alias_to_asset)
        self.assertNotEqual(display.display_assets,self.prepared.display_assets)

    def test_canonical_reordering_does_not_change_messages(self):
        p = copy.deepcopy(self.record["payload"])
        by_asset = {r["asset_id"]:r for r in p["features"]}
        p["ordered_candidates"].reverse()
        p["features"] = [by_asset[a] for a in p["ordered_candidates"]]
        alt = c.prepare_prompt(seal(p))
        self.assertEqual(alt.user_message,self.prepared.user_message)
        self.assertEqual(alt.alias_to_asset,self.prepared.alias_to_asset)

    def test_transmitted_features_stay_tied_to_original_asset(self):
        mapping = dict(self.prepared.alias_to_asset)
        old = {r["asset_id"]:r for r in self.record["payload"]["features"]}
        for row in json.loads(self.prepared.user_message)["candidate_rows"]:
            for k in ("historical_buy_count","latest_buy_day","buy_age_days","distinct_buyers"):
                self.assertEqual(row[k],old[mapping[row["alias"]]][k])

    def test_event_cap_preserves_last_twenty_and_repeats(self):
        display = json.loads(self.prepared.user_message)
        mapping = dict(self.prepared.alias_to_asset)
        actual = [{"asset_id":mapping[r["alias"]],"timestamp":r["timestamp"]}
                  for r in display["recent_candidate_buy_events_oldest_to_newest"]]
        self.assertEqual(actual,self.record["payload"]["candidate_buy_sequence"][-20:])
        self.assertTrue(display["history_policy"]["truncated"])
        short = json.loads(c.prepare_prompt(fixture(3)).user_message)
        self.assertFalse(short["history_policy"]["truncated"])

    def test_hash_and_leak_field_rejections(self):
        self.reject_modified(lambda r:r["payload"]["features"][0].update(distinct_buyers=99))
        self.reject_modified(lambda r:r["payload"].update(future_truth=["A"]))
        self.reject_modified(lambda r:r["reference_only"].update(labels=["A"]))

    def test_future_event_rejected_even_if_resealed(self):
        self.reject_modified(lambda r:r["payload"]["candidate_buy_sequence"][-1].update(
            timestamp="2021-05-01T00:00:00.000000"),reseal=True)

    def test_bad_last_date_and_age_rejected(self):
        self.reject_modified(lambda r:r["payload"]["features"][0].update(
            latest_buy_day="2021-05-01",buy_age_days=0),reseal=True)

    def test_sequence_and_feature_counts_must_agree(self):
        self.reject_modified(lambda r:r["payload"]["features"][0].update(
            historical_buy_count=999),reseal=True)

    def test_strict_json_topten_and_inverse_mapping(self):
        aliases = [a for a,_ in self.prepared.alias_to_asset]
        self.assertEqual(c.decode_alias_top10(json.dumps(aliases[:10]),self.prepared),
                         [asset for _,asset in self.prepared.alias_to_asset][:10])
        for bad in ("bad",json.dumps(aliases[:9]),json.dumps(aliases[:9]+[aliases[0]]),
                    json.dumps(aliases[:9]+["C51"]),json.dumps({"rank":aliases[:10]})):
            with self.assertRaises(ValueError):
                c.decode_alias_top10(bad,self.prepared)

    def test_determinism_and_prompt_hash(self):
        self.assertEqual(self.prepared,c.prepare_prompt(copy.deepcopy(self.record)))
        self.assertEqual(self.prepared.prompt_sha256,c.digest(self.prepared.to_messages()))

    def test_outcome_blind_sample_order_invariant(self):
        users = [f"USER-{i:03}" for i in range(300)]
        a = c.outcome_blind_sample(users,n=200)
        self.assertEqual(a,c.outcome_blind_sample(list(reversed(users)),n=200))
        self.assertEqual(len(set(a)),200)
        with self.assertRaises(ValueError):
            c.outcome_blind_sample(users,n=301)

    def test_no_native_eos_claim_or_gpu_dependency(self):
        self.assertFalse(hasattr(self.prepared,"eos_observed"))
        self.assertNotIn("cuda",self.prepared.user_message.lower())


if __name__ == "__main__":
    unittest.main()
