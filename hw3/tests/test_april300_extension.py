"""Invented feature-mask, protected-ranking and paired-score tests."""

from copy import deepcopy
import csv
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from hw2.ranking.scoring import rank_top10
from hw3.analysis.april300_accuracy_handoff import verify_predictions
from hw3.analysis.april300_baselines import build_baselines
from hw3.analysis.april300_extension_rankings import (
    VARIANTS, agreement_gate, feature_rankings, generate_rankings, plan, protected_top10,
)
from hw3.analysis.april300_extension_scoring import score_extension
from hw3.evaluation import checks as c
from hw3.tests.april300_accuracy_fixture import make_case
from hw3.tests.synthetic_evaluator_fixture import make_example, raw_for_assets
from third_party.teacher_far_trans import starter


OUTSIDE = "SYN-OUTSIDE-POOL"


def predictions_fixture(users=4):
    inputs, _, _ = make_example()
    prototype = inputs["users"][0]
    pool = prototype["candidate_ids"]
    control = rank_top10(pool, prototype["feature_rows"])
    remainder = [asset for asset in pool if asset not in control]
    a0, latest = remainder[:10], remainder[10:20]
    user_ids = [f"SYN-APRIL-USER-{index:03d}" for index in range(users)]
    inputs["protocol"].update(users=user_ids, cutoff="2021-04-01", end_exclusive="2021-05-01")
    inputs["users"] = []
    normalized = dict(schema=c.ATTEMPT_SCHEMA, protocol_hash=inputs["protocol"]["protocol_hash"], records=[])
    native = dict(schema="hw3-native-attempts-v1", contract_sha256=c.sha(b"synthetic run"), records=[])
    for uid in user_ids:
        frozen = dict(deepcopy(prototype), user_id=uid, control_asset_ids=list(control))
        inputs["users"].append(frozen)
        for arm in c.ARMS:
            binding = frozen["arms"][arm]
            ranking = a0 if arm == "A0" else a0[::-1]
            text = raw_for_assets(frozen, arm, ranking)
            projection = dict(user_id=uid, arm=arm, mapping_sha256=binding["mapping_sha256"],
                              settings_sha256=binding["settings_sha256"], status="returned")
            normalized["records"].append(dict(projection, raw_text=text))
            identity = c.sha(c.canonical([uid, arm]))
            native["records"].append(dict(
                projection, identity=identity, attempt_number=1, raw_valid=True, native_complete=True,
                repaired=False, final_asset_ids=list(ranking), fallback=None, parent_error=None,
                result=dict(identity=identity, raw_text=text, finish_reason="stop", terminal_token_is_eos=True),
            ))
    normalized["inputs_sha256"] = c.sha(c.canonical(inputs))
    bodies = tuple(c.canonical(doc) for doc in (inputs, normalized, native))
    pins = dict(zip(("inputs", "normalized", "native"), map(c.sha, bodies)),
                contract=native["contract_sha256"])
    return verify_predictions(*bodies, pins=pins), {uid: list(latest) for uid in user_ids}


def feature_fixture():
    # Reverse lexical asset order so an alphabetical tie break fails.
    candidates = [f"SYN-FEATURE-{index:02d}" for index in reversed(range(50))]
    terms = [(3, 0, 0), (0, 0.6, 0.6), (1, 0.5, 0.2), (0, 0, 0.9), (0, 0.900001, 0)]
    rows = [
        dict(candidate_id=asset, prior_asset_buys=buy, category_affinity=affinity,
             normalized_popularity=popularity)
        for asset, (buy, affinity, popularity) in zip(candidates, terms + [(0, 0, 0)] * 45)
    ]
    return candidates, rows


def make_truth(inputs, positives):
    protocol = inputs["protocol"]
    return dict(
        schema=c.TRUTH_SCHEMA, protocol_hash=protocol["protocol_hash"], inputs_sha256=c.sha(c.canonical(inputs)),
        users=[dict(user_id=uid, relevant_asset_ids=sorted(positives.get(uid, ()))) for uid in protocol["users"]],
    )


class FeatureMaskTests(unittest.TestCase):
    def test_exact_rank_order_for_every_mask(self):
        candidates, rows = feature_fixture()
        before = deepcopy((candidates, rows))
        variants = feature_rankings(candidates, rows)
        # These top-five orders follow the integer-scaled score by hand.
        expected = {
            "control_full": (1, 2, 0, 4, 3),
            "no_buy_count": (1, 4, 3, 2, 0),
            "no_category_affinity": (0, 3, 1, 2, 4),
            "no_popularity": (0, 4, 2, 1, 3),
            "buy_count_only": (0, 2, 1, 3, 4),
            "popularity_only": (3, 1, 2, 0, 4),
        }
        self.assertEqual(set(variants), set(expected))
        self.assertEqual(variants["control_full"], rank_top10(candidates, rows))
        for method, indices in expected.items():
            with self.subTest(method=method):
                self.assertEqual(variants[method], [candidates[i] for i in (*indices, *range(5, 10))])
        self.assertEqual((candidates, rows), before)

    def test_buy_cap_tie_uses_original_candidate_index(self):
        candidates, rows = feature_fixture()
        rows[-1]["prior_asset_buys"] = 90
        ranking = feature_rankings(candidates, rows)["buy_count_only"]
        self.assertEqual(ranking[:3], [candidates[0], candidates[-1], candidates[2]])

    def test_unquantized_feature_is_rejected(self):
        candidates, rows = feature_fixture()
        rows[0]["normalized_popularity"] = 0.0000001
        with self.assertRaises(ValueError):
            feature_rankings(candidates, rows)


class ProtectedRankingTests(unittest.TestCase):
    def setUp(self):
        self.pool = feature_fixture()[0]
        self.traditional = self.pool[:10]
        self.a0 = [self.pool[i] for i in (1, 12, 0, 13, 3, 14, 2, 15, 4, 16)]

    def test_top3_and_top5_protection_and_stable_duplicate_skip(self):
        expected = {
            3: (0, 1, 2, 12, 13, 3, 14, 15, 4, 16),
            5: (0, 1, 2, 3, 4, 12, 13, 14, 15, 16),
        }
        for k, positions in expected.items():
            with self.subTest(k=k):
                actual = protected_top10(self.pool, self.traditional, self.a0, k)
                self.assertEqual(actual, [self.pool[i] for i in positions])
                self.assertEqual(actual[:k], self.traditional[:k])
                self.assertEqual(len(actual), len(set(actual)), 10)
                self.assertLessEqual(set(actual), set(self.pool))

    def test_short_synthetic_helper_input_uses_traditional_defensive_fill(self):
        # The public saved-A0 path separately requires all ten items.
        short = [self.pool[19], self.pool[1], self.pool[20]]
        actual = protected_top10(self.pool, self.traditional, short, 3)
        self.assertEqual(actual, [self.pool[i] for i in (0, 1, 2, 19, 20, 3, 4, 5, 6, 7)])
        self.assertEqual(len(actual), len(set(actual)), 10)

    def test_k0_and_k10_return_the_original_rankings(self):
        self.assertEqual(protected_top10(self.pool, self.traditional, self.a0, 0), self.a0)
        self.assertEqual(protected_top10(self.pool, self.traditional, self.a0, 10), self.traditional)
        for unexpected in (2, 6, 11, -1, True):
            with self.subTest(k=unexpected), self.assertRaises(ValueError):
                protected_top10(self.pool, self.traditional, self.a0, unexpected)

    def test_optional_gate_is_strict_and_excluded_from_scored_grid(self):
        low = self.pool[:3] + self.pool[20:27]
        high = self.pool[:4] + self.pool[20:26]
        self.assertEqual(agreement_gate(self.pool, self.traditional, low, 3), self.traditional)
        self.assertEqual(agreement_gate(self.pool, self.traditional, high, 3), high)
        with self.assertRaises(ValueError):
            agreement_gate(self.pool, self.traditional, high, 4)
        self.assertEqual(plan()["agreement_gate"]["thresholds"], [3, 5, 7])
        self.assertEqual(plan()["variant_ids"], list(VARIANTS))
        self.assertEqual(len(VARIANTS), 14)

    def test_generated_variants_reproduce_original_baseline_endpoints(self):
        predictions, latest = predictions_fixture()
        variants, refs = generate_rankings(predictions, latest)
        self.assertEqual(tuple(variants), VARIANTS)
        for index, frozen in enumerate(predictions.inputs["users"]):
            uid, pool = frozen["user_id"], frozen["candidate_ids"]
            self.assertEqual(variants["control_full"][uid], frozen["control_asset_ids"])
            self.assertEqual(variants["control_k10"][uid], frozen["control_asset_ids"])
            self.assertEqual(variants["latest_buy_k10"][uid], latest[uid])
            self.assertEqual(variants["control_k0"][uid], predictions.native["records"][2 * index]["final_asset_ids"])
            self.assertEqual(variants["latest_buy_k0"][uid], variants["control_k0"][uid])
            self.assertEqual(refs["starter_latest_buy_top50"][uid], latest[uid])
            for prefix, original in (("control", frozen["control_asset_ids"]), ("latest_buy", latest[uid])):
                for k in (3, 5):
                    self.assertEqual(variants[f"{prefix}_k{k}"][uid][:k], original[:k])
            for method in variants:
                actual = variants[method][uid]
                self.assertEqual(len(actual), 10)
                self.assertEqual(len(set(actual)), 10)
                self.assertLessEqual(set(actual), set(pool))

    def test_missing_or_malformed_saved_a0_is_refused_even_with_valid_envelope(self):
        for defect in ("missing", "short", "duplicate", "foreign", "disagrees_with_saved_aliases"):
            with self.subTest(defect=defect):
                predictions, latest = predictions_fixture()
                rows = predictions.native["records"]
                ranking = rows[0]["final_asset_ids"]
                if defect == "missing":
                    rows.pop(0)
                elif defect == "short":
                    ranking.pop()
                elif defect == "duplicate":
                    ranking[0] = ranking[1]
                elif defect == "foreign":
                    ranking[0] = OUTSIDE
                else:
                    ranking.reverse()
                with self.assertRaises(ValueError):
                    generate_rankings(predictions, latest)

    def test_generated_latest_buy_ref_and_variants_are_inert_to_future_rows(self):
        predictions, _ = predictions_fixture()
        uid = predictions.inputs["protocol"]["users"][0]
        future_buy = predictions.inputs["users"][0]["candidate_ids"][-1]
        with tempfile.TemporaryDirectory() as temp:
            data = Path(temp)
            make_case(data)
            with patch.object(starter, "load_data", side_effect=AssertionError("truth loader called")):
                before_latest = build_baselines(data, predictions.inputs)["starter_latest_buy_top50"]
                before = generate_rankings(predictions, before_latest)
                with (data / "transactions.csv").open("a", encoding="utf-8", newline="") as stream:
                    csv.writer(stream).writerows([
                        (9901, uid, future_buy, "Buy", "2021-04-01"),
                        (9902, uid, OUTSIDE, "Buy", "2021-04-30"),
                    ])
                after_latest = build_baselines(data, predictions.inputs)["starter_latest_buy_top50"]
                after = generate_rankings(predictions, after_latest)
        self.assertEqual(before[0]["latest_buy_k10"], before_latest)
        self.assertEqual(before_latest, after_latest)
        self.assertEqual(before, after)


class ExtensionScoringTests(unittest.TestCase):
    def test_frozen_300_and_48_denominators_and_full_eligible_ideal(self):
        predictions, latest = predictions_fixture(300)
        inputs = predictions.inputs
        variants, refs = generate_rankings(predictions, latest)
        users = inputs["protocol"]["users"]
        a0_asset, control_asset = refs["llm_a0"][users[0]][0], refs["control"][users[0]][0]
        positives = {
            **{uid: [a0_asset, OUTSIDE] for uid in users[:16]},
            **{uid: [control_asset] for uid in users[16:32]},
            **{uid: [OUTSIDE] for uid in users[32:48]},
        }
        truth = make_truth(inputs, positives)
        before = c.canonical([inputs, truth, variants, refs])
        summary, _ = score_extension(inputs, truth, variants, refs)
        a0 = summary["methods"]["control_k0"]
        control = summary["methods"]["control_full"]
        first_group_score = 1 / (1 + 1 / math.log2(3))
        self.assertEqual((summary["users"], summary["nonempty_truth_users"]), (300, 48))
        self.assertAlmostEqual(a0["ndcg_at_10_all_users"], first_group_score * 16 / 300)
        self.assertAlmostEqual(a0["ndcg_at_10_nonempty"], first_group_score * 16 / 48)
        self.assertAlmostEqual(control["ndcg_at_10_all_users"], 16 / 300)
        self.assertAlmostEqual(control["ndcg_at_10_nonempty"], 16 / 48)
        diffs = summary["paired_differences"]["control_k0"]["control"]
        self.assertEqual((diffs["all_users"]["n"], diffs["nonempty_truth"]["n"]), (300, 48))
        self.assertEqual([diffs["all_users"][k] for k in ("positive", "negative", "zero")], [16, 16, 268])
        self.assertEqual(diffs["all_users"]["changed_ranking_identical_ndcg"], 268)
        self.assertAlmostEqual(diffs["all_users"]["mean_difference"], (first_group_score - 1) * 16 / 300)
        self.assertEqual(diffs["all_users"]["median"], 0)
        self.assertEqual(c.canonical([inputs, truth, variants, refs]), before)

    def test_scoring_refuses_missing_variant_user_ranking_and_wrong_truth_pin(self):
        predictions, latest = predictions_fixture()
        inputs = predictions.inputs
        variants, refs = generate_rankings(predictions, latest)
        truth = make_truth(inputs, {})
        with self.assertRaises(ValueError):
            score_extension(inputs, dict(truth, inputs_sha256="0" * 64), variants, refs)
        variants["control_k3"].pop(inputs["protocol"]["users"][0])
        with self.assertRaises(ValueError):
            score_extension(inputs, truth, variants, refs)


if __name__ == "__main__":
    unittest.main()
