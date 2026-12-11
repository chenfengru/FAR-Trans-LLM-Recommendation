"""Independent input-only artifact checks; no prompt adaptation, model or truth."""
from collections import Counter
from datetime import datetime
import hashlib
import json
from pathlib import Path
import zipfile

R = Path(__file__).resolve().parent
H = lambda raw: hashlib.sha256(raw).hexdigest()
C = lambda value: (json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def record_check(record, cutoff='2021-09-01'):
    p = record['payload']
    assert set(p) == {'user_id','ordered_candidates','features','candidate_buy_sequence'}
    pool, rows, events = p['ordered_candidates'], p['features'], p['candidate_buy_sequence']
    assert len(pool) == len(set(pool)) == len(rows) == 50
    assert [row['asset_id'] for row in rows] == pool
    assert record['reference_only'] == {'restricted_latest_buy_top10': pool[:10]}
    for key, value in [('sha256', p), ('ordered_pool_sha256', pool), ('features_sha256', rows), ('sequence_sha256', events)]:
        assert record[key] == H(C(value))
    counts, last, keys = Counter(), {}, []
    for event in events:
        assert set(event) == {'asset_id','timestamp'} and event['asset_id'] in pool
        t = datetime.fromisoformat(event['timestamp'])
        assert t.tzinfo is None and t.date().isoformat() < cutoff
        a = event['asset_id']; counts[a] += 1
        last[a] = max(last.get(a,''), t.date().isoformat())
        keys.append((t,a))
    assert keys == sorted(keys)
    for a, row in zip(pool, rows):
        assert set(row) == {'asset_id','historical_buy_count','latest_buy_day','buy_age_days','distinct_buyers'}
        assert type(row['historical_buy_count']) is int and row['historical_buy_count'] == counts[a]
        assert row['latest_buy_day'] == last.get(a)
        age = (datetime.fromisoformat(cutoff)-datetime.fromisoformat(last[a])).days if a in last else None
        assert row['buy_age_days'] == age and (age is None or age >= 1)
        assert type(row['distinct_buyers']) is int and row['distinct_buyers'] >= (1 if counts[a] else 0)
    return True


def main():
    receipt = json.loads((R/'SHAREABLE-RECEIPT.json').read_bytes())
    raw = (R/receipt['archive']).read_bytes()
    assert H(raw) == receipt['archive_sha256']
    with zipfile.ZipFile(R/receipt['archive']) as z:
        assert z.testzip() is None
        assert set(z.namelist()) == {'inputs.json','users.txt','INPUT-RECEIPT.json','HANDOFF.txt','INVENTORY.json'}
        invraw = z.read('INVENTORY.json')
        assert H(invraw) == receipt['inventory_sha256']
        for name,pin in json.loads(invraw).items():
            value = z.read(name)
            assert {'bytes':len(value),'sha256':H(value)} == pin
        inputraw = z.read('inputs.json'); bundle = json.loads(inputraw)
        assert H(inputraw) == receipt['input_sha256']
        users = z.read('users.txt').decode('utf-8-sig').splitlines()
    m = bundle['manifest']
    assert 'full_warm_users' not in m
    assert m['selected_users'] == users and len(users) == len(set(users)) == 433
    assert H(C(m)) == bundle['manifest_sha256'] == receipt['manifest_sha256']
    assert H(C(bundle['records'])) == m['records_sha256']
    assert [r['payload']['user_id'] for r in bundle['records']] == users
    assert len(m['eligible_assets']) == len(set(m['eligible_assets'])) == 785
    for record in bundle['records']:
        record_check(record)
        assert set(record['payload']['ordered_candidates']) <= set(m['eligible_assets'])
    # Invented-only boundary probe: valid history, then resealed future event must fail.
    pool = [f'invented-{i}' for i in range(50)]
    def invented(event_day):
        events = [{'asset_id':pool[0],'timestamp':event_day+'T00:00:00'}]
        rows = [dict(asset_id=a, historical_buy_count=int(i==0), latest_buy_day='2021-08-31' if i==0 else None,
                     buy_age_days=1 if i==0 else None,distinct_buyers=1) for i,a in enumerate(pool)]
        p = dict(user_id='invented-user',ordered_candidates=pool,features=rows,candidate_buy_sequence=events)
        return dict(payload=p,reference_only={'restricted_latest_buy_top10':pool[:10]},
                    sha256=H(C(p)),ordered_pool_sha256=H(C(pool)),features_sha256=H(C(rows)),sequence_sha256=H(C(events)))
    assert record_check(invented('2021-08-31'))
    try:
        record_check(invented('2021-09-01'))
    except AssertionError:
        pass
    else:
        raise AssertionError('future boundary not rejected')
    result = dict(status='PASS',users=433,feature_rows=21650,full_sequence_count_day_age_checks=433,
                  archive_inventory_and_record_seals=True,synthetic_boundary_probes=2,
                  new_adapter_or_tokenizer_acceptance=False,model_calls=0,scoring_calls=0,
                  audit_source_sha256=H(Path(__file__).read_bytes()),archive_sha256=H(raw))
    with (R/'INDEPENDENT-AUDIT.json').open('xb') as f:f.write(C(result))
    print(json.dumps(result,sort_keys=True))


if __name__ == '__main__':
    main()
