"""Invented fixtures for the 210-route Stage 1 protocol."""
from dataclasses import replace
import json
import unittest

from individual.chenfengru.final_llm_v1 import prompt_contract as v1

from . import analysis, design


def fixture(index):
    assets = tuple(f'INVENTED-ASSET-{i:02}' for i in range(50))
    features = {asset: dict(prior_asset_buys=i, category_affinity=i/50,
                            normalized_popularity=(50-i)/50)
                for i, asset in enumerate(assets)}
    return design.Case(f'INVENTED-USER-{index:02}', assets, features)


class StageOneTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = [fixture(i) for i in range(50)]
        cls.routes = design.schedule(cls.cases)
        cls.pool = cls.cases[0].canonical_assets
        cls.ranks = [cls.pool[i:i+10] for i in range(0, 40, 10)]

    def accepted(self, assets, route):
        aliases = {asset: alias for alias, asset in route.condition.alias_to_asset}
        return analysis.Attempt('completed', json.dumps([aliases[a] for a in assets]), True, 'stop')

    def evidence(self, groups):
        arm_groups = dict(zip(design.CONDITIONS, groups))
        return {r.route_id: self.accepted(self.ranks[arm_groups[r.condition.name]], r) for r in self.routes}

    def test_factorial_invariants_and_frozen_baseline(self):
        case = self.cases[0]
        arms = design.conditions(case)
        self.assertEqual(arms['I0'].display, arms['I1'].display)
        self.assertEqual(arms['I2'].display, arms['I3'].display)
        self.assertNotEqual(arms['I0'].display, arms['I2'].display)
        self.assertEqual(arms['I0'].alias_to_asset, arms['I2'].alias_to_asset)
        self.assertEqual(arms['I1'].alias_to_asset, arms['I3'].alias_to_asset)
        self.assertNotEqual(arms['I0'].alias_to_asset, arms['I1'].alias_to_asset)
        display = sorted(case.canonical_assets,
                         key=lambda a: v1._order_key('independent-display', case.user_id, a, 20261206))
        alias_order = sorted(case.canonical_assets,
                             key=lambda a: v1._order_key('independent-alias', case.user_id, a, 20261207))
        self.assertEqual(tuple(display), arms['I0'].display)
        self.assertEqual(tuple((f'C{i:02d}', a) for i, a in enumerate(alias_order, 1)),
                         arms['I0'].alias_to_asset)
        for arm in arms.values():
            inverse = dict(arm.alias_to_asset)
            self.assertEqual(set(inverse), {f'C{i:02d}' for i in range(1,51)})
            self.assertEqual(set(inverse.values()), set(case.canonical_assets))
            rows = json.loads(arm.user_message)['candidate_rows']
            # Using the rendered alias catches an accidental rebinding on a row move.
            self.assertEqual(tuple(inverse[row['alias']] for row in rows), arm.display)
            for row in rows:
                self.assertEqual({k:v for k,v in row.items() if k != 'alias'},
                                 case.features[inverse[row['alias']]])

    def test_feature_only_and_strict_shape(self):
        case = self.cases[0]
        for arm in design.conditions(case).values():
            rendered = json.dumps(arm.messages())
            self.assertNotIn(case.user_id, rendered)
            for asset in case.canonical_assets:
                self.assertNotIn(asset, rendered)
            rows = json.loads(arm.user_message)
            self.assertEqual(set(rows), {'candidate_rows'})
            self.assertTrue(all(set(r) == {'alias', *design.FEATURES} for r in rows['candidate_rows']))
        rows = {a: dict(v) for a,v in case.features.items()}
        for name in ('history', 'reference_only', 'learned_cpu_score', 'evaluation_outcome'):
            with self.subTest(field=name), self.assertRaises(ValueError):
                design.conditions(replace(case, features={
                    **rows, self.pool[0]: {**rows[self.pool[0]], name: 1}
                }))

    def test_inverse_projection_and_rejection(self):
        for arm in design.conditions(self.cases[0]).values():
            route = design.Route(0, arm)
            self.assertEqual(arm.project(self.accepted(self.ranks[0], route).raw), self.ranks[0])
            for aliases in (['C01'] * 10, ['C00'] + [f'C{i:02d}' for i in range(1,10)]):
                with self.assertRaises(ValueError):
                    arm.project(json.dumps(aliases))

    def test_schedule_and_repeat_identity(self):
        self.assertEqual(len(self.routes), 210)
        self.assertEqual(len({r.route_id for r in self.routes}), 210)
        for i in range(50):
            routes = [r for r in self.routes if r.user_index == i]
            self.assertEqual(tuple(r.condition.name for r in routes[:4]),
                             design.ORDER[i%4:] + design.ORDER[:i%4])
            if i < 10:
                self.assertEqual(len(routes), 5)
                self.assertTrue(routes[-1].repeat)
                original = next(r for r in routes if not r.repeat and r.condition.name == 'I0')
                self.assertIs(routes[-1].condition, original.condition)
                self.assertEqual(routes[-1].condition.prompt_sha256, original.condition.prompt_sha256)
            else:
                self.assertEqual(len(routes), 4)
        with self.assertRaises(ValueError):
            design.schedule([self.cases[0]] * 50)

    def test_known_factorial_sensitivities(self):
        for groups, expected in (
            ((0,0,0,0),(0,0,0)), ((0,1,0,1),(1,0,1)),
            ((0,0,1,1),(0,1,-1)), ((0,1,2,3),(1,1,0)),
        ):
            with self.subTest(groups=groups):
                result = analysis.analyze(self.routes, self.evidence(groups))
                self.assertEqual(result['complete_accepted_quartets'], 50)
                for key, target in zip(('id_sensitivity','position_sensitivity','paired_difference'), expected):
                    self.assertEqual(result['primary'][key], dict(mean=target,ci95=[target,target]))
                self.assertEqual(result['repeatability']['both_valid'], 10)
                self.assertEqual(result['repeatability']['exact_order'], 1)

    def test_identical_members_different_order(self):
        data = self.evidence((0,0,0,0))
        for route in self.routes:
            if route.condition.name == 'I1':
                data[route.route_id] = self.accepted(self.ranks[0][::-1], route)
        result = analysis.analyze(self.routes, data)
        edge = result['edges']['I0/I1']
        self.assertEqual(edge['overlap_at_10'], 1)
        self.assertEqual(edge['exact_order'], 0)
        self.assertEqual(edge['common_rank_movement'], 5)

    def test_invalid_quartets_edge_denominators_and_zero_common(self):
        data = self.evidence((0,1,0,0))
        for route in self.routes:
            if route.condition.name == 'I3':
                data[route.route_id] = analysis.Attempt('completed','[]',True,'stop')
        data['00-I0-repeat'] = analysis.Attempt('operational_failure', '[]')
        data['49-I0'] = analysis.Attempt('not_started')
        result = analysis.analyze(self.routes, data)
        self.assertEqual(result['complete_accepted_quartets'], 0)
        self.assertIsNone(result['primary']['paired_difference']['mean'])
        self.assertIsNone(result['primary']['paired_difference']['ci95'])
        edge = result['edges']['I0/I1']
        self.assertEqual(edge['both_valid'],49)
        self.assertEqual(edge['overlap_at_10'],0)
        self.assertIsNone(edge['common_rank_movement'])
        self.assertIsNone(result['edges']['I0/I3']['overlap_at_10'])
        self.assertEqual(result['repeatability']['both_valid'],9)
        self.assertEqual(result['arms']['I3']['native_completion']['complete'],50)
        self.assertEqual(result['arms']['I0-repeat']['dispositions']['operational_failure'],1)
        self.assertEqual(result['arms']['I0']['started'],49)
        with self.assertRaises(ValueError):
            analysis.analyze(self.routes, {})

    def test_bootstrap_paired_reproducibility(self):
        rows = [(0.8, 0.3, 0.5), (0.1, 0.6, -0.5), (0.7, 0.2, 0.5)]
        first = analysis._bootstrap(rows)
        self.assertEqual(first, analysis._bootstrap(rows))
        self.assertEqual(first['paired_difference']['ci95'],[-0.5,0.5])
        self.assertAlmostEqual(first['paired_difference']['mean'],1/6)
