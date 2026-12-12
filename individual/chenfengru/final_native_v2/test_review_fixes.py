"""Review reproductions and v2 regressions; invented records only, no model calls."""
import copy
import os
import unittest

from individual.chenfengru.final_llm_v1 import prompt_contract as v1
from individual.chenfengru.final_native_v1 import native as old
from individual.chenfengru.final_native_v1.test_integration import fixture, ledger, terminal_failure
from individual.chenfengru.final_native_v1.team_api import load_reviewed_team
from . import native as n, status_scoring as s

RUN = 'INVENTED-RUN-01'
UNAVAILABLE = ('raw_text raw_valid eos_observed last_token_id finish_reason eos_kind constraint '
               'started_at elapsed_seconds input_tokens output_tokens').split()


def not_started(a, reason='INVENTED global stop'):
    a.update(status='not_started', failure_reason=reason)
    for key in UNAVAILABLE:
        a[key] = None


def stop_fixture(e, index, *, status='generation_error', confirmed=True):
    terminal_failure(e['attempts'][index], status)
    e['workers'][e['attempts'][index]['worker_id']].update(
        status='timeout' if status == 'timeout' else 'error', exitcode=1 if confirmed else None,
        termination_confirmed=confirmed, failure_reason='INVENTED worker failure')
    for a in e['attempts'][index+1:]:
        not_started(a)
    active = e['attempts'][index]['worker_id']
    worker_order = list(e['workers'])
    for wid in worker_order[worker_order.index(active)+1:]:
        e['workers'][wid].update(status='not_started', exitcode=None, termination_confirmed=True,
                                 failure_reason='INVENTED global stop')


def v2_ledger(ctx, e=None, *, phase='full'):
    e = copy.deepcopy(e if e is not None else ledger(ctx))
    e['schema'] = n.SCHEMA
    e['execution_spec'] = n.execution_spec(ctx, RUN, phase=phase)
    events = []
    def event(kind, wid, aid=None):
        events.append(dict(sequence=len(events), kind=kind, worker_id=wid, attempt_id=aid))
    first_failure = None
    for wid, w in e['workers'].items():
        if w['status'] == 'not_started':
            continue
        event('worker_start', wid)
        for a in e['attempts']:
            if a['worker_id'] != wid or a['status'] == 'not_started':
                continue
            event('attempt_start', wid, a['attempt_id'])
            event('attempt_end', wid, a['attempt_id'])
            if a['status'] in n.OPERATIONAL_FAILURES and first_failure is None:
                first_failure = len(events)-1
        event('worker_end', wid)
        if (w['status'] in {'error','timeout'} or not w['termination_confirmed']) and first_failure is None:
            first_failure = len(events)-1
    e['events'] = events
    e['completion'] = dict(kind='operational_abort' if first_failure is not None
        else 'pilot_boundary' if phase == 'pilot' else 'completed', first_failure_event=first_failure)
    return e


class ReviewFixTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = os.environ.get('FAR_TRANS_REVIEWED_TRACK_A_SOURCE')
        if not cls.directory:
            raise RuntimeError('explicit pinned Track A source directory required')
        cls.team = load_reviewed_team(cls.directory)
        cls.ctx = fixture(cls.team)
        cls.large = fixture(cls.team, count=21)  # second batch, no private records

    def accept(self, e, ctx=None, pin=None):
        raw = v1.canonical(e)
        return n.accept_evidence(ctx or self.ctx, raw, expected_sha256=n.sha(raw), run_id=RUN,
                                  execution_spec_sha256=pin or v1.digest(e['execution_spec']))

    def preview(self, e, truth=None, ctx=None):
        ctx = ctx or self.ctx
        raw = v1.canonical(e)
        if truth is None:
            _,_,prompts = n.materials(ctx)
            truth = {u:[prompts[u].canonical_assets[0]] if i == 0 else []
                     for i,u in enumerate(ctx.trust.selected_users)}
        return s.preview(ctx, raw, evidence_sha256=n.sha(raw), run_id=RUN,
            execution_spec_sha256=v1.digest(e['execution_spec']), truth=truth,
            reviewed_team_directory=self.directory, policy_bytes=s.POLICY_BYTES)

    def test_P1_original_counterexample_reproduces_and_v2_rejects(self):
        e = ledger(self.ctx);terminal_failure(e['attempts'][0])
        e['workers']['batch-000'].update(status='error',exitcode=1,failure_reason='INVENTED failure')
        for a in e['attempts'][1:]:
            a['started_at']='2026-12-07T01:00:00+00:00'
        raw=v1.canonical(e)
        got=old.accept_evidence(self.ctx,raw,expected_sha256=n.sha(raw),run_id=RUN)
        self.assertEqual(sum(o['accepted'] for o in got['outcomes'][1:]),7)
        with self.assertRaisesRegex(ValueError,'after global operational stop'):
            self.accept(v2_ledger(self.ctx,e))

    def test_P2_original_zero_count_reproduces_and_v2_rejects(self):
        e=ledger(self.ctx);e['attempts'][0]['output_tokens']=0;raw=v1.canonical(e)
        got=old.accept_evidence(self.ctx,raw,expected_sha256=n.sha(raw),run_id=RUN)
        self.assertTrue(got['outcomes'][0]['accepted'])
        with self.assertRaisesRegex(ValueError,'count must be positive'):
            self.accept(v2_ledger(self.ctx,e))

    def test_first_middle_last_failure_preserve_confirmed_prior_only(self):
        for index in [0,3,7]:
            with self.subTest(index=index):
                e=ledger(self.ctx);stop_fixture(e,index)
                got=self.accept(v2_ledger(self.ctx,e))
                self.assertEqual(sum(o['accepted'] for o in got['outcomes']),index)
                self.assertEqual(got['not_started_attempts'],7-index)
                self.assertEqual(got['execution_outcome'],'operational_abort')

    def test_each_operational_status_stops_the_suffix(self):
        for status in sorted(n.OPERATIONAL_FAILURES):
            e=ledger(self.ctx);stop_fixture(e,2,status=status)
            got=self.accept(v2_ledger(self.ctx,e))
            self.assertEqual(got['started_attempts'],3)
            self.assertEqual(sum(o['accepted'] for o in got['outcomes']),2)

    def test_later_batch_execution_after_first_failure_rejected(self):
        e=ledger(self.large);terminal_failure(e['attempts'][0])
        e['workers']['batch-000'].update(status='error',exitcode=1,failure_reason='INVENTED failure')
        with self.assertRaises(ValueError):
            self.accept(v2_ledger(self.large,e),self.large)

    def test_no_later_worker_start_even_if_it_makes_no_attempt(self):
        e=ledger(self.large);stop_fixture(e,0)
        e['workers']['batch-001'].update(status='error',exitcode=1,failure_reason='INVENTED later startup')
        with self.assertRaisesRegex(ValueError,'worker execution after global'):
            self.accept(v2_ledger(self.large,e),self.large)

    def test_second_batch_first_failure_keeps_first_batch(self):
        e=ledger(self.large);stop_fixture(e,40)
        got=self.accept(v2_ledger(self.large,e),self.large)
        self.assertEqual(sum(o['accepted'] for o in got['outcomes']),40)
        self.assertEqual(got['not_started_attempts'],1)

    def test_fixed_200_user_plan_retains_all_later_batches_as_not_started(self):
        ctx=fixture(self.team,count=200);e=ledger(ctx);stop_fixture(e,79)
        got=self.accept(v2_ledger(ctx,e),ctx)
        self.assertEqual(len(got['outcomes']),400)
        self.assertEqual(got['started_attempts'],80)
        self.assertEqual(got['not_started_attempts'],320)
        self.assertEqual(sum(o['accepted'] for o in got['outcomes']),79)

    def test_worker_startup_load_or_abnormal_exit_before_attempts(self):
        for reason in ['startup_error','load_error','abnormal_exit']:
            e=ledger(self.large)
            for a in e['attempts']:not_started(a)
            e['workers']['batch-000'].update(status='error',exitcode=1,failure_reason='INVENTED '+reason)
            e['workers']['batch-001'].update(status='not_started',exitcode=None,failure_reason='INVENTED stop')
            got=self.accept(v2_ledger(self.large,e),self.large)
            self.assertEqual(got['worker_failures'],1)
            self.assertEqual(got['started_attempts'],0)
            self.assertEqual(got['not_started_attempts'],42)

    def test_worker_failure_after_completed_batch_blocks_next_batch(self):
        e=ledger(self.large)
        e['workers']['batch-000'].update(status='error',exitcode=1,failure_reason='INVENTED teardown failure')
        with self.assertRaisesRegex(ValueError,'worker execution after global'):
            self.accept(v2_ledger(self.large,e),self.large)
        for a in e['attempts'][40:]:not_started(a)
        e['workers']['batch-001'].update(status='not_started',exitcode=None,failure_reason='INVENTED stop')
        got=self.accept(v2_ledger(self.large,e),self.large)
        self.assertEqual(sum(o['accepted'] for o in got['outcomes']),40)

    def test_unconfirmed_termination_never_permits_later_batch(self):
        e=ledger(self.large)
        e['workers']['batch-000'].update(status='timeout',exitcode=None,termination_confirmed=False,
                                       failure_reason='INVENTED unconfirmed timeout')
        with self.assertRaises(ValueError):self.accept(v2_ledger(self.large,e),self.large)

    def test_unconfirmed_current_batch_does_not_discard_earlier_confirmed_batch(self):
        e=ledger(self.large);stop_fixture(e,40,status='timeout',confirmed=False)
        got=self.accept(v2_ledger(self.large,e),self.large)
        self.assertEqual(sum(o['accepted'] for o in got['outcomes']),40)
        self.assertEqual(got['unconfirmed_workers'],1)

    def test_ordinary_completed_invalid_free_output_is_not_operational_abort(self):
        e=ledger(self.ctx);e['attempts'][0].update(raw_text='["C01"',raw_valid=False)
        got=self.accept(v2_ledger(self.ctx,e))
        self.assertEqual(got['execution_outcome'],'completed')
        self.assertEqual(got['operational_failures'],0)
        self.assertEqual(sum(o['accepted'] for o in got['outcomes']),7)

    def test_planned_pilot_boundary_retains_entire_plan_without_abort(self):
        e=ledger(self.large)
        for a in e['attempts'][40:]:not_started(a,'INVENTED planned pilot boundary')
        e['workers']['batch-001'].update(status='not_started',exitcode=None,failure_reason='INVENTED planned pause')
        ledger2=v2_ledger(self.large,e,phase='pilot')
        got=self.accept(ledger2,self.large)
        self.assertEqual(got['execution_outcome'],'pilot_boundary')
        self.assertEqual(got['operational_failures'],0)
        self.assertEqual(got['worker_failures'],0)
        self.assertEqual(len(got['outcomes']),42)
        self.assertEqual(got['not_started_attempts'],2)
        with self.assertRaisesRegex(ValueError,'not a final fixed-cohort'):
            self.preview(ledger2,ctx=self.large)

    def test_pilot_spec_blocks_unauthorized_continuation(self):
        with self.assertRaisesRegex(ValueError,'planned phase boundary'):
            self.accept(v2_ledger(self.large,phase='pilot'),self.large)

    def test_unexplained_early_stop_is_not_a_pilot_boundary(self):
        e=ledger(self.large)
        for a in e['attempts'][40:]:not_started(a)
        e['workers']['batch-001'].update(status='not_started',exitcode=None,failure_reason='INVENTED pause')
        with self.assertRaisesRegex(ValueError,'unexplained stopped suffix'):
            self.accept(v2_ledger(self.large,e),self.large)

    def test_pilot_failure_cannot_be_relabelled_administrative_pause(self):
        e=ledger(self.large);stop_fixture(e,10)
        e=v2_ledger(self.large,e,phase='pilot')
        e['completion']=dict(kind='pilot_boundary',first_failure_event=None)
        with self.assertRaisesRegex(ValueError,'declaration mismatch'):self.accept(e,self.large)

    def test_independent_execution_spec_pin_prevents_retroactive_scope_change(self):
        e=v2_ledger(self.large);pin=v1.digest(e['execution_spec'])
        e['execution_spec']=n.execution_spec(self.large,RUN,phase='pilot')
        with self.assertRaisesRegex(ValueError,'pre-start execution-spec pin'):self.accept(e,self.large,pin)

    def test_missing_duplicate_reordered_and_skipped_event_ordinals(self):
        original=v2_ledger(self.ctx)
        mutations=[lambda x:x['events'].pop(),
                   lambda x:x['events'].append(copy.deepcopy(x['events'][0])),
                   lambda x:x['events'].__setitem__(1,copy.deepcopy(x['events'][2])),
                   lambda x:x['events'][1].__setitem__('sequence',99)]
        for mutate in mutations:
            e=copy.deepcopy(original);mutate(e)
            with self.assertRaises(ValueError):self.accept(e)

    def test_declared_plan_order_checked_even_with_forged_wall_times(self):
        e=v2_ledger(self.ctx)
        # All original fixture timestamps are equal; the sequence still establishes
        # declared serial order. A swapped attempt ID is rejected independently.
        self.assertEqual(self.accept(e)['started_attempts'],8)
        e['events'][1]['attempt_id']=e['attempts'][1]['attempt_id']
        with self.assertRaisesRegex(ValueError,'start order/identity'):self.accept(e)

    def test_not_started_slots_cannot_have_execution_events(self):
        e=ledger(self.ctx);stop_fixture(e,0);e=v2_ledger(self.ctx,e)
        e['events'].insert(3,dict(sequence=3,kind='attempt_start',worker_id='batch-000',
                                  attempt_id=e['attempts'][1]['attempt_id']))
        for i,event in enumerate(e['events']):event['sequence']=i
        with self.assertRaises(ValueError):self.accept(e)

    def test_missing_worker_events_rejected_even_without_attempt_execution(self):
        e=ledger(self.ctx)
        for a in e['attempts']:not_started(a)
        e['workers']['batch-000'].update(status='error',exitcode=1,failure_reason='INVENTED startup')
        e=v2_ledger(self.ctx,e);e['events']=[]
        with self.assertRaisesRegex(ValueError,'worker journal coverage'):self.accept(e)

    def test_positive_completed_counts_and_zero_null_operational_counts(self):
        self.assertTrue(all(o['accepted'] for o in self.accept(v2_ledger(self.ctx))['outcomes']))
        for count in [0,None]:
            e=ledger(self.ctx);stop_fixture(e,0);e['attempts'][0]['output_tokens']=count
            if count == 0:
                # Truthful pre-generation failure, no partial text/token invented.
                e['attempts'][0].update(status='load_error',raw_text=None,raw_valid=None,
                    last_token_id=None,eos_observed=None,finish_reason=None,eos_kind=None)
            got=self.accept(v2_ledger(self.ctx,e))
            self.assertFalse(got['outcomes'][0]['accepted'])
            self.assertEqual(got['not_started_attempts'],7)

    def test_nonempty_content_with_eos_cannot_be_one_terminal_token(self):
        e=v2_ledger(self.ctx);e['attempts'][0]['output_tokens']=1
        with self.assertRaisesRegex(ValueError,'content and terminal tokens'):self.accept(e)

    def test_truthful_eos_only_invalid_free_completion_count_one(self):
        e=ledger(self.ctx);e['attempts'][0].update(raw_text='',raw_valid=False,output_tokens=1)
        got=self.accept(v2_ledger(self.ctx,e))
        self.assertFalse(got['outcomes'][0]['accepted'])
        self.assertEqual(got['execution_outcome'],'completed')

    def test_v1_ledger_not_silently_upgraded(self):
        raw=v1.canonical(ledger(self.ctx))
        with self.assertRaises(ValueError):
            n.accept_evidence(self.ctx,raw,expected_sha256=n.sha(raw),run_id=RUN,
                              execution_spec_sha256='0'*64)

    def test_exported_estimand_design_status_and_all_three_contrasts(self):
        got=self.preview(v2_ledger(self.ctx))
        self.assertEqual(got['estimand'],s.ESTIMAND)
        self.assertEqual(got['execution_authorization'],'not_granted')
        self.assertEqual(set(got['contrasts']),{'constrained_minus_restricted_latest_buy',
            'free_minus_restricted_latest_buy','constrained_minus_free'})
        self.assertEqual(got['contrasts']['constrained_minus_restricted_latest_buy']['role'],'primary')
        for metric in got['metrics'].values():
            self.assertNotIn('ndcg_at_10',metric)
            self.assertEqual(metric['estimand'],s.ESTIMAND)

    def test_status_zeros_remain_in_full_cohort_after_global_abort(self):
        e=ledger(self.ctx);stop_fixture(e,0)
        got=self.preview(v2_ledger(self.ctx,e))
        self.assertEqual(got['fixed_users'],4)
        self.assertEqual(got['metrics']['free']['system_utility_at_10'],0)
        self.assertEqual(got['metrics']['constrained']['system_utility_at_10'],0)
        self.assertIsNone(got['common_valid']['strict_result'])
        self.assertEqual(got['native_accounting']['execution_outcome'],'operational_abort')

    def test_bootstrap_nonempty_degenerate_draw_null_without_redraw(self):
        self.assertIsNone(s.nonempty_draw_mean([.5,0],[True,False],[1,1]))
        self.assertEqual(s.nonempty_draw_mean([.5,0],[True,False],[0,1]),.5)
        self.assertEqual(s.DESIGN_POLICY['bootstrap']['resamples'],10000)
        self.assertEqual(s.DESIGN_POLICY['bootstrap']['seed'],20261209)
        self.assertEqual(s.DESIGN_POLICY['maximum_total_calls'],400)
        self.assertEqual(s.DESIGN_POLICY['pilot_calls_included'],40)


if __name__ == '__main__':
    unittest.main()
