"""Authenticated May50 intake. Only the two pinned input-only archives are read."""
from decimal import Decimal
import io
import zipfile

from individual.chenfengru.final_native_v1.native import keys, require, sha, strict_json
from individual.chenfengru.final_executor_v1.storage import read
from individual.chenfengru.final_llm_v1.prompt_contract import digest
from .design import Case, FEATURES

MAY50 = 'may50-three-feature-input-only-20261209-v1.zip'
MAY200 = 'final-may-200-input-only-20261208-v1.zip'
PINS = {
    'archive': '53926a9755bdda62f2affdbccd57c2b2ecae43b0d02650521a518de15b2324e6',
    'INVENTORY.json': 'c5a49610f6b082678b0f5bead80ec532863ab4e8acd8829b58323f9130d50145',
    'inputs.json': '9a97d0fef444acfe0871fa45aeb516928c06a74184723471f0c512d61921a48d',
    'SCHEMA.json': 'd63cff38153be639328f133e1cdb43e194beb4321f46b531400a8dd6c9b86103',
    'PROVENANCE.json': 'b4239646e27153e8b5c3375eaa0a25cfd1b71e595efaff92b0394984d25ef208',
    'HANDOFF.txt': '8135b3796cc6d831227905c843460907ca81e89b86ae385795d676c7e5e9726d',
    'manifest': 'b8a93511ba69a4beb9e88bdb624a964e7573418cdd58dc858d3673c9e3b7504d',
    'source_bundle': '5c1b28172f42a0822de92696baa0d8dcc33dde9b32e32d75001ab4fb56007c46',
    'source_archive': '6774aefb88db6a259c00f179e931b024c28d5164dab1901f45018a5b2d82ca25',
    'source_manifest': '4d8dd3d48cabc66d9ac3b2100a1f96fd57f1eaa184373594c5e8be9ae428ff89',
}
MEMBERS = {'inputs.json', 'SCHEMA.json', 'PROVENANCE.json', 'HANDOFF.txt'}


def archive_members(raw, pins):
    require(len(raw) == 18041 and sha(raw) == pins['archive'], 'May50 archive size/hash mismatch')
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        names = archive.namelist()
        require(len(names) == 5 and set(names) == MEMBERS | {'INVENTORY.json'}, 'May50 archive allowlist')
        files = {name: archive.read(name) for name in names}  # Read verifies member CRC.
    require(all(sha(raw) == pins[name] for name, raw in files.items()), 'May50 external member pin mismatch')
    expected = {name: dict(bytes=len(files[name]), sha256=sha(files[name])) for name in MEMBERS}
    require(strict_json(files['INVENTORY.json']) == expected, 'May50 inventory mismatch')
    return files


def _source(raw, pins):
    require(sha(raw) == pins['source_archive'], 'May200 archive mismatch')
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        require(archive.namelist().count('inputs.json') == 1, 'May200 inputs member ambiguity')
        original = archive.read('inputs.json')
    require(sha(original) == pins['source_bundle'], 'May200 source bundle mismatch')
    return strict_json(original)


def validate(files, original, pins):
    bundle = strict_json(files['inputs.json'])
    keys(bundle, 'manifest manifest_sha256 records', 'May50 bundle schema')
    manifest, records = bundle['manifest'], bundle['records']
    keys(manifest, 'candidates cutoff feature_names model_calls_authorized ordered_pools_sha256 provenance raw_source_sha256 records_sha256 rows schema selected_users_sha256 source_bundle_raw_sha256 source_manifest_sha256 source_selection source_sha256 users', 'May50 manifest fields')
    require(digest(manifest) == bundle['manifest_sha256'] == pins['manifest'] and
            digest(records) == manifest['records_sha256'], 'May50 manifest or record seal mismatch')
    require(manifest['schema'] == 'may50-three-feature-input-v1' and manifest['cutoff'] == '2021-05-01'
            and manifest['feature_names'] == list(FEATURES) and manifest['model_calls_authorized'] is False
            and (manifest['users'], manifest['candidates'], manifest['rows']) == (50, 50, 2500)
            and manifest['source_bundle_raw_sha256'] == pins['source_bundle']
            and manifest['source_manifest_sha256'] == pins['source_manifest']
            and manifest['provenance'] == 'new deterministic historical reconstruction; not recovered original archived feature bytes',
            'May50 scope mismatch')
    source = original['manifest']
    require(digest(source) == original['manifest_sha256'] == pins['source_manifest'] and
            digest(original['records']) == source['records_sha256'] and source['cutoff'] == manifest['cutoff']
            and len(source['selected_users']) == len(set(source['selected_users'])) == len(original['records']) == 200,
            'May200 source manifest mismatch')
    provenance = strict_json(files['PROVENANCE.json'])
    require(provenance['source_receipts'] == source['source_receipts'] and
            manifest['raw_source_sha256'] == {n: r['sha256'] for n,r in source['source_receipts'].items()}
            and provenance['labels_read'] is False and provenance['llm_calls'] == provenance['scoring_calls'] == provenance['new_fits'] == 0,
            'May50 source receipt mismatch')
    schema = strict_json(files['SCHEMA.json'])
    keys(schema, 'prior_asset_buys category_affinity normalized_popularity precision excluded', 'May50 feature schema')
    require(schema['precision'] == 'exact ratio rounded six decimals half-even', 'May50 precision mismatch')
    users = [r['user_id'] for r in records]
    require(len(users) == 50 and users == source['selected_users'][:50] and
            digest(users) == manifest['selected_users_sha256'], 'May50 frozen cohort order mismatch')
    require(digest([r['ordered_candidates'] for r in records]) == manifest['ordered_pools_sha256'],
            'May50 ordered pools seal mismatch')
    cases = []
    for record, parent in zip(records, original['records']):
        keys(record,'feature_rows feature_rows_sha256 ordered_candidates ordered_pool_sha256 source_record_sha256 user_id',
             'May50 record fields')
        payload = parent['payload']
        pool = record['ordered_candidates']
        rows = record['feature_rows']
        require(record['user_id'] == payload['user_id'] and digest(payload) == parent['sha256'] == record['source_record_sha256']
                and pool == payload['ordered_candidates'] and len(pool) == len(set(pool)) == 50
                and digest(pool) == record['ordered_pool_sha256'] == parent['ordered_pool_sha256']
                and digest(rows) == record['feature_rows_sha256'] and len(rows) == len(payload['features']) == 50
                and digest(payload['features']) == parent['features_sha256'], 'May50 parent/pool/row binding mismatch')
        maximum = max(f['distinct_buyers'] for f in payload['features'])
        features = {}
        for asset, row, prior in zip(pool, rows, payload['features']):
            keys(row,'candidate_id ' + ' '.join(FEATURES),'May50 row schema')
            require(row['candidate_id'] == prior['asset_id'] == asset and type(row['prior_asset_buys']) is int
                    and row['prior_asset_buys'] >= 0 and row['prior_asset_buys'] == prior['historical_buy_count'],
                    'May50 row alignment or buy count mismatch')
            for name in FEATURES[1:]:
                val = row[name]
                require(type(val) in (int,float) and 0 <= val <= 1, 'May50 ratio out of range')
                number = Decimal(str(val))
                require(number == round(number,6), 'May50 ratio exceeds six decimals')
            expected = round(Decimal(prior['distinct_buyers'])/maximum,6) if maximum else Decimal(0)
            require(Decimal(str(row['normalized_popularity'])) == expected, 'May50 popularity mismatch')
            features[asset] = {k: row[k] for k in FEATURES}
        cases.append(Case(record['user_id'],tuple(pool),features))
    return cases


def load(may50_dir, may200_dir):
    files = archive_members(read(may50_dir/MAY50), PINS)
    return validate(files, _source(read(may200_dir/MAY200), PINS), PINS)
