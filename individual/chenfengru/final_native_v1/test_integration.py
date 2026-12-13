"""Invented-only bridge -> native ledger -> unchanged strict scorer integration.

Set FAR_TRANS_REVIEWED_TRACK_A_SOURCE to the exact two reviewed source files.
Missing/mismatched dependencies FAIL, never download or skip silently.
"""
import copy
from dataclasses import replace
import json
import math
import os
from pathlib import Path
import tempfile
import unittest

from individual.chenfengru.final_llm_v1 import prompt_contract as v1
from . import native as n, status_scoring as s
from .team_api import load_reviewed_team, SOURCE_PINS, TEAM_REVISION


def fixture(team, count=4):
    """All data and future relevance below are invented in memory, no file reader."""
    assets = [f'INVENTED-NATIVE-ASSET-{i:02}' for i in range(55)]
    users = [f'INVENTED-NATIVE-USER-{i:03}' for i in range(count)]
    data = {
        'asset_information.csv': [dict(ISIN=a, timestamp='2021-01-01') for a in assets],
        'close_prices.csv': [dict(ISIN=a, timestamp='2021-01-01', closePrice='1') for a in assets],
        'customer_information.csv': [dict(customerID=u, timestamp='2021-01-01') for u in users],
        'transactions.csv': [dict(transactionID=str(10*i+j), customerID=u, ISIN=assets[j],
            transactionType='Buy', timestamp=f'2021-04-{j+1:02}T00:00:00')
            for i, u in enumerate(users) for j in range(3)],
    }
    receipts = {name: dict(sha256=v1.digest(['INVENTED-SOURCE', name]), size_bytes=1,
        historical_rows=len(rows), rows_discarded_by_date=0, exact_duplicate_transactions=0,
        negative_id_transactions=0) for name, rows in data.items()}
    b = team.input_bridge.build_bundle(data, receipts, cutoff=v1.CUTOFF)
    check = team.input_bridge.validate_bundle(b, data, receipts, cutoff=v1.CUTOFF,
                                             expected_manifest_sha256=b['manifest_sha256'])
    assert check['valid'] is True
    profiles = []
    for r in b['records']:
        p = v1.prepare_prompt(r)
        profiles.append(dict(user_id=p.user_id, prompt_sha256=p.prompt_sha256,
            rendered_token_ids_sha256=v1.digest(['MOCK-TOKEN-PROFILE', p.prompt_sha256]),
            chat_template_sha256=n.CONFIG['chat_template_sha256'], input_tokens=2600))
    raw, pr = v1.canonical(b), v1.canonical(profiles)
    m = b['manifest']
    receipt = dict(schema='native-input-reconstruction-attestation-v1', validator_revision=TEAM_REVISION,
        bundle_sha256=n.sha(raw), manifest_sha256=b['manifest_sha256'],
        source_receipts_sha256=v1.digest(receipts), cohort_sha256=m['g0_cohort_sha256'],
        universe_sha256=m['g0_universe_sha256'], selected_users_sha256=v1.digest(users), valid=True)
    rb = v1.canonical(receipt)
    trust = n.InputTrust(n.sha(raw), b['manifest_sha256'], v1.digest(receipts),
        m['g0_cohort_sha256'], m['g0_universe_sha256'], tuple(users), n.sha(rb), n.sha(pr))
    ctx = n.accept_inputs(raw, pr, rb, trust)
    return ctx


def ledger(ctx):
    slots = n.plan(ctx, 'INVENTED-RUN-01')
    _, profiles, prompts = n.materials(ctx)
    attempts = []
    for slot in slots:
        p = prompts[slot['user_id']]
        raw = json.dumps(list(dict(p.alias_to_asset))[:10], separators=(',', ':'))
        attempts.append(dict(**slot, attempt_number=1,
            binding=n._binding(ctx, p, profiles[p.user_id]), status='completed', raw_text=raw, raw_valid=True,
            eos_observed=True, last_token_id=151645, finish_reason='stop',
            eos_kind='constraint_enforced' if slot['arm']=='constrained' else 'free_form_observed',
            constraint=(dict(policy=n.POLICY, final_phase='done', final_text=raw, eos_enforced=True)
                        if slot['arm']=='constrained' else None),
            started_at='2026-12-07T00:00:00+00:00', elapsed_seconds=4.0,
            input_tokens=2600, output_tokens=42, fallback_used=False, retry_used=False,
            repair_used=False, failure_reason=None))
    return dict(schema='native-paired-terminal-ledger-v1-proposed', input_sha256=ctx.trust.bundle_sha256,
        profiles_sha256=ctx.trust.profiles_sha256, config=json.loads(n.CONFIG_BYTES), run_id='INVENTED-RUN-01',
        plan_sha256=v1.digest(slots),
        workers={slot['worker_id']: dict(status='completed', exitcode=0, termination_confirmed=True,
                 failure_reason=None) for slot in slots}, attempts=attempts)


def terminal_failure(a, status='generation_error'):
    a.update(status=status, failure_reason='INVENTED operational failure', raw_text='["C01"', raw_valid=False,
             eos_observed=False, last_token_id=34, finish_reason=None, eos_kind=None, constraint=None,
             output_tokens=2)


class IntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = os.environ.get('FAR_TRANS_REVIEWED_TRACK_A_SOURCE')
        if not cls.directory:
            raise RuntimeError('explicit pinned Track A source directory required')
        cls.team = load_reviewed_team(cls.directory)
        cls.context = fixture(cls.team)

    def setUp(self):
        self.ctx = self.context
        self.evidence = ledger(self.ctx)

    def accept(self, e=None):
        raw = v1.canonical(self.evidence if e is None else e)
        return n.accept_evidence(self.ctx, raw, expected_sha256=n.sha(raw), run_id='INVENTED-RUN-01')

    def reject(self, change):
        e = copy.deepcopy(self.evidence)
        change(e)
        with self.assertRaises((ValueError, TypeError)):
            self.accept(e)

    def preview(self, truth, evidence=None, policy=s.POLICY_BYTES):
        raw = v1.canonical(evidence or self.evidence)
        return s.preview(self.ctx, raw, evidence_sha256=n.sha(raw), run_id='INVENTED-RUN-01',
                         truth=truth, reviewed_team_directory=self.directory, policy_bytes=policy)

    def truth(self):
        b, _, p = n.materials(self.ctx)
        return {u: [next(a for a in b['manifest']['eligible_assets'] if a not in p[u].canonical_assets),
                    p[u].canonical_assets[0]] if i == 0 else []
                for i, u in enumerate(self.ctx.trust.selected_users)}

    def test_exact_team_sources_and_strict_scorer_unchanged(self):
        for name, pin in SOURCE_PINS.items():
            self.assertEqual(n.sha((Path(self.directory)/name).read_bytes()), pin)
        with tempfile.TemporaryDirectory() as td:
            for name in SOURCE_PINS:
                (Path(td)/name).write_bytes((Path(self.directory)/name).read_bytes())
            (Path(td)/'matched_scoring.py').write_text('# altered')
            with self.assertRaises(ValueError):
                load_reviewed_team(td)

    def test_authentication_and_external_byte_pins(self):
        with self.assertRaises(ValueError):
            n.accept_inputs(self.ctx.bundle_bytes+b' ', self.ctx.profiles_bytes,
                self.ctx.reconstruction_bytes, self.ctx.trust)
        with self.assertRaises(ValueError):
            n.materials(replace(self.ctx, trust=replace(self.ctx.trust, manifest_sha256='0'*64)))
        with self.assertRaises(ValueError):
            n.materials(replace(self.ctx, reconstruction_bytes=b'{}'))

    def test_context_rejects_resealed_feature_drift(self):
        b = n.strict_json(self.ctx.bundle_bytes)
        b['records'][0]['payload']['features'][0]['historical_buy_count'] += 1
        with self.assertRaises(ValueError):
            n.accept_inputs(v1.canonical(b), self.ctx.profiles_bytes, self.ctx.reconstruction_bytes,
                            replace(self.ctx.trust, bundle_sha256=n.sha(v1.canonical(b))))

    def test_invented_only_gate_even_with_new_byte_pins(self):
        b=n.strict_json(self.ctx.bundle_bytes)
        b['manifest']['full_warm_users']=['NON-INVENTED-PLACEHOLDER']
        b['manifest_sha256']=v1.digest(b['manifest']);raw=v1.canonical(b)
        with self.assertRaisesRegex(ValueError,'invented-only gate'):
            n.accept_inputs(raw,self.ctx.profiles_bytes,self.ctx.reconstruction_bytes,
                replace(self.ctx.trust,bundle_sha256=n.sha(raw),manifest_sha256=b['manifest_sha256']))

    def test_prompt_messages_mapping_and_canonical_pool_preserved(self):
        b, _, pp = n.materials(self.ctx)
        for r in b['records']:
            p = pp[r['payload']['user_id']]
            self.assertEqual(p, v1.prepare_prompt(r))
            self.assertEqual(p.system_message, v1.SYSTEM_MESSAGE)
            self.assertEqual(set(dict(p.alias_to_asset).values()), set(p.canonical_assets))
            self.assertEqual(p.canonical_pool_sha256, r['ordered_pool_sha256'])
            self.assertNotIn('INVENTED-', p.user_message)
            self.assertNotIn('reference_only', p.user_message)

    def test_complete_native_pair_and_exact_inverse_once(self):
        got = self.accept()
        self.assertEqual(len(got['outcomes']), 8)
        self.assertTrue(all(o['accepted'] for o in got['outcomes']))
        _, _, pp = n.materials(self.ctx)
        for o in got['outcomes']:
            self.assertEqual(o['ranking'], list(dict(pp[o['user_id']].alias_to_asset).values())[:10])
            self.assertEqual(o['eos_kind'], 'constraint_enforced' if o['arm']=='constrained' else 'free_form_observed')

    def test_missing_extra_duplicate_and_reordered_attempts_fail(self):
        for f in [lambda e:e['attempts'].pop(),
                  lambda e:e['attempts'].append(copy.deepcopy(e['attempts'][0])),
                  lambda e:e['attempts'].__setitem__(1, copy.deepcopy(e['attempts'][0])),
                  lambda e:e['attempts'].reverse()]:
            self.reject(f)

    def test_all_binding_fields_are_checked(self):
        for field in self.evidence['attempts'][0]['binding']:
            self.reject(lambda e, field=field:e['attempts'][0]['binding'].__setitem__(field, '0'*64))
        self.reject(lambda e:e['config'].__setitem__('max_output_tokens', 512))
        self.reject(lambda e:e['attempts'][0].__setitem__('input_tokens', 1))

    def test_retries_fallback_and_repair_are_rejected(self):
        for field in ['fallback_used', 'retry_used', 'repair_used']:
            self.reject(lambda e, field=field:e['attempts'][0].__setitem__(field, True))
        self.reject(lambda e:e['attempts'][0].__setitem__('attempt_number', 2))

    def test_completed_invalid_free_outputs_retained_without_filling(self):
        for raw in ['bad', '["C01"', json.dumps(['C01']*10), json.dumps(['C51']*10),
                    json.dumps([f'C{i:02}' for i in range(1,10)])]:
            e = copy.deepcopy(self.evidence)
            e['attempts'][0].update(raw_text=raw, raw_valid=False)
            out = self.accept(e)['outcomes'][0]
            self.assertFalse(out['accepted']);self.assertIsNone(out['ranking'])
            self.assertEqual(out['reason'], 'invalid_raw')

    def test_eos_independent_of_valid_json_and_constraint_label(self):
        e = copy.deepcopy(self.evidence)
        e['attempts'][0].update(eos_observed=False, last_token_id=34, finish_reason='length', eos_kind=None)
        self.assertEqual(self.accept(e)['outcomes'][0]['reason'], 'incomplete_native_eos')
        e['attempts'][1].update(eos_observed=False,last_token_id=34,finish_reason='length',eos_kind=None)
        e['attempts'][1]['constraint']['eos_enforced']=False
        self.assertEqual(self.accept(e)['outcomes'][1]['reason'],'incomplete_native_eos')
        self.reject(lambda e:e['attempts'][0].__setitem__('last_token_id', 34))
        self.reject(lambda e:e['attempts'][1].__setitem__('eos_kind', 'free_form_observed'))
        self.reject(lambda e:e['attempts'][1]['constraint'].__setitem__('final_text', '[]'))
        self.reject(lambda e:e['attempts'][1]['constraint'].__setitem__('eos_enforced', 1))

    def test_operational_failures_never_serve_valid_looking_raw(self):
        for status in sorted(n.STATUSES-{'completed', 'not_started'}):
            e = copy.deepcopy(self.evidence);a=e['attempts'][0]
            a.update(status=status, failure_reason='INVENTED failure')
            e['workers']['batch-000'].update(status='error', exitcode=1, failure_reason='INVENTED worker failure')
            o = self.accept(e)['outcomes'][0]
            self.assertTrue(o['raw_valid']);self.assertFalse(o['accepted']);self.assertIsNone(o['ranking'])

    def test_partial_output_and_unconfirmed_termination_fail_closed(self):
        e = copy.deepcopy(self.evidence);terminal_failure(e['attempts'][0])
        e['workers']['batch-000'].update(status='error', exitcode=1, failure_reason='INVENTED failure')
        self.assertFalse(self.accept(e)['outcomes'][0]['accepted'])
        e['workers']['batch-000'].update(status='timeout', exitcode=None, termination_confirmed=False)
        got=self.accept(e)
        self.assertEqual(got['unconfirmed_workers'],1)
        self.assertEqual(got['worker_failures'],1)
        self.assertFalse(any(o['accepted'] for o in got['outcomes']))

    def test_not_started_routes_keep_identity_without_fabricated_metadata(self):
        e = copy.deepcopy(self.evidence)
        e['workers']['batch-000'].update(status='not_started', exitcode=None, failure_reason='INVENTED not launched')
        for a in e['attempts']:
            a.update(status='not_started', failure_reason='INVENTED not launched')
            for key in ['raw_text','raw_valid','eos_observed','last_token_id','finish_reason','eos_kind',
                        'constraint','started_at','elapsed_seconds','input_tokens','output_tokens']:
                a[key]=None
        got=self.accept(e)
        self.assertEqual(len(got['outcomes']),8);self.assertFalse(any(o['accepted'] for o in got['outcomes']))
        self.assertEqual(got['not_started_attempts'],8)
        e['attempts'][0]['raw_text']=''
        with self.assertRaises(ValueError):self.accept(e)

    def test_claim_contradictions_and_duplicate_json_keys(self):
        self.reject(lambda e:e['attempts'][0].__setitem__('raw_valid', False))
        self.reject(lambda e:e['attempts'][0].__setitem__('extra', 'not allowed'))
        for raw in [b'{"a":1,"a":2}',b'{"a":NaN}']:
            with self.assertRaises(ValueError):n.strict_json(raw)
        e=copy.deepcopy(self.evidence);terminal_failure(e['attempts'][0])
        with self.assertRaises(ValueError):self.accept(e)

    def test_pending_policy_explicit_and_never_promoted_to_authorization(self):
        result=self.preview(self.truth())
        self.assertEqual(result['status'],'pending_team_approval_not_real_scoring')
        bad=json.loads(s.POLICY_BYTES);bad['status']='approved'
        with self.assertRaises(ValueError):self.preview(self.truth(),policy=v1.canonical(bad))

    def test_full_cohort_zero_utility_full_truth_idcg_and_empty_semantics(self):
        truth=self.truth();users=list(self.ctx.trust.selected_users)
        e=copy.deepcopy(self.evidence)
        free0=next(a for a in e['attempts'] if a['user_id']==users[0] and a['arm']=='free')
        free0.update(raw_text=json.dumps(['C01']*10),raw_valid=False)
        result=self.preview(truth,e)
        expected=(1/(1+1/math.log2(3)))/4
        self.assertAlmostEqual(result['metrics']['baseline']['ndcg_at_10'],expected)
        self.assertEqual(result['metrics']['free']['users'],4)
        self.assertEqual(result['metrics']['free']['ndcg_at_10'],0)
        self.assertEqual(result['coverage']['free']['unserved'],1)
        self.assertEqual(result['common_valid']['users'],3)
        self.assertEqual(result['common_valid']['strict_result']['metrics']['free']['empty_truth_users'],3)

    def test_missing_truth_or_duplicate_ineligible_truth_fails(self):
        truth=self.truth();truth.pop(next(iter(truth)))
        with self.assertRaises(ValueError):self.preview(truth)
        for values in [['INVENTED-NOT-ELIGIBLE'], ['INVENTED-NATIVE-ASSET-00']*2]:
            t=self.truth();t[next(iter(t))]=values
            with self.assertRaises(ValueError):self.preview(t)

    def test_no_valid_outputs_common_valid_null_full_denominator(self):
        e=copy.deepcopy(self.evidence)
        for a in e['attempts']:terminal_failure(a)
        e['workers']['batch-000'].update(status='error',exitcode=1,failure_reason='INVENTED failure')
        result=self.preview(self.truth(),e)
        self.assertEqual(result['metrics']['constrained']['users'],4)
        self.assertEqual(result['metrics']['constrained']['ndcg_at_10'],0)
        self.assertIsNone(result['common_valid']['strict_result'])

    def test_all_empty_truth_nonempty_mean_is_null(self):
        result=self.preview({u:[] for u in self.ctx.trust.selected_users})
        for m in result['metrics'].values():
            self.assertEqual(m['ndcg_at_10'],0);self.assertIsNone(m['ndcg_at_10_nonempty'])

    def test_original_strict_validator_still_refuses_incomplete_methods(self):
        b,_,p=n.materials(self.ctx);users=list(p);pools={u:list(p[u].canonical_assets) for u in users}
        records={u:dict(pool_sha256=p[u].canonical_pool_sha256,ranking=pools[u][:10]) for u in users}
        with self.assertRaises(ValueError):
            self.team.matched_scoring.compare_rankings(users=users,eligible_assets=b['manifest']['eligible_assets'],
                ordered_pools=pools,method_records={'baseline':records,'broken':{}},truth=self.truth(),
                primary_method='broken',reference_method='baseline')

    def test_pilot_membership_and_single_attempt_plan_for_200_users(self):
        ctx=fixture(self.team,count=200);slots=n.plan(ctx,'INVENTED-RUN-200')
        self.assertEqual(len(slots),400)
        self.assertEqual(len({x['attempt_id'] for x in slots}),400)
        self.assertEqual(len({x['worker_id'] for x in slots}),10)
        self.assertEqual({x['user_id'] for x in slots[:40]},set(ctx.trust.selected_users[:20]))
        self.assertEqual({x['worker_id'] for x in slots[:40]},{'batch-000'})

    def test_outcome_blind_nested_selection_is_order_invariant(self):
        warm=[f'INVENTED-SAMPLING-{i:03}' for i in range(300)]
        proposed=n.proposed_selection(warm)
        self.assertEqual(proposed,n.proposed_selection(list(reversed(warm))))
        self.assertEqual(proposed['main'],v1.outcome_blind_sample(warm,n=200,seed=20261208))
        self.assertEqual(proposed['pilot'],proposed['main'][:20])
        self.assertEqual(len(set(proposed['main'])),200)
        self.assertEqual(proposed['status'],'pending_team_approval')


if __name__ == '__main__':
    unittest.main()
