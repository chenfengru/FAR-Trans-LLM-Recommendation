"""Prepare private historical inputs only; never import a model or evaluator."""
import hashlib
import json
from pathlib import Path
import sys
import zipfile

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT))
from individual.xiayuqi.cpu_track_a import input_bridge as b

OUT = Path(__file__).resolve().parent
CPU = ROOT / 'outputs/official433-frozen-cpu-20261211/run'
PACKAGE = ROOT / 'outputs/final-official433-intake-20261211/FAR_Trans_GSB_FKN_Final_433_v2'
H = lambda path: hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    with path.open('xb') as f:
        f.write(b.canonical(value))


def verify_inventory(directory, inventory):
    for name, pin in inventory.items():
        p = directory / name
        assert p.is_file() and not p.is_symlink()
        assert {'bytes': p.stat().st_size, 'sha256': H(p)} == pin


def main():
    assert H(PACKAGE/'protocol.json') == '6bd2b7ef52c4e213f82537c73247e8d920ffcaa8430bff7153015ec23ea764a9'
    assert H(PACKAGE/'users.txt') == 'eaf915bb84a1c9753164745544a62c3e555fbf45f992a9d002f6b4e84a8a000a'
    assert H(CPU/'INPUT-INVENTORY.json') == 'a970cfabb483e0b80731139e925f8bfaf0f03461deec2ec6b421fef386f26b3c'
    assert H(CPU/'rankings.full50.jsonl') == 'cb3fb208997d181def4c771466b4267660e50337128de165fdf5a213ef01f4e4'
    assert H(b.__file__) == 'bc7b0de4f2f8ce02516c35055029656be70b0227ed8067b0598d376c4dcb5b04'
    verify_inventory(CPU, json.loads((CPU/'INPUT-INVENTORY.json').read_bytes()))
    protocol = json.loads((PACKAGE/'protocol.json').read_bytes())
    users = (PACKAGE/'users.txt').read_text(encoding='utf-8-sig').splitlines()
    assert len(users) == len(set(users)) == 433
    paths = {n: ROOT/'data/final-official-lf-20261128'/n for n in protocol['source_sha256']}
    data, receipts = b.read_sources(paths, cutoff='2021-09-01', expected_sha256=protocol['source_sha256'])
    original = b.build_bundle(data, receipts, cutoff='2021-09-01', selected_users=users)
    b.validate_bundle(original, data, receipts, cutoff='2021-09-01', selected_users=users,
                      expected_manifest_sha256=original['manifest_sha256'])
    cpu = json.loads((CPU/'inputs.json').read_bytes())['records']
    full50 = [json.loads(line) for line in (CPU/'rankings.full50.jsonl').read_bytes().splitlines()]
    assert len(cpu) == len(full50) == 433
    for uid, record, c, ranking in zip(users, original['records'], cpu, full50):
        p = record['payload']
        assert uid == p['user_id'] == c['user_id'] == ranking['user_id']
        assert p['ordered_candidates'] == c['ordered_candidates']
        assert len(set(ranking['ranking'])) == 50 and set(ranking['ranking']) == set(p['ordered_candidates'])
        assert record['reference_only']['restricted_latest_buy_top10'] == p['ordered_candidates'][:10]
        for row in p['features']:
            assert row['latest_buy_day'] is None or row['latest_buy_day'] < '2021-09-01'
        assert all(e['timestamp'][:10] < '2021-09-01' for e in p['candidate_buy_sequence'])
    # Do not transmit the unrelated full historical warm population. Keep only its digest/count.
    m = original['manifest']
    manifest = {k: v for k, v in m.items() if k != 'full_warm_users'}
    manifest.update(schema='official433-history-inputs-v1',
                    full_warm_user_count=len(m['full_warm_users']),
                    selection_status='exact_official_users_file_order_no_sampling',
                    official_protocol_sha256=H(PACKAGE/'protocol.json'),
                    official_users_sha256=H(PACKAGE/'users.txt'))
    bundle = {'manifest': manifest, 'manifest_sha256': b.sha(b.canonical(manifest)),
              'records': original['records']}
    assert len(manifest['eligible_assets']) == 785 and manifest['selected_users'] == users
    dest = OUT/'input-only'
    dest.mkdir(exist_ok=False)
    write(dest/'inputs.json', bundle)
    (dest/'users.txt').write_bytes((PACKAGE/'users.txt').read_bytes())
    receipt = dict(schema='official433-input-only-receipt-v1', users=433, eligible_assets=785,
                   candidates_per_user=50, feature_rows=21650, cutoff='2021-09-01',
                   input_sha256=H(dest/'inputs.json'), manifest_sha256=bundle['manifest_sha256'],
                   users_sha256=H(dest/'users.txt'), cpu_input_inventory_sha256=H(CPU/'INPUT-INVENTORY.json'),
                   ordered_pools_sha256=b.sha(b.canonical([r['payload']['ordered_candidates'] for r in bundle['records']])),
                   bridge_source_sha256=H(b.__file__), preparation_source_sha256=H(__file__),
                   same_exact_cpu_user_order_and_pools=True, historical_reconstruction_passed=True,
                   full_sequence_feature_consistency_deferred_to_new_adapter=True,
                   actual_prompt_tokenizer_checks_performed=False, aliases_assigned=False,
                   truth_parsed=False, model_calls=0, scoring_calls=0, training_calls=0,
                   contains_cpu_rankings=False, contains_cpu_features=False,
                   unrelated_warm_user_ids_removed=True, transferred=False)
    write(dest/'INPUT-RECEIPT.json', receipt)
    (dest/'HANDOFF.txt').write_text(
        'Private official433 historical input staging, not a July adapter input or execution permit. '
        'New versioned adapter required; never bypass July guards. Exact official roster, no sampling. '
        'Record structure and historical feature/sequence arithmetic unchanged. reference_only is '
        'historical Latest Buy and MUST NOT enter messages. Prompt must exclude original IDs, '
        'CPU ranks/scores and truth. No unrelated historical user roster, CPU features/rankings/model, '
        'future labels or evaluation outputs. Full candidate-only Buy sequence is retained; reviewed '
        'adapter uses last20 with unchanged independent alias/display seeds. '
        'FAR-Trans: Javier Sanz-Cruzado, Nikolaos Droukas, Richard McCreadie (2024); '
        'DOI10.5525/gla.researchdata.1658; CC BY4.0; National Bank of Greece.\n', encoding='utf-8')
    inventory = {p.name: {'bytes': p.stat().st_size, 'sha256': H(p)} for p in sorted(dest.iterdir())}
    write(dest/'INVENTORY.json', inventory)
    archive = OUT/'final-official433-history-input-only-20261211-v1.zip'
    with zipfile.ZipFile(archive, 'x', zipfile.ZIP_DEFLATED) as z:
        for p in sorted(dest.iterdir()):
            info = zipfile.ZipInfo(p.name, date_time=(2026, 12, 11, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, p.read_bytes())
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None and len(z.namelist()) == 5
        assert set(z.namelist()) == set(inventory) | {'INVENTORY.json'}
        for name in z.namelist():
            assert z.read(name) == (dest/name).read_bytes()
    # Separate local fusion artifact: never put this directory in the input archive.
    fusion = OUT/'cpu-fusion-private'
    fusion.mkdir(exist_ok=False)
    (fusion/'rankings.full50.jsonl').write_bytes((CPU/'rankings.full50.jsonl').read_bytes())
    write(fusion/'BINDING.json', dict(schema='official433-cpu-fusion-binding-v1', users=433,
        full50_sha256=H(fusion/'rankings.full50.jsonl'), input_inventory_sha256=H(CPU/'INPUT-INVENTORY.json'),
        input_archive_sha256=H(archive), cpu_model_sha256='2d211d778b6da1d8209825a1e00d76156b79f9250e8f5a13027fbaeff9875d7e',
        same_users_pools=True, not_for_llm_prompt=True, transferred=False))
    summary = dict(receipt, archive=archive.name, archive_bytes=archive.stat().st_size,
                   archive_sha256=H(archive), inventory_sha256=H(dest/'INVENTORY.json'), members=5,
                   cpu_full50_sha256=H(fusion/'rankings.full50.jsonl'),
                   future_label_projection=False, new_adapter_acceptance=False,
                   private_channel_and_recipient_scope_pending=True)
    write(OUT/'SHAREABLE-RECEIPT.json', summary)
    print(json.dumps(summary, sort_keys=True))


if __name__ == '__main__':
    main()
