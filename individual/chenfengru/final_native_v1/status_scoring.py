"""Pending zero-utility policy preview, restricted to invented inputs/truth.

Wraps the unchanged reviewed strict scorer. Never submits invalid rankings to it,
fills lists, substitutes baseline outputs, reads truth files or scores real users.
"""
from collections import Counter

from individual.chenfengru.final_llm_v1 import prompt_contract as v1
from . import native as n
from .team_api import load_reviewed_team, TEAM_REVISION, SOURCE_PINS

PENDING_POLICY = {
    'schema': 'zero-utility-status-policy-v1-proposed',
    'status': 'pending_team_approval',
    'invalid_or_unserved_utility': 0,
    'denominator': 'all_fixed_users',
    'fallback': 'none',
    'common_valid': 'secondary_only',
}
POLICY_BYTES = v1.canonical(PENDING_POLICY)


def preview(context, evidence_bytes, *, evidence_sha256, run_id, truth,
            reviewed_team_directory, policy_bytes):
    """Invented-only arithmetic integration, never approval of real evaluation.

    Truth must be explicitly complete. A missing entry cannot mean empty truth.
    Every accepted rank is checked by compare_rankings on its declared valid set.
    The baseline is validated over the whole cohort before any status aggregation.
    """
    n.require(policy_bytes == POLICY_BYTES, 'pending policy must be explicit; real scoring unavailable')
    accepted = n.accept_evidence(context, evidence_bytes, expected_sha256=evidence_sha256, run_id=run_id)
    bundle, _, prompts = n.materials(context)
    users = list(context.trust.selected_users)
    n.require(type(truth) is dict and set(truth) == set(users), 'complete explicit truth required')
    # No truth-file API exists; prevent accidental use of real identifiers here.
    n.require(all(type(v) in (list, tuple, set, frozenset) and
                  all(type(a) is str and a.startswith('INVENTED-') for a in v)
                  for v in truth.values()), 'invented-only truth gate')
    team = load_reviewed_team(reviewed_team_directory)
    scorer = team.matched_scoring
    pools = {uid: list(prompts[uid].canonical_assets) for uid in users}
    baseline = {uid: dict(pool_sha256=prompts[uid].canonical_pool_sha256,
                          ranking=pools[uid][:10]) for uid in users}

    def strict(subset, methods, primary):
        return scorer.compare_rankings(users=subset, eligible_assets=bundle['manifest']['eligible_assets'],
            ordered_pools={u: pools[u] for u in subset}, method_records=methods,
            truth={u: truth[u] for u in subset}, primary_method=primary, reference_method='baseline')

    base_check = strict(users, {'baseline': baseline, 'baseline_validation': baseline}, 'baseline_validation')
    records, scores = {'baseline': baseline}, {}
    scores['baseline'] = {u: scorer.binary_ndcg10(baseline[u]['ranking'], set(truth[u])) for u in users}
    coverage, valid_users = {}, {}
    for arm in n.ARMS:
        outcomes = {o['user_id']: o for o in accepted['outcomes'] if o['arm'] == arm}
        valid = [u for u in users if outcomes[u]['accepted']]
        valid_users[arm] = valid
        records[arm] = {u: dict(pool_sha256=outcomes[u]['pool_sha256'], ranking=outcomes[u]['ranking']) for u in valid}
        if valid:
            strict(valid, {'baseline': {u: baseline[u] for u in valid}, arm: records[arm]}, arm)
        scores[arm] = {u: (scorer.binary_ndcg10(outcomes[u]['ranking'], set(truth[u]))
                           if outcomes[u]['accepted'] else 0.0) for u in users}
        coverage[arm] = dict(fixed_users=len(users), accepted=len(valid), unserved=len(users)-len(valid),
            service_coverage=len(valid)/len(users),
            reasons=dict(Counter(o['reason'] for o in outcomes.values() if o['reason'])),
            eos_kinds=dict(Counter(o['eos_kind'] for o in outcomes.values() if o['eos_complete'])))
    nonempty = [u for u in users if truth[u]]
    metrics = {arm: dict(users=len(users), nonempty_truth_users=len(nonempty),
        ndcg_at_10=sum(values.values())/len(users),
        ndcg_at_10_nonempty=sum(values[u] for u in nonempty)/len(nonempty) if nonempty else None)
        for arm, values in scores.items()}
    common = [u for u in users if all(u in records[arm] for arm in n.ARMS)]
    common_result = (strict(common, {arm: {u: records[arm][u] for u in common}
                                    for arm in ('baseline',)+n.ARMS}, 'constrained') if common else None)
    # Baseline/strict-scoring arithmetic must remain unchanged on complete routes.
    n.require(metrics['baseline']['ndcg_at_10'] == base_check['metrics']['baseline']['ndcg_at_10'],
              'baseline metric disagreement')
    return dict(schema='invented-status-scoring-preview-v1', synthetic_only=True,
        status='pending_team_approval_not_real_scoring', policy_sha256=n.sha(policy_bytes),
        input_sha256=context.trust.bundle_sha256, evidence_sha256=evidence_sha256,
        truth_sha256=v1.digest({u: sorted(truth[u]) for u in users}),
        strict_scorer_revision=TEAM_REVISION, strict_source_sha256=SOURCE_PINS,
        fixed_users=len(users), metrics=metrics, coverage=coverage,
        native_accounting={k:accepted[k] for k in ['operational_failures','worker_failures',
                                                 'not_started_attempts','unconfirmed_workers']},
        primary_delta=metrics['constrained']['ndcg_at_10']-metrics['baseline']['ndcg_at_10'],
        common_valid=dict(users=len(common), secondary_only=True, strict_result=common_result),
        # Caller must keep this diagnostic private for any future real version.
        private_paired_differences={arm: [scores[arm][u]-scores['baseline'][u] for u in users] for arm in n.ARMS})
