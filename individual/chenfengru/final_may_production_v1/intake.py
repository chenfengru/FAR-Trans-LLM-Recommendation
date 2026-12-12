"""Authenticated, ZIP-only input intake. No CSV or label path."""
from dataclasses import dataclass
import io
import json
from pathlib import Path
import subprocess
import zipfile

from individual.chenfengru.final_native_v1 import native as base
from individual.chenfengru.final_executor_v1.storage import read
from individual.chenfengru.final_llm_v1 import prompt_contract as p

BASE = 'fd93e47d9b907ebe14eb23aaa45121b0aa18f714'
CPU = '5b7fdac778e57719695f2a33293fccb20008eba5'
ZIP_NAME = 'final-may-200-input-only-20261208-v1.zip'
PROFILE_NAME = 'chen-token-profiles-v1.json'
DELIVERY = {
    'archive': '6774aefb88db6a259c00f179e931b024c28d5164dab1901f45018a5b2d82ca25',
    'inventory': '836d15264c53eac6bad2a941ea6a8962290ddd9e2d9c5d4ba172f7d146aafe6f',
    'manifest': '4d8dd3d48cabc66d9ac3b2100a1f96fd57f1eaa184373594c5e8be9ae428ff89',
    'profiles': '3460f42e80b922050df342bbabfe66bd6568ccf072210d100d91e5378d22e807',
    'bundle': '5c1b28172f42a0822de92696baa0d8dcc33dde9b32e32d75001ab4fb56007c46',
    'reconstruction': '077ec4d1e4ae1206f0b5cca4f9915806ba962107cb0d5b93ef6f07a7bf8747bf',
    'sample': '49282043f07d5b7148c20a0e71747bb654c41d4dd9f2136a84c6b22362cb11c1',
    'source_receipts': '0bacdb32042d96f89e7b7576d71d81cc8b2b5ec1f97dc5122953809f5861b8ed',
    'cohort': '315a917310a94a910cdcb24d42546ceb62e9ccdcc48ddb94a698c3976f49ba7f',
    'universe': '91758228a0c8a9880a9849381f56e2854fe1392f7527f28508ce64019eb7272d',
}
FILES = dict(zip(('inputs.json', 'profiles.json', 'reconstruction.json', 'sample.json'),
                 ('bundle', 'profiles', 'reconstruction', 'sample')))
MEMBERS = set('inputs.json reconstruction.json sample.json chen-prompt-view.json configuration.json completion.json compatibility.json'.split())


def source_digest():
    directory = Path(__file__).resolve().parent
    repo = directory.parents[2]
    # Historical tracked bytes must match the published base even on a reviewed
    # adapter commit. This also protects tracked runtime dependencies indirectly.
    diff = subprocess.check_output(['git', 'diff', '--name-only', BASE, '--',
                                    '.', f':(exclude){directory.relative_to(repo)}'], cwd=repo)
    base.require(not diff, 'historical source drift')
    return p.digest({f.name: base.sha(read(f)) for f in directory.glob('*.py')})


def authorization(raw, expected_sha, phase, root, source_sha, pilot_pin=None):
    base.require(base.sha(raw) == expected_sha, 'external authorization byte pin mismatch')
    permit = base.strict_json(raw)
    base.keys(permit, 'schema phase run_directory source_sha256 delivery config_sha256 owner_reference review_reference input_access_reference pilot_inventory_sha256 pilot_acceptance_sha256',
              'May authorization schema')
    base.require(permit['schema'] == 'may-production-authorization-v1' and
                 permit['phase'] == phase and permit['run_directory'] == str(root.resolve()) and
                 permit['source_sha256'] == source_sha and permit['delivery'] == DELIVERY and
                 permit['config_sha256'] == base.CONFIG_SHA256 and
                 permit['pilot_inventory_sha256'] == pilot_pin, 'May authorization scope mismatch')
    for key in ('owner_reference', 'review_reference', 'input_access_reference'):
        base.require(type(permit[key]) is str and permit[key].strip(), 'authenticated reference required')
    if phase == 'pilot':
        base.require(permit['pilot_acceptance_sha256'] is None, 'pilot has no prior acceptance')
    else:
        p.valid_sha(permit['pilot_acceptance_sha256'])
    return permit


def load_delivery(directory):
    archive = read(directory / ZIP_NAME)
    base.require(base.sha(archive) == DELIVERY['archive'], 'May archive drift')
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        names = z.namelist()
        base.require(len(names) == 8 and set(names) == MEMBERS | {'input-delivery-inventory.json'}, 'delivery allowlist')
        raw = z.read('input-delivery-inventory.json')
        base.require(base.sha(raw) == DELIVERY['inventory'], 'delivery inventory drift')
        inv = base.strict_json(raw)['files']
        base.require(set(inv) == MEMBERS, 'inventory member drift')
        for member in names:
            if member == 'input-delivery-inventory.json':
                continue
            b = z.read(member)  # CRC checked by zipfile.
            base.require(inv[member] == dict(bytes=len(b), sha256=base.sha(b)), 'delivery member mismatch')
        files = {n: z.read(n) for n in ('inputs.json', 'reconstruction.json', 'sample.json')}
    files['profiles.json'] = read(directory / PROFILE_NAME)
    return files


@dataclass(frozen=True)
class MayContext:
    trust: base.InputTrust
    materials: tuple


def accept_files(files, pins):
    """Check execution boundary bindings once per process; pins come from scope."""
    base.require(set(files) == set(FILES), 'May context allowlist')
    for name, key in FILES.items():
        base.require(base.sha(files[name]) == pins[key], 'May context byte seal mismatch')
    bundle, profiles, receipt, sample = (base.strict_json(files[n]) for n in FILES)
    m = bundle['manifest']
    users = m['selected_users']
    warm, eligible = m['full_warm_users'], m['eligible_assets']
    old_hash = lambda x: base.sha(json.dumps(x, sort_keys=True, separators=(',', ':')).encode())
    base.require(m['schema'] == p.SOURCE_SCHEMA and m['cutoff'] == p.CUTOFF and
                 m['implementation_sha256'] == base.SOURCE_PINS['input_bridge.py'] and
                 m['candidate_rule'] == 'g0-g1-recent-buy50-original-asset-v1' and
                 m['feature_version'] == 'buy-count-last-day-age-distinct-buyers-v1' and
                 m['sequence_view'] == 'all-pre-cutoff-candidate-buys-timestamp-asset-id-tie-v1' and
                 m['alias_status'] == 'not_assigned', 'May input contract drift')
    base.require(len(set(eligible)) == len(eligible) >= 50 and len(warm) == len(set(warm)) and
                 len(users) == 200 and users == p.outcome_blind_sample(warm, n=200, seed=20261208) and
                 sample['seed'] == 20261208 and sample['users'] == users and sample['pilot'] == users[:20],
                 'May sample alignment')
    base.require(old_hash(warm) == m['g0_cohort_sha256'] == pins['cohort'] and
                 old_hash(eligible) == m['g0_universe_sha256'] == pins['universe'] and
                 p.digest(m) == bundle['manifest_sha256'] == pins['manifest'] and
                 p.digest(m['source_receipts']) == pins['source_receipts'] and
                 p.digest(bundle['records']) == m['records_sha256'], 'May manifest binding')
    base.require(receipt == dict(schema='native-input-reconstruction-attestation-v1', validator_revision=base.TEAM_REVISION,
                 bundle_sha256=pins['bundle'], manifest_sha256=pins['manifest'],
                 source_receipts_sha256=pins['source_receipts'], cohort_sha256=pins['cohort'],
                 universe_sha256=pins['universe'], selected_users_sha256=p.digest(users), valid=True),
                 'May reconstruction attestation mismatch')
    base.require(len(bundle['records']) == len(profiles) == 200, 'May route coverage')
    prompts, measured = {}, {}
    pool = set(eligible)
    for uid, record, profile in zip(users, bundle['records'], profiles):
        prompt = p.prepare_prompt(record)
        base.keys(profile, 'user_id prompt_sha256 rendered_token_ids_sha256 chat_template_sha256 input_tokens',
                  'profile schema')
        p.valid_sha(profile['rendered_token_ids_sha256'])
        base.require(uid == prompt.user_id == profile['user_id'] and set(prompt.canonical_assets) <= pool and
                     profile['prompt_sha256'] == prompt.prompt_sha256 and
                     profile['chat_template_sha256'] == json.loads(base.CONFIG_BYTES)['chat_template_sha256'] and
                     type(profile['input_tokens']) is int and 1 <= profile['input_tokens'] <= 8192,
                     'May prompt/profile binding')
        prompts[uid], measured[uid] = prompt, profile
    trust = base.InputTrust(pins['bundle'], pins['manifest'], pins['source_receipts'], pins['cohort'],
                            pins['universe'], tuple(users), pins['reconstruction'], pins['profiles'])
    return MayContext(trust, (bundle, measured, prompts))
