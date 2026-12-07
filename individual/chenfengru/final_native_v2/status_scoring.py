"""Design-accepted zero-system-utility estimand, invented-only preview v2.

Reuses the unchanged strict scorer. Design acceptance grants no execution or
label permission. The old pending-policy preview remains byte-exact in v1.
"""
from collections import Counter

from individual.chenfengru.final_llm_v1 import prompt_contract as v1
from individual.chenfengru.final_native_v1.team_api import load_reviewed_team, TEAM_REVISION, SOURCE_PINS
from . import native as n

REVIEW = 'https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/44#issuecomment-7479478237'
ESTIMAND = 'fixed_cohort_system_utility_at_10_zero_invalid_or_unserved'
DESIGN_POLICY = dict(
    schema='zero-system-utility-policy-v2', coordination_status='accepted_design_only',
    execution_authorization='not_granted', review=REVIEW, estimand=ESTIMAND,
    invalid_or_unserved_utility=0, denominator='all_fixed_users', fallback='none',
    common_valid='secondary_success_selected_only', sample_users=200, sample_seed=20261208,
    pilot_users=20, pilot_calls_included=40, maximum_total_calls=400,
    batches=10, users_per_batch=20, worker_seconds_limit=600, cumulative_worker_seconds_limit=6000,
    bootstrap=dict(status='proposed_design_no_objection_not_executed', resamples=10000, seed=20261209,
        unit='paired_fixed_users_all_methods_and_status_zeros_together',
        nonempty_degenerate_draw='null_no_redraw_report_defined_and_null_draw_counts',
        nonempty_interval='percentiles_of_defined_draws_only_null_if_none_report_conditional_scope'))
POLICY_BYTES = v1.canonical(DESIGN_POLICY)


def nonempty_draw_mean(values, truth_nonempty, indices):
    """Null for a diagnostic resample with zero nonempty-truth users; no redraw."""
    n.require(len(values) == len(truth_nonempty) and all(type(x) is bool for x in truth_nonempty),
              'bootstrap diagnostic shape')
    n.require(all(type(i) is int and 0 <= i < len(values) for i in indices), 'bootstrap resample index')
    selected = [values[i] for i in indices if truth_nonempty[i]]
    return sum(selected)/len(selected) if selected else None


def preview(context, evidence_bytes, *, evidence_sha256, execution_spec_sha256, run_id,
            truth, reviewed_team_directory, policy_bytes):
    n.require(policy_bytes == POLICY_BYTES, 'explicit design-only v2 estimand required')
    accepted = n.accept_evidence(context, evidence_bytes, expected_sha256=evidence_sha256,
                                 execution_spec_sha256=execution_spec_sha256, run_id=run_id)
    n.require(accepted['execution_outcome'] != 'pilot_boundary',
              'planned pilot boundary is not a final fixed-cohort scoring run')
    bundle, _, prompts = n.materials(context)
    users = list(context.trust.selected_users)
    n.require(type(truth) is dict and set(truth) == set(users), 'complete explicit truth required')
    n.require(all(type(v) in (list, tuple, set, frozenset) and
                  all(type(a) is str and a.startswith('INVENTED-') for a in v)
                  for v in truth.values()), 'invented-only truth gate')
    scorer = load_reviewed_team(reviewed_team_directory).matched_scoring
    pools = {uid: list(prompts[uid].canonical_assets) for uid in users}
    baseline = {uid: dict(pool_sha256=prompts[uid].canonical_pool_sha256, ranking=pools[uid][:10]) for uid in users}

    def strict(subset, methods, primary):
        return scorer.compare_rankings(users=subset, eligible_assets=bundle['manifest']['eligible_assets'],
            ordered_pools={u:pools[u] for u in subset}, method_records=methods,
            truth={u:truth[u] for u in subset}, primary_method=primary, reference_method='baseline')

    base_check = strict(users, {'baseline':baseline, 'baseline_validation':baseline}, 'baseline_validation')
    records = {'baseline':baseline}
    scores = {'baseline':{u:scorer.binary_ndcg10(baseline[u]['ranking'], set(truth[u])) for u in users}}
    coverage = {}
    for arm in n.ARMS:
        outcomes = {o['user_id']:o for o in accepted['outcomes'] if o['arm'] == arm}
        valid = [u for u in users if outcomes[u]['accepted']]
        records[arm] = {u:dict(pool_sha256=outcomes[u]['pool_sha256'], ranking=outcomes[u]['ranking']) for u in valid}
        if valid:
            strict(valid, {'baseline':{u:baseline[u] for u in valid}, arm:records[arm]}, arm)
        scores[arm] = {u:scorer.binary_ndcg10(outcomes[u]['ranking'], set(truth[u]))
                       if outcomes[u]['accepted'] else 0.0 for u in users}
        coverage[arm] = dict(fixed_users=len(users), served=len(valid), unserved=len(users)-len(valid),
            service_coverage=len(valid)/len(users), reasons=dict(Counter(o['reason'] for o in outcomes.values() if o['reason'])))
    nonempty = [u for u in users if truth[u]]
    metrics = {arm:dict(estimand=ESTIMAND, users=len(users), nonempty_truth_users=len(nonempty),
        system_utility_at_10=sum(values.values())/len(users),
        system_utility_at_10_nonempty=sum(values[u] for u in nonempty)/len(nonempty) if nonempty else None)
        for arm,values in scores.items()}
    n.require(metrics['baseline']['system_utility_at_10'] == base_check['metrics']['baseline']['ndcg_at_10'],
              'baseline metric disagreement')
    common = [u for u in users if all(u in records[arm] for arm in n.ARMS)]
    common_result = strict(common, {arm:{u:records[arm][u] for u in common}
                                   for arm in ('baseline',)+n.ARMS}, 'constrained') if common else None
    definitions = [('constrained_minus_restricted_latest_buy','constrained','baseline','primary'),
                   ('free_minus_restricted_latest_buy','free','baseline','secondary'),
                   ('constrained_minus_free','constrained','free','secondary')]
    diffs = {name:[scores[left][u]-scores[right][u] for u in users] for name,left,right,_ in definitions}
    return dict(schema='invented-status-scoring-preview-v2', synthetic_only=True,
        status='design_accepted_invented_preview_not_real_evaluation', estimand=ESTIMAND,
        execution_authorization='not_granted', coordination_review=REVIEW,
        policy_sha256=n.sha(policy_bytes), input_sha256=context.trust.bundle_sha256,
        evidence_sha256=evidence_sha256, execution_spec_sha256=execution_spec_sha256,
        truth_sha256=v1.digest({u:sorted(truth[u]) for u in users}),
        strict_scorer_revision=TEAM_REVISION, strict_source_sha256=SOURCE_PINS,
        fixed_users=len(users), metrics=metrics, coverage=coverage,
        native_accounting={k:accepted[k] for k in ['operational_failures','worker_failures','not_started_attempts',
                            'unconfirmed_workers','execution_outcome','first_failure_event']},
        contrasts={name:dict(role=role, estimand=ESTIMAND, delta_system_utility_at_10=sum(diffs[name])/len(users))
                   for name,_,_,role in definitions},
        common_valid=dict(users=len(common), status='secondary_success_selected_diagnostic', strict_result=common_result),
        bootstrap_design=DESIGN_POLICY['bootstrap'], private_paired_differences=diffs)
