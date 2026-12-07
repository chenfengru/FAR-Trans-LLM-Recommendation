"""Authenticated preparation seams; invented-only, with independently pinned APIs."""
from dataclasses import asdict
import json

from individual.chenfengru.final_llm_v1 import prompt_contract as prompt
from individual.chenfengru.final_native_v1 import native as base
from individual.chenfengru.final_native_v1.team_api import load_reviewed_team


class AuthorizationBlocked(ValueError):
    pass


def require_real_authorization(*args, **kwargs):
    # No flag, environment variable or self-declared approved:true can open this.
    raise AuthorizationBlocked('Real input/model execution is not authorized by this source-preparation version')


def prepare_real_sources(*args, **kwargs):
    require_real_authorization()  # Before touching paths, discovering env or imports.


def token_hash(ids):
    return base.sha(json.dumps(ids, separators=(',', ':')).encode())


class FakeRenderer:
    kind = 'invented_fake_renderer_not_tokenizer_measurement'
    def render(self, prepared):
        # Simulation only: contract template identity is a declared stand-in.
        return list(bytes.fromhex(prepared.prompt_sha256))
    template_sha256 = json.loads(base.CONFIG_BYTES)['chat_template_sha256']


class OfflineTokenizerRenderer:
    kind = 'actual_offline_tokenizer_only'
    def __init__(self, path):
        from individual.chenfengru.final_llm_constrained_v1.runner import snapshot
        from transformers import AutoTokenizer
        self.tokenizer = AutoTokenizer.from_pretrained(str(snapshot(path)), local_files_only=True,
                                                       trust_remote_code=False)
        self.template_sha256 = base.sha(self.tokenizer.chat_template.encode())
    def render(self, prepared):
        from individual.chenfengru.final_llm_v1.preflight import rendered_ids
        return rendered_ids(self.tokenizer, prepared.to_messages())


def profiles(records, renderer):
    expected = json.loads(base.CONFIG_BYTES)['chat_template_sha256']
    base.require(renderer.template_sha256 == expected, 'template identity mismatch')
    result = []
    for record in records:
        p = prompt.prepare_prompt(record)
        ids = renderer.render(p)
        base.require(type(ids) is list and ids and all(type(i) is int and i >= 0 for i in ids) and len(ids) <= 8192,
                     'rendered input token budget/type')
        result.append(dict(user_id=p.user_id, prompt_sha256=p.prompt_sha256,
            rendered_token_ids_sha256=token_hash(ids), chat_template_sha256=renderer.template_sha256,
            input_tokens=len(ids)))
    return result


def reconstruct_invented(data, source_receipts, *, external, team_directory, renderer):
    """Use actual pinned bridge reconstruction, not self-resealed record checks.

    external must be delivered independently by the input owner. This synthetic
    seam does not claim that fabricated source receipts authenticate real CSVs.
    The real path is closed, including complete raw CSV hashing permissions.
    """
    team = load_reviewed_team(team_directory)
    b = team.input_bridge
    snap = b.snapshot_inputs(data, cutoff=prompt.CUTOFF)
    base.require(all(u.startswith('INVENTED-') for u in snap['users']) and
                 all(a.startswith('INVENTED-') for a in snap['eligible']), 'invented-only reconstruction')
    selected = prompt.outcome_blind_sample(snap['users'], n=200, seed=20261208)
    base.require(tuple(selected) == tuple(external['selected_users']), 'independent selected-user pin mismatch')
    base.require(prompt.digest(source_receipts) == external['source_receipts_sha256'], 'source receipt anchor mismatch')
    bundle = b.build_bundle(data, source_receipts, cutoff=prompt.CUTOFF, selected_users=selected,
        expected_cohort_sha256=external['cohort_sha256'], expected_universe_sha256=external['universe_sha256'])
    raw = prompt.canonical(bundle)
    base.require(base.sha(raw) == external['bundle_sha256'], 'external bundle byte pin mismatch')
    result = b.validate_bundle(bundle, data, source_receipts, cutoff=prompt.CUTOFF, selected_users=selected,
        expected_manifest_sha256=external['manifest_sha256'], expected_cohort_sha256=external['cohort_sha256'],
        expected_universe_sha256=external['universe_sha256'])
    base.require(result['valid'] is True, 'independent bridge reconstruction failed')
    rendered = prompt.canonical(profiles(bundle['records'], renderer))
    attestation = prompt.canonical(dict(schema='native-input-reconstruction-attestation-v1',
        validator_revision=base.TEAM_REVISION, bundle_sha256=external['bundle_sha256'],
        manifest_sha256=external['manifest_sha256'], source_receipts_sha256=external['source_receipts_sha256'],
        cohort_sha256=external['cohort_sha256'], universe_sha256=external['universe_sha256'],
        selected_users_sha256=prompt.digest(selected), valid=True))
    trust = base.InputTrust(external['bundle_sha256'], external['manifest_sha256'],
        external['source_receipts_sha256'], external['cohort_sha256'], external['universe_sha256'],
        tuple(selected), base.sha(attestation), base.sha(rendered))
    return base.accept_inputs(raw, rendered, attestation, trust)


def reconstruct_invented_files(paths, *, source_byte_pins, external, team_directory, renderer):
    """Pinned four-file reader seam, for explicitly invented fixtures only.

    This performs complete raw-byte hashing/CSV decoding. It is not the real API
    and provides no permission to touch real files; prepare_real_sources refuses
    before I/O. External source pins must be independently supplied.
    """
    team=load_reviewed_team(team_directory)
    data,receipts=team.input_bridge.read_sources(paths,cutoff=prompt.CUTOFF,expected_sha256=source_byte_pins)
    return reconstruct_invented(data,receipts,external=external,team_directory=team_directory,renderer=renderer)


def context_files(context):
    base.materials(context)
    return {'inputs.json':context.bundle_bytes, 'profiles.json':context.profiles_bytes,
            'reconstruction.json':context.reconstruction_bytes,
            'trust.json':prompt.canonical(asdict(context.trust))}


def restore_context(files):
    trust = base.strict_json(files['trust.json']);trust['selected_users'] = tuple(trust['selected_users'])
    return base.accept_inputs(files['inputs.json'], files['profiles.json'], files['reconstruction.json'], base.InputTrust(**trust))
