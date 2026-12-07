"""Versioned terminal-ledger acceptance with serial global-stop invariants.

Reuses unchanged v1 input, raw/parser/mapping/EOS and operational checks. A sealed
journal establishes consistency of documented execution, not absence of hidden
calls. No executor, model calls, real-input guard removal or historical conversion.
"""
from individual.chenfengru.final_llm_v1 import prompt_contract as v1
from individual.chenfengru.final_native_v1 import native as previous

InputTrust = previous.InputTrust
Context = previous.Context
CONFIG_BYTES = previous.CONFIG_BYTES
CONFIG_SHA256 = previous.CONFIG_SHA256
accept_inputs = previous.accept_inputs
materials = previous.materials
plan = previous.plan
sha = previous.sha
require = previous.require

SCHEMA = 'native-paired-terminal-ledger-v2'
ACCEPTANCE_POLICY = 'native-acceptance-global-stop-v2'
ARMS = previous.ARMS
TOKEN_SEMANTICS = 'mlx-lm-0.31.3-generation_tokens-n-plus-1-includes-terminal-eos'
OPERATIONAL_FAILURES = previous.STATUSES - {'completed', 'not_started'}
ORIGINAL_KEYS = ('schema input_sha256 profiles_sha256 config run_id plan_sha256 workers attempts').split()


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


def _validate_journal(evidence, slots, spec):
    """Single worker/attempt active; failure latches globally across all batches."""
    events = evidence['events']
    require(type(events) is list, 'ordered event journal required')
    workers, attempts = evidence['workers'], evidence['attempts']
    worker_order = list(dict.fromkeys(s['worker_id'] for s in slots))
    worker_positions = {w: [i for i, s in enumerate(slots) if s['worker_id'] == w] for w in worker_order}
    cursor = 0
    worker_cursor = 0
    active_worker = active_attempt = None
    first_failure = None
    seen_workers, started_slots, ended_slots = set(), set(), set()
    for sequence, event in enumerate(events):
        previous.keys(event, 'sequence kind worker_id attempt_id', 'journal event schema')
        require(type(event['sequence']) is int and event['sequence'] == sequence, 'journal sequence mismatch')
        kind, wid, aid = event['kind'], event['worker_id'], event['attempt_id']
        require(kind in {'worker_start', 'attempt_start', 'attempt_end', 'worker_end'} and
                type(wid) is str and wid in workers, 'journal event kind/worker mismatch')
        if kind == 'worker_start':
            require(first_failure is None, 'worker execution after global operational stop')
            require(active_worker is None and active_attempt is None and aid is None and
                    worker_cursor < len(worker_order) and wid == worker_order[worker_cursor],
                    'worker launch order/overlap mismatch')
            require(cursor < spec['permitted_slots'], 'execution beyond planned phase boundary')
            require(workers[wid]['status'] != 'not_started', 'unstarted worker has launch event')
            active_worker = wid
            worker_cursor += 1
            seen_workers.add(wid)
        elif kind == 'attempt_start':
            require(first_failure is None, 'attempt execution after global operational stop')
            require(active_worker == wid and active_attempt is None and cursor < spec['permitted_slots'],
                    'attempt overlap/phase boundary mismatch')
            require(cursor < len(slots) and slots[cursor]['worker_id'] == wid and
                    slots[cursor]['attempt_id'] == aid and attempts[cursor]['status'] != 'not_started',
                    'attempt start order/identity mismatch')
            active_attempt = cursor
            started_slots.add(cursor)
        elif kind == 'attempt_end':
            require(active_worker == wid and active_attempt is not None and
                    slots[active_attempt]['attempt_id'] == aid, 'attempt terminal event mismatch')
            status = attempts[active_attempt]['status']
            require(status != 'not_started', 'unstarted attempt has terminal event')
            ended_slots.add(active_attempt)
            if status in OPERATIONAL_FAILURES:
                require(first_failure is None, 'multiple executed failures after stop')
                first_failure = sequence
            cursor += 1
            active_attempt = None
        else:
            require(active_worker == wid and active_attempt is None and aid is None,
                    'worker terminal event order mismatch')
            w = workers[wid]
            failed = w['status'] in {'error', 'timeout'} or not w['termination_confirmed']
            if failed:
                if first_failure is None:
                    first_failure = sequence
            else:
                require(first_failure is None and w['status'] == 'completed' and
                        cursor == worker_positions[wid][-1] + 1, 'premature normal worker exit')
            active_worker = None
    require(active_worker is None and active_attempt is None, 'missing terminal process/attempt event')
    require(started_slots == ended_slots == {i for i, a in enumerate(attempts) if a['status'] != 'not_started'},
            'attempt journal coverage mismatch')
    require(seen_workers == {w for w in workers if workers[w]['status'] != 'not_started'},
            'worker journal coverage mismatch')
    # A serial prefix is required even if timestamps are forged, equal or skewed.
    require(started_slots == set(range(cursor)), 'non-prefix executed plan')
    previous.keys(evidence['completion'], 'kind first_failure_event', 'run completion schema')
    failure_event = evidence['completion']['first_failure_event']
    require(failure_event is None or type(failure_event) is int, 'failure event ordinal type')
    if first_failure is not None:
        expected = dict(kind='operational_abort', first_failure_event=first_failure)
    else:
        require(cursor == spec['permitted_slots'], 'unexplained stopped suffix')
        expected = dict(kind='pilot_boundary' if spec['phase'] == 'pilot' else 'completed', first_failure_event=None)
    require(evidence['completion'] == expected, 'abort/pilot/completion declaration mismatch')
    return dict(execution_outcome=expected['kind'], first_failure_event=first_failure,
                started_attempts=cursor, not_started_attempts=len(slots)-cursor,
                event_count=len(events), event_journal_sha256=v1.digest(events))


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
    result = previous.accept_evidence(context, projection_bytes,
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
                status='design_accepted_invented_only_execution_not_authorized',
                evidence_sha256=expected_sha256, structural_projection_sha256=sha(projection_bytes),
                execution_spec_sha256=execution_spec_sha256, token_semantics=TOKEN_SEMANTICS, **journal)
