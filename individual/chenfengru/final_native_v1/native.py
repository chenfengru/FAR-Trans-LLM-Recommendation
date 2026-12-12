"""Pure saved-native acceptance proposal. Currently refuses non-invented inputs.

No model/tokenizer, data-file reader, truth/scorer, retries or fallback. External
trust anchors must come from an independent handoff; hashes are not permissions.
"""
from dataclasses import dataclass
from datetime import datetime
import hashlib
import json
import math
from pathlib import Path

from individual.chenfengru.final_llm_v1 import prompt_contract as v1
from individual.chenfengru.final_llm_constrained_v1.constraint import State, POLICY
from .team_api import TEAM_REVISION, SOURCE_PINS

ARMS = ('free', 'constrained')
CONFIG = {
    'schema': 'frozen-history-aware-qwen-runtime-v1',
    'model': 'Qwen/Qwen3-4B-MLX-4bit',
    'requested_revision': '52a5ab34fa604bc8af6d3ce0cac0cab10b7eb495',
    'resolved_revision': '52a5ab34fa604bc8af6d3ce0cac0cab10b7eb495',
    'model_config_sha256': '76eae114d67a444c7296be7a6bc0409ecc15c340e113f1bac7572cb7d0928b6f',
    'tokenizer_sha256': 'aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4',
    'chat_template_sha256': 'a55ee1b1660128b7098723e0abcd92caa0788061051c62d51cbe87d9cf1974d8',
    'generation_source_sha256': '270778ad53eaca55a8533d82e6752660fe5d2605c4aa0879b48a50a91f69345f',
    'packages': {'mlx': '0.32.4', 'mlx-lm': '0.31.3', 'transformers': '5.20.2', 'tokenizers': '0.23.3'},
    'temperature': 0.0, 'seed': 0, 'max_input_tokens': 8192, 'max_output_tokens': 256,
    'prefill_step_size': 2048, 'kv_bits': None, 'max_kv_size': None,
    'enable_thinking': False, 'add_generation_prompt': True, 'eos_token_ids': [151645],
    'prompt_schema': v1.SCHEMA, 'history_cap': 20, 'alias_seed': 20261207,
    'display_seed': 20261206, 'constraint_policy': POLICY,
    'worker_deadline_seconds': 600,
    'method_source_sha256': {
        'individual/chenfengru/final_llm_v1/prompt_contract.py': '625950307dcdc6321d980925b4ed892402666da704529c2f932f939f4fc0df99',
        'individual/chenfengru/final_llm_constrained_v1/constraint.py': 'c0ac3973c9973e4bdca6a28bc305d76b10b77c17a29611a3acf15ffa3982a1b1',
        'hw2/inference/output_validation.py': '908afceba0b419ee8c090bf405194ced50243fe28158eda9ad2caaf6848d6510',
    },
}
# Immutable bytes are authoritative; mutating an exported dict cannot change pins.
CONFIG_BYTES = v1.canonical(CONFIG)
CONFIG_SHA256 = hashlib.sha256(CONFIG_BYTES).hexdigest()
STATUSES = frozenset({'completed', 'startup_error', 'load_error', 'generation_error',
                      'timeout', 'abnormal_exit', 'input_error', 'not_started'})


def require(ok, message):
    if not ok:
        raise ValueError(message)  # Deliberately omit private IDs/raw text/paths.


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def strict_json(raw):
    require(type(raw) is bytes, 'exact JSON bytes required')
    def pairs(items):
        value = {}
        for key, item in items:
            require(key not in value, 'duplicate JSON key')
            value[key] = item
        return value
    def constant(_):
        raise ValueError('nonfinite JSON value')
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)


def keys(value, expected, message):
    require(type(value) is dict and set(value) == set(expected.split()), message)


def number(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


@dataclass(frozen=True)
class InputTrust:
    """Independently supplied pins, NOT self-authentication or authorization."""
    bundle_sha256: str
    manifest_sha256: str
    source_receipts_sha256: str
    cohort_sha256: str
    universe_sha256: str
    selected_users: tuple
    reconstruction_receipt_sha256: str
    profiles_sha256: str


@dataclass(frozen=True)
class Context:
    bundle_bytes: bytes
    profiles_bytes: bytes
    reconstruction_bytes: bytes
    trust: InputTrust


def accept_inputs(bundle_bytes, profiles_bytes, reconstruction_bytes, trust):
    """Validate byte seals + independent reconstruction receipt + unchanged V1.

    Reconstruction is supplied by the input owner from the pinned bridge; this
    function never opens historical source files. Its authenticity must be checked
    out of band. Only invented IDs are currently permitted, even with valid pins.
    """
    require(type(trust) is InputTrust, 'external input trust required')
    root = Path(__file__).resolve().parents[3]
    for path, pin in json.loads(CONFIG_BYTES)['method_source_sha256'].items():
        require(sha((root/path).read_bytes()) == pin, 'frozen method source drift')
    for field in ('bundle_sha256', 'manifest_sha256', 'source_receipts_sha256',
                  'cohort_sha256', 'universe_sha256', 'reconstruction_receipt_sha256',
                  'profiles_sha256'):
        v1.valid_sha(getattr(trust, field))
    require(type(trust.selected_users) is tuple and trust.selected_users and
            len(set(trust.selected_users)) == len(trust.selected_users), 'selected user anchor')
    require(sha(bundle_bytes) == trust.bundle_sha256 and
            sha(profiles_bytes) == trust.profiles_sha256 and
            sha(reconstruction_bytes) == trust.reconstruction_receipt_sha256, 'external byte pin mismatch')
    b, profiles, receipt = map(strict_json, (bundle_bytes, profiles_bytes, reconstruction_bytes))
    keys(b, 'manifest records manifest_sha256', 'input envelope schema')
    m = b['manifest']
    keys(m, 'schema status cutoff candidate_rule feature_version alias_status implementation_sha256 '
         'selection_status sequence_view source_receipts eligible_assets full_warm_users selected_users '
         'g0_cohort_sha256 g0_universe_sha256 records_sha256', 'manifest schema')
    require(m['schema'] == v1.SOURCE_SCHEMA and m['cutoff'] == v1.CUTOFF and
            m['status'] == 'proposal_not_prompt_ready' and m['alias_status'] == 'not_assigned' and
            m['candidate_rule'] == 'g0-g1-recent-buy50-original-asset-v1' and
            m['feature_version'] == 'buy-count-last-day-age-distinct-buyers-v1' and
            m['sequence_view'] == 'all-pre-cutoff-candidate-buys-timestamp-asset-id-tie-v1' and
            m['selection_status'] in {'full_historical_warm_cohort', 'external_subset_requires_frozen_selection_rule'},
            'input contract mismatch')
    require(m['implementation_sha256'] == SOURCE_PINS['input_bridge.py'], 'bridge source mismatch')
    require(b['manifest_sha256'] == trust.manifest_sha256 == v1.digest(m) and
            m['records_sha256'] == v1.digest(b['records']) and
            v1.digest(m['source_receipts']) == trust.source_receipts_sha256, 'manifest seal mismatch')
    require(type(m['selected_users']) is list and tuple(m['selected_users']) == trust.selected_users,
            'selected user order mismatch')
    for field in ('full_warm_users', 'eligible_assets'):
        values = m[field]
        require(type(values) is list and values and len(set(values)) == len(values), 'population schema')
        require(all(type(x) is str and x.startswith('INVENTED-') for x in values),
                'source/invented-only gate; real input adapter not authorized')
    require(set(trust.selected_users) <= set(m['full_warm_users']) and len(m['eligible_assets']) >= 50,
            'population membership mismatch')
    old_hash = lambda x: sha(json.dumps(x, sort_keys=True, separators=(',', ':')).encode())
    require(m['g0_cohort_sha256'] == trust.cohort_sha256 == old_hash(m['full_warm_users']) and
            m['g0_universe_sha256'] == trust.universe_sha256 == old_hash(m['eligible_assets']),
            'historical population anchor mismatch')
    keys(receipt, 'schema validator_revision bundle_sha256 manifest_sha256 source_receipts_sha256 '
         'cohort_sha256 universe_sha256 selected_users_sha256 valid', 'reconstruction receipt schema')
    require(receipt['valid'] is True and receipt == dict(schema='native-input-reconstruction-attestation-v1',
            validator_revision=TEAM_REVISION, bundle_sha256=trust.bundle_sha256,
            manifest_sha256=trust.manifest_sha256, source_receipts_sha256=trust.source_receipts_sha256,
            cohort_sha256=trust.cohort_sha256, universe_sha256=trust.universe_sha256,
            selected_users_sha256=v1.digest(list(trust.selected_users)), valid=True),
            'independent reconstruction attestation mismatch')
    require(type(b['records']) is list and len(b['records']) == len(trust.selected_users), 'input route count')
    require(type(profiles) is list and len(profiles) == len(b['records']), 'profile route count')
    for uid, record, profile in zip(trust.selected_users, b['records'], profiles):
        p = v1.prepare_prompt(record)  # Exact frozen messages, mapping and row order.
        require(p.user_id == uid and set(p.canonical_assets) <= set(m['eligible_assets']), 'record alignment')
        keys(profile, 'user_id prompt_sha256 rendered_token_ids_sha256 chat_template_sha256 input_tokens',
             'profile schema')
        require(profile['user_id'] == uid and profile['prompt_sha256'] == p.prompt_sha256 and
                profile['chat_template_sha256'] == json.loads(CONFIG_BYTES)['chat_template_sha256'],
                'prompt/template profile mismatch')
        v1.valid_sha(profile['rendered_token_ids_sha256'])
        require(type(profile['input_tokens']) is int and 1 <= profile['input_tokens'] <= 8192,
                'input token limit')
    return Context(bundle_bytes, profiles_bytes, reconstruction_bytes, trust)


def materials(context):
    require(type(context) is Context, 'sealed context required')
    # Revalidate immutable byte bindings on every consumer boundary.
    accept_inputs(context.bundle_bytes, context.profiles_bytes, context.reconstruction_bytes, context.trust)
    bundle, profiles = map(strict_json, (context.bundle_bytes, context.profiles_bytes))
    prompts = {r['payload']['user_id']: v1.prepare_prompt(r) for r in bundle['records']}
    return bundle, {p['user_id']: p for p in profiles}, prompts


def binding(context, uid):
    _, profiles, prompts = materials(context)
    require(uid in prompts, 'unknown route')
    return _binding(context, prompts[uid], profiles[uid])


def _binding(context, p, profile):
    return dict(input_sha256=context.trust.bundle_sha256, manifest_sha256=context.trust.manifest_sha256,
                source_record_sha256=p.source_record_sha256, pool_sha256=p.canonical_pool_sha256,
                features_sha256=p.feature_sha256, sequence_sha256=p.sequence_sha256,
                mapping_sha256=p.alias_assignment_sha256, display_sha256=p.display_sha256,
                prompt_sha256=p.prompt_sha256,
                rendered_token_ids_sha256=profile['rendered_token_ids_sha256'], config_sha256=CONFIG_SHA256)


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


def proposed_selection(warm_users):
    """Invented-only demonstration of the pending 200/20 nested selection rule."""
    require(type(warm_users) is list and all(type(u) is str and u.startswith('INVENTED-')
            for u in warm_users), 'invented-only selection gate')
    selected = v1.outcome_blind_sample(warm_users, n=200, seed=20261208)
    return dict(status='pending_team_approval', seed=20261208, main=selected,
                pilot=selected[:20], main_sha256=v1.digest(selected), pilot_sha256=v1.digest(selected[:20]))


def accept_evidence(context, evidence_bytes, *, expected_sha256, run_id):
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
    return dict(schema='native-acceptance-proposal-v1', synthetic_only=True,
                status='invented_only_team_review_pending', evidence_sha256=expected_sha256,
                input_sha256=context.trust.bundle_sha256, config_sha256=CONFIG_SHA256,
                plan_sha256=evidence['plan_sha256'], outcomes=outcomes,
                operational_failures=sum(a['status'] not in {'completed', 'not_started'} for a in aa),
                worker_failures=sum(w['status'] in {'error', 'timeout'} for w in evidence['workers'].values()),
                not_started_attempts=sum(a['status'] == 'not_started' for a in aa),
                unconfirmed_workers=sum(not w['termination_confirmed'] for w in evidence['workers'].values()))
