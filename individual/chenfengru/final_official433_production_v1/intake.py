"""Read and authenticate exactly the Official433 input-only archive."""
import io
import zipfile

from individual.chenfengru.final_executor_v1.storage import read
from individual.chenfengru.final_llm_v1.prompt_contract import digest, valid_id
from individual.chenfengru.final_native_v1.native import keys, require, sha, strict_json
from .prompt import CUTOFF, prepare_prompt

ARCHIVE = 'final-official433-history-input-only-20261211-v1.zip'
ARCHIVE_BYTES = 516448
PINS = dict(
    archive='2fd2cfd8e9c367ca07619e35ad1d7b0f2653b45f466c1dc99e5bf4a6119852c6',
    inventory='5260db4a72459f1ac22dbcea07269a06e785c07278350e279a93dc1e35b0c2d3',
    manifest='17e1307b34efb71276bbaca821499e76ed5a41891a37fd5447a7aea4634cf483',
    inputs='8e3fb2ee050a5e970fde3b7f63c94cb28269142b8815b34bf9701d688e0a3f4f',
    users='eaf915bb84a1c9753164745544a62c3e555fbf45f992a9d002f6b4e84a8a000a',
    protocol='6bd2b7ef52c4e213f82537c73247e8d920ffcaa8430bff7153015ec23ea764a9',
)
MEMBERS = {'inputs.json','users.txt','INPUT-RECEIPT.json','HANDOFF.txt'}
BRIDGE = 'bc7b0de4f2f8ce02516c35055029656be70b0227ed8067b0598d376c4dcb5b04'
CPU_POOLS = 'c7e4265052d2dfc52d086aef3ecc0ebecc9f78b19573fc89c949c94ac488c1f7'


def archive_members(raw):
    require(len(raw)==ARCHIVE_BYTES and sha(raw)==PINS['archive'],'Official433 archive byte pin mismatch')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=z.namelist()
        require(len(names)==5 and set(names)==MEMBERS|{'INVENTORY.json'},'Official433 member allowlist mismatch')
        files={name:z.read(name) for name in names}
    inventory=files.pop('INVENTORY.json')
    require(sha(inventory)==PINS['inventory'] and strict_json(inventory)==
            {name:dict(bytes=len(data),sha256=sha(data)) for name,data in files.items()},
            'Official433 inventory mismatch')
    return files


def validate(files):
    require(set(files)==MEMBERS and sha(files['inputs.json'])==PINS['inputs'] and
            sha(files['users.txt'])==PINS['users'],'Official433 input byte binding mismatch')
    users=files['users.txt'].decode('utf-8-sig').splitlines()
    require(len(users)==len(set(users))==433,'Official433 distinct roster required')
    for uid in users:
        valid_id(uid)
    bundle=strict_json(files['inputs.json'])
    keys(bundle,'manifest manifest_sha256 records','Official433 bundle fields')
    manifest=bundle['manifest']
    keys(manifest,'alias_status candidate_rule cutoff eligible_assets feature_version full_warm_user_count g0_cohort_sha256 g0_universe_sha256 implementation_sha256 official_protocol_sha256 official_users_sha256 records_sha256 schema selected_users selection_status sequence_view source_receipts status','Official433 manifest fields')
    require(digest(manifest)==bundle['manifest_sha256']==PINS['manifest'] and
            digest(bundle['records'])==manifest['records_sha256'],'Official433 manifest or record seal mismatch')
    require(manifest['schema']=='official433-history-inputs-v1' and manifest['cutoff']==CUTOFF
            and manifest['selected_users']==users
            and manifest['selection_status']=='exact_official_users_file_order_no_sampling'
            and manifest['official_protocol_sha256']==PINS['protocol'] and manifest['official_users_sha256']==PINS['users']
            and manifest['implementation_sha256']==BRIDGE and manifest['alias_status']=='not_assigned'
            and manifest['status']=='proposal_not_prompt_ready'
            and manifest['candidate_rule']=='g0-g1-recent-buy50-original-asset-v1'
            and manifest['feature_version']=='buy-count-last-day-age-distinct-buyers-v1'
            and manifest['sequence_view']=='all-pre-cutoff-candidate-buys-timestamp-asset-id-tie-v1',
            'Official433 roster or historical contract mismatch')
    eligible=manifest['eligible_assets']
    require(len(eligible)==len(set(eligible))==785 and len(bundle['records'])==433,'Official433 coverage mismatch')
    assets={valid_id(a) for a in eligible}
    receipt=strict_json(files['INPUT-RECEIPT.json'])
    require(all(receipt.get(k)==v for k,v in dict(schema='official433-input-only-receipt-v1',
            users=433,eligible_assets=785,candidates_per_user=50,feature_rows=21650,cutoff=CUTOFF,
            input_sha256=PINS['inputs'],manifest_sha256=PINS['manifest'],users_sha256=PINS['users'],
            bridge_source_sha256=BRIDGE,ordered_pools_sha256=CPU_POOLS).items()) and
            all(receipt.get(k) is False for k in ('contains_cpu_rankings','contains_cpu_features','truth_parsed')),
            'Official433 handoff receipt mismatch')
    prompts=[]
    for uid,record in zip(users,bundle['records']):
        prepared=prepare_prompt(record)
        require(prepared.user_id==uid and set(prepared.canonical_assets)<=assets,'Official433 record roster/pool mismatch')
        prompts.append(prepared)
    require(digest([p.canonical_assets for p in prompts])==CPU_POOLS,'official CPU ordered pools binding mismatch')
    return prompts


def load(path):
    require(path.name==ARCHIVE,'Official433 archive filename mismatch')
    return validate(archive_members(read(path)))
