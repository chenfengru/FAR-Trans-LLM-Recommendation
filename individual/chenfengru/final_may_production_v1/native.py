"""May context binding for frozen Native V2 semantics.

Structural acceptance is ported verbatim except for context resolution and
provenance labels. Historical modules keep their original invented-only gates.
"""
import json
from datetime import datetime
from individual.chenfengru.final_native_v1 import native as previous
from individual.chenfengru.final_native_v2.native import (
    SCHEMA, ACCEPTANCE_POLICY, ORIGINAL_KEYS, TOKEN_SEMANTICS, _validate_journal,
)
from individual.chenfengru.final_llm_v1 import prompt_contract as v1
from .intake import MayContext

CONFIG_BYTES = previous.CONFIG_BYTES
CONFIG_SHA256 = previous.CONFIG_SHA256
ARMS = previous.ARMS
State, POLICY = previous.State, previous.POLICY
STATUSES = previous.STATUSES
sha, require, keys = previous.sha, previous.require, previous.keys
strict_json, number, _binding = previous.strict_json, previous.number, previous._binding


def materials(context):
    require(type(context) is MayContext, 'authenticated May context required')
    return context.materials


def plan(context, run_id):
    """Seal before startup; includes not-started slots, deterministic batches/order."""
    materials(context)
    v1.valid_id(run_id)
    result = []
    for i, uid in enumerate(context.trust.selected_users):
        for arm in (ARMS if i % 2 == 0 else tuple(reversed(ARMS))):
            result.append(dict(user_id=uid, arm=arm, worker_id=f'batch-{i//20:03}',
                               attempt_id=v1.digest([run_id, uid, arm])))
    return result


def execution_spec(context, run_id, *, phase):
    """Seal before startup; independent pin prevents retrospective pause selection.

    Full synthetic fixtures can be smaller than 200; an eventual real protocol
    requires the separately authenticated fixed 200-user selection. No real API.
    """
    slots = plan(context, run_id)
    require(phase in {'full', 'pilot'}, 'unknown execution phase')
    require(phase != 'pilot' or len(slots) >= 40, 'pilot requires at least twenty planned users')
    return dict(schema='native-execution-spec-v2', policy=ACCEPTANCE_POLICY, run_id=run_id,
                plan_sha256=v1.digest(slots), config_sha256=CONFIG_SHA256,
                phase=phase, permitted_slots=40 if phase == 'pilot' else len(slots),
                ordering='serial-parent-journal-contiguous-v1',
                stop_rule='first-operational-failure-global-no-retry', token_semantics=TOKEN_SEMANTICS)


def accept_structure(context, evidence_bytes, *, expected_sha256, run_id):
    """No inference: verify a proposed normalized terminal ledger and raw outputs.

    This is not a reader for old synthetic receipts. A future executor must emit
    actual terminal-token/state evidence instead of fabricating absent metadata.
    """
    v1.valid_sha(expected_sha256)
    require(sha(evidence_bytes) == expected_sha256, 'evidence byte seal mismatch')
    bundle, profiles, prompts = materials(context)
    evidence = strict_json(evidence_bytes)
    keys(evidence, 'schema input_sha256 profiles_sha256 config run_id plan_sha256 workers attempts', 'native envelope schema')
    expected_plan = plan(context, run_id)
    require(evidence['schema'] == 'native-paired-terminal-ledger-v1-proposed' and
            evidence['input_sha256'] == context.trust.bundle_sha256 and
            evidence['profiles_sha256'] == context.trust.profiles_sha256 and
            v1.canonical(evidence['config']) == CONFIG_BYTES and evidence['run_id'] == run_id and
            evidence['plan_sha256'] == v1.digest(expected_plan), 'native run binding mismatch')
    require(type(evidence['workers']) is dict and set(evidence['workers']) ==
            {p['worker_id'] for p in expected_plan}, 'worker accounting mismatch')
    for w in evidence['workers'].values():
        keys(w, 'status exitcode termination_confirmed failure_reason', 'worker schema')
        require(w['status'] in {'completed', 'error', 'timeout', 'not_started'} and
                type(w['termination_confirmed']) is bool and
                (w['exitcode'] is None or type(w['exitcode']) is int), 'worker state types')
        if w['status'] == 'completed':
            require(w['exitcode'] == 0 and w['termination_confirmed'] and w['failure_reason'] is None,
                    'normal worker completion contradiction')
        else:
            require(type(w['failure_reason']) is str and bool(w['failure_reason']), 'worker failure reason required')
            if w['status'] == 'not_started':
                require(w['exitcode'] is None and w['termination_confirmed'], 'not-started worker contradiction')
    aa = evidence['attempts']
    require(type(aa) is list and len(aa) == len(expected_plan), 'complete attempt accounting required')
    seen, outcomes = set(), []
    for a, slot in zip(aa, expected_plan):
        keys(a, 'user_id arm worker_id attempt_id attempt_number binding status raw_text raw_valid '
             'eos_observed last_token_id finish_reason eos_kind constraint started_at elapsed_seconds '
             'input_tokens output_tokens fallback_used retry_used repair_used failure_reason', 'attempt schema')
        require(all(a[k] == slot[k] for k in slot) and a['attempt_id'] not in seen, 'route/attempt identity mismatch')
        seen.add(a['attempt_id'])
        require(type(a['attempt_number']) is int and a['attempt_number'] == 1 and
                all(a[k] is False for k in ['fallback_used', 'retry_used', 'repair_used']),
                'single-attempt/no-fallback/no-repair contract')
        uid, arm = a['user_id'], a['arm']
        require(a['binding'] == _binding(context, prompts[uid], profiles[uid]), 'attempt input/prompt/mapping/config mismatch')
        require(a['status'] in STATUSES and (a['raw_text'] is None or type(a['raw_text']) is str), 'attempt status/raw types')
        w = evidence['workers'][a['worker_id']]
        if w['status'] == 'completed':
            require(a['status'] == 'completed', 'completed worker has nonterminal planned slot')
        if w['status'] == 'not_started':
            require(a['status'] == 'not_started', 'unstarted worker has executed attempt')
        if a['status'] == 'not_started':
            require(all(a[k] is None for k in ['raw_text', 'raw_valid', 'eos_observed', 'last_token_id',
                    'finish_reason', 'eos_kind', 'constraint', 'started_at', 'elapsed_seconds',
                    'input_tokens', 'output_tokens']), 'not-started metadata must be unavailable')
        else:
            require(type(a['started_at']) is str, 'attempt start required')
            stamp = datetime.fromisoformat(a['started_at'].replace('Z', '+00:00'))
            require(stamp.tzinfo is not None and number(a['elapsed_seconds']), 'attempt time evidence')
            require(type(a['input_tokens']) is int and a['input_tokens'] == profiles[uid]['input_tokens'] and
                    (a['output_tokens'] is None or type(a['output_tokens']) is int and 0 <= a['output_tokens'] <= 256),
                    'attempt token evidence')
        require(a['eos_observed'] is None or type(a['eos_observed']) is bool, 'EOS observation type')
        require(a['last_token_id'] is None or type(a['last_token_id']) is int, 'terminal token type')
        if a['eos_observed'] is not None and a['last_token_id'] is not None:
            require(a['eos_observed'] == (a['last_token_id'] == 151645), 'EOS observation/token contradiction')
        raw_valid, ranking = None, None
        if a['raw_text'] is not None:
            try:
                ranking = v1.decode_alias_top10(a['raw_text'], prompts[uid])
                raw_valid = True
            except ValueError:
                raw_valid = False
        require(a['raw_valid'] is None or type(a['raw_valid']) is bool, 'raw validity type')
        require(a['raw_valid'] is None or a['raw_valid'] == raw_valid, 'raw validity contradiction')
        if a['status'] == 'completed':
            require(a['raw_valid'] is raw_valid and type(raw_valid) is bool and
                    a['failure_reason'] is None and type(a['output_tokens']) is int,
                    'completed attempt evidence incomplete')
            expected_eos_kind = (('constraint_enforced' if arm == 'constrained' else 'free_form_observed')
                                 if a['eos_observed'] is True else None)
            require(a['eos_kind'] == expected_eos_kind,
                    'EOS provenance mismatch')
            if arm == 'constrained':
                keys(a['constraint'], 'policy final_phase final_text eos_enforced', 'constraint completion schema')
                require(type(a['constraint']['eos_enforced']) is bool and
                        a['constraint'] == dict(policy=POLICY, final_phase='done',
                        final_text=a['raw_text'], eos_enforced=a['eos_observed'] is True), 'constraint completion mismatch')
                require(State().advance(a['raw_text']).phase == 'done', 'constraint raw/state mismatch')
            else:
                require(a['constraint'] is None, 'free-form has constrained state')
        else:
            require(type(a['failure_reason']) is str and bool(a['failure_reason']), 'operational failure reason required')
        eos_complete = a['eos_observed'] is True and a['last_token_id'] == 151645 and a['finish_reason'] == 'stop'
        accepted = a['status'] == 'completed' and raw_valid is True and eos_complete and w['termination_confirmed']
        if not w['termination_confirmed']:
            reason = 'worker_termination_unconfirmed'
        elif a['status'] != 'completed':
            reason = a['status']
        elif raw_valid is not True:
            reason = 'invalid_raw'
        elif not eos_complete:
            reason = 'incomplete_native_eos'
        else:
            reason = None
        outcomes.append(dict(**slot, status=a['status'], raw_valid=raw_valid, eos_complete=eos_complete,
                             eos_kind=a['eos_kind'], accepted=accepted, reason=reason,
                             ranking=ranking if accepted else None,
                             pool_sha256=prompts[uid].canonical_pool_sha256))
    return dict(schema='native-acceptance-proposal-v1', synthetic_only=False,
                status='may_development_native_structure_checked', evidence_sha256=expected_sha256,
                input_sha256=context.trust.bundle_sha256, config_sha256=CONFIG_SHA256,
                plan_sha256=evidence['plan_sha256'], outcomes=outcomes,
                operational_failures=sum(a['status'] not in {'completed', 'not_started'} for a in aa),
                worker_failures=sum(w['status'] in {'error', 'timeout'} for w in evidence['workers'].values()),
                not_started_attempts=sum(a['status'] == 'not_started' for a in aa),
                unconfirmed_workers=sum(not w['termination_confirmed'] for w in evidence['workers'].values()))


def accept_evidence(context, evidence_bytes, *, expected_sha256, execution_spec_sha256, run_id):
    """Only v2 evidence; no defaulting missing events or backfilling old receipts."""
    v1.valid_sha(expected_sha256)
    v1.valid_sha(execution_spec_sha256)
    require(sha(evidence_bytes) == expected_sha256, 'native v2 byte seal mismatch')
    e = previous.strict_json(evidence_bytes)
    previous.keys(e, ' '.join(ORIGINAL_KEYS + ['execution_spec', 'events', 'completion']), 'native v2 envelope schema')
    require(e['schema'] == SCHEMA, 'explicit native v2 schema required')
    require(type(e['execution_spec']) is dict and v1.digest(e['execution_spec']) == execution_spec_sha256,
            'independent pre-start execution-spec pin mismatch')
    expected_spec = execution_spec(context, run_id, phase=e['execution_spec'].get('phase'))
    require(e['execution_spec'] == expected_spec, 'execution specification mismatch')
    # Structural projection ONLY: generation records/config/worker states are
    # unchanged. Reuse the reviewed v1 strict checks without editing that version.
    projection = {key: e[key] for key in ORIGINAL_KEYS}
    projection['schema'] = 'native-paired-terminal-ledger-v1-proposed'
    projection_bytes = v1.canonical(projection)
    result = accept_structure(context, projection_bytes,
                                     expected_sha256=sha(projection_bytes), run_id=run_id)
    for a in e['attempts']:
        if a['status'] == 'completed':
            # Pinned stream_generate final GenerationResponse reports n+1,
            # including EOS even though EOS is not added to detokenized text.
            require(type(a['output_tokens']) is int and a['output_tokens'] >= 1,
                    'completed generation count must be positive')
            if a['raw_text'] and a['eos_observed'] is True:
                require(a['output_tokens'] >= 2, 'nonempty generated text plus EOS requires content and terminal tokens')
    journal = _validate_journal(e, plan(context, run_id), expected_spec)
    return dict(result, schema='native-acceptance-v2',
                status='may_development_native_accepted',
                evidence_sha256=expected_sha256, structural_projection_sha256=sha(projection_bytes),
                execution_spec_sha256=execution_spec_sha256, token_semantics=TOKEN_SEMANTICS, **journal)
