"""Authenticated July200 input-only delivery and token profile validation."""
from dataclasses import dataclass
import io
import json
from pathlib import Path
import subprocess
import zipfile

from individual.chenfengru.final_native_v1 import native as base
from individual.chenfengru.final_executor_v1.storage import read
from individual.chenfengru.final_llm_v1 import prompt_contract as p
from . import prompt

BASE = '0f0fbf8884613998ce1418cfa11a615b20c0fa45'
CPU = '99942231d5da07a41f2915e059e9730e1ed40a5f'
ZIP_NAME = 'final-july200-input-only-20261208-v1.zip'
DELIVERY = {
    'archive': '71df10bcb267ba614708c9ca1b08d5b206fa0ac579d8165e7917285caeadecfa',
    'inventory': 'bf2609becdbe45e17d687c8dc83de7cf24a3855919edf15f5083064b6a134b53',
    'manifest': 'b2dd5345947296885d6b1db1c6ceaab4928d38ef5e31a70c1553bc65adcdfb14',
    'bundle': 'a6fe34f2b361d664b7a6f08f78c88ef3859a7ec16b0f8ede08ea03f5c4478ef1',
    'receipt': '81c7a422be52e1ef8611bffca6284540377b30270f5097b8a6dbcbaaaa4a5dad',
    'sample': 'c45e4971bf0e9ef936a0fb0f02e2a878640028084ebc49ea7062d71cb7e3eb82',
    'cohort': 'e8542f220a0150340c75873353cb1f3b242bfe40198d41892097c7b46d549ef6',
    'universe': '1984c7bfac93aad76c4606d1c8b2719b832921a118718114640180af6cee1be9',
}
FILES = {'inputs.json':'bundle', 'INPUT-RECEIPT.json':'receipt', 'sample.json':'sample'}
MEMBERS = set(FILES) | {'HANDOFF.txt'}
POPULATION = (10604, 774)


def source_digest():
    directory = Path(__file__).resolve().parent
    repo = directory.parents[2]
    diff = subprocess.check_output(['git', 'diff', '--name-only', BASE, '--',
                                    '.', f':(exclude){directory.relative_to(repo)}'], cwd=repo)
    base.require(not diff, 'historical source drift')
    return p.digest({f.name: base.sha(read(f)) for f in directory.glob('*.py')})


def authorization(raw, expected_sha, phase, root, source_sha, pilot_pin=None):
    base.require(base.sha(raw) == expected_sha, 'external authorization byte pin mismatch')
    permit = base.strict_json(raw)
    base.keys(permit, 'schema phase run_directory source_sha256 delivery config_sha256 profiles_sha256 owner_reference review_reference input_access_reference pilot_inventory_sha256 pilot_acceptance_sha256',
              'July authorization schema')
    base.require(permit['schema'] == 'july-production-authorization-v1' and
                 permit['phase'] == phase and permit['run_directory'] == str(root.resolve()) and
                 permit['source_sha256'] == source_sha and permit['delivery'] == DELIVERY and
                 permit['config_sha256'] == base.CONFIG_SHA256 and
                 permit['pilot_inventory_sha256'] == pilot_pin, 'July authorization scope mismatch')
    p.valid_sha(permit['profiles_sha256'])
    for key in ('owner_reference', 'review_reference', 'input_access_reference'):
        base.require(type(permit[key]) is str and permit[key].strip(), 'authenticated reference required')
    if phase == 'pilot':
        base.require(permit['pilot_acceptance_sha256'] is None, 'pilot has no prior acceptance')
    else:
        p.valid_sha(permit['pilot_acceptance_sha256'])
    return permit


def load_delivery(directory):
    archive = read(directory / ZIP_NAME)
    base.require(base.sha(archive) == DELIVERY['archive'], 'July archive drift')
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        names = z.namelist()
        base.require(len(names) == 5 and set(names) == MEMBERS | {'INVENTORY.json'}, 'delivery allowlist')
        raw = z.read('INVENTORY.json')
        base.require(base.sha(raw) == DELIVERY['inventory'] and raw == read(directory/'input-inventory.json'),
                     'delivery inventory drift')
        inv = base.strict_json(raw)
        base.require(set(inv) == MEMBERS, 'inventory member drift')
        files = {}
        for member in sorted(MEMBERS):
            content = z.read(member)
            base.require(inv[member] == dict(bytes=len(content), sha256=base.sha(content)),
                         'delivery member mismatch')
            if member in FILES:
                files[member] = content
    return files


@dataclass(frozen=True)
class JulyContext:
    trust: base.InputTrust
    materials: tuple


def validate_delivery(files):
    base.require(set(files) == set(FILES), 'July input allowlist')
    for name, key in FILES.items():
        base.require(base.sha(files[name]) == DELIVERY[key], 'July input byte seal mismatch')
    bundle = base.strict_json(files['inputs.json'])
    receipt = base.strict_json(files['INPUT-RECEIPT.json'])
    sample = base.strict_json(files['sample.json'])
    base.keys(bundle,'manifest manifest_sha256 records','July bundle schema')
    base.keys(sample,'cutoff label_access_before_sample seed users','July sample schema')
    base.keys(receipt,'candidates_per_user contains_evaluation_truth contains_learned_cpu_rankings cutoff eligible_assets evaluation_window_not_for_inference feature_rows historical_latest_buy_reference inputs_raw_sha256 manifest_sha256 model_calls_authorized sample_raw_sha256 schema selection source_receipts users','July receipt schema')
    m = bundle['manifest']
    base.keys(m,'alias_status candidate_rule cutoff eligible_assets feature_version full_warm_users g0_cohort_sha256 g0_universe_sha256 implementation_sha256 records_sha256 schema selected_users selection_status sequence_view source_receipts status','July manifest schema')
    warm, eligible, users = m['full_warm_users'], m['eligible_assets'], m['selected_users']
    historical_hash = lambda x: base.sha(json.dumps(x, sort_keys=True, separators=(',', ':')).encode())
    base.require(m['schema']==p.SOURCE_SCHEMA and m['cutoff']==prompt.CUTOFF and
                 m['implementation_sha256']==base.SOURCE_PINS['input_bridge.py'] and
                 m['candidate_rule']=='g0-g1-recent-buy50-original-asset-v1' and
                 m['feature_version']=='buy-count-last-day-age-distinct-buyers-v1' and
                 m['sequence_view']=='all-pre-cutoff-candidate-buys-timestamp-asset-id-tie-v1' and
                 m['selection_status']=='external_subset_requires_frozen_selection_rule' and
                 m['status']=='proposal_not_prompt_ready' and m['alias_status']=='not_assigned',
                 'July manifest contract drift')
    base.require(len(warm)==len(set(warm))==POPULATION[0] and
                 len(eligible)==len(set(eligible))==POPULATION[1], 'July cohort or universe count mismatch')
    for asset in eligible:
        p.valid_id(asset)
    base.require(historical_hash(warm)==m['g0_cohort_sha256']==DELIVERY['cohort'] and
                 historical_hash(eligible)==m['g0_universe_sha256']==DELIVERY['universe'],
                 'July cohort or universe pin mismatch')
    base.require(users==sample['users']==p.outcome_blind_sample(warm,n=200,seed=20261208)
                 and sample['seed']==20261208 and sample['cutoff']==prompt.CUTOFF
                 and sample['label_access_before_sample'] is False, 'July frozen sample mismatch')
    base.require(p.digest(m)==bundle['manifest_sha256']==DELIVERY['manifest'] and
                 p.digest(bundle['records'])==m['records_sha256'], 'July manifest or record seal mismatch')
    base.require(receipt['schema']=='july200-original-input-handoff-v1' and
                 receipt['contains_evaluation_truth'] is False and receipt['contains_learned_cpu_rankings'] is False and
                 receipt['model_calls_authorized'] is False and receipt['cutoff']==prompt.CUTOFF and
                 receipt['inputs_raw_sha256']==DELIVERY['bundle'] and receipt['manifest_sha256']==DELIVERY['manifest'] and
                 receipt['sample_raw_sha256']==DELIVERY['sample'] and receipt['source_receipts']==m['source_receipts'] and
                 (receipt['users'],receipt['eligible_assets'],receipt['candidates_per_user'],receipt['feature_rows'])
                 ==(200,POPULATION[1],50,10000), 'July source receipt mismatch')
    base.require(len(bundle['records'])==200, 'July record coverage')
    prompts = {}
    assets = set(eligible)
    for uid, record in zip(users, bundle['records']):
        prepared = prompt.prepare_prompt(record)
        base.require(prepared.user_id==uid and set(prepared.canonical_assets)<=assets, 'July record alignment')
        prompts[uid] = prepared
    return bundle, prompts


def accept_files(files, profile_pin):
    p.valid_sha(profile_pin)
    base.require(set(files)==set(FILES)|{'profiles.json'}, 'July context allowlist')
    raw = files['profiles.json']
    base.require(base.sha(raw)==profile_pin, 'July profile byte seal mismatch')
    bundle, prompts = validate_delivery({name:files[name] for name in FILES})
    envelope = base.strict_json(raw)
    base.keys(envelope,'schema delivery config_sha256 adapter_source_sha256 config profiles','July profile envelope')
    base.require(envelope['schema']=='july200-token-profiles-v1' and envelope['delivery']==DELIVERY and
                 envelope['adapter_source_sha256']==source_digest() and
                 envelope['config_sha256']==base.CONFIG_SHA256 and p.canonical(envelope['config'])==base.CONFIG_BYTES,
                 'July profile provenance mismatch')
    measured = {}
    profiles = envelope['profiles']
    template = json.loads(base.CONFIG_BYTES)['chat_template_sha256']
    base.require(len(profiles)==200, 'July profile coverage')
    for (uid, prepared), profile in zip(prompts.items(), profiles):
        base.keys(profile,'user_id prompt_sha256 rendered_token_ids_sha256 chat_template_sha256 input_tokens','profile schema')
        p.valid_sha(profile['rendered_token_ids_sha256'])
        base.require(uid==profile['user_id'] and profile['prompt_sha256']==prepared.prompt_sha256 and
                     profile['chat_template_sha256']==template and type(profile['input_tokens']) is int
                     and 1<=profile['input_tokens']<=8192, 'July prompt/profile binding')
        measured[uid]=profile
    trust=base.InputTrust(DELIVERY['bundle'],DELIVERY['manifest'],p.digest(bundle['manifest']['source_receipts']),
                          DELIVERY['cohort'],DELIVERY['universe'],tuple(prompts),DELIVERY['receipt'],profile_pin)
    return JulyContext(trust,(bundle,measured,prompts))
