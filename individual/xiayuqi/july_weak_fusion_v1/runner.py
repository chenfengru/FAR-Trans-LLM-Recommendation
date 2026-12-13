"""One-use future execution entrypoint. No real execution approval exists yet."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sys
import time

from . import core, supervisor

PROTOCOL = 'd876c542cdc93a332000b6ef1fa5fe223dd81ea688e70ab01f7e12d5c22332a9'
CACHE_REVIEW = 'd8285ada6b30e838bbdb485b62380abb8b675b0680d8312e5e90586a5f55be3c'
IMPLEMENTATION_ONLY = 'https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/55#issuecomment-7652752991'
PINS = {
    'cpu_inventory': '065c723bc1bbba04da6865affc92e79897a600f1470af8f94ef128a40a3a3746',
    'cpu_full50': '02a93adb22277b2b90284ad31fcbbd37059ca66f1ab1c746de19782d6c68f0f6',
    'sample': 'c45e4971bf0e9ef936a0fb0f02e2a878640028084ebc49ea7062d71cb7e3eb82',
    'bridge': 'a6fe34f2b361d664b7a6f08f78c88ef3859a7ec16b0f8ede08ea03f5c4478ef1',
    'truth': '053ff54db4cd4c96ac720c84587c2f383701cf19c4aabf0a1e52c60139865383',
    'cache': '412dbf8f572a97904fd83013b876ddff563bfdbd76e4b45b9c5ba04e521a542c',
    'cpu_scores': 'd36d9ce6ea713bfe39af67f9b4d32d226e27cf5cd9451a29425b8cc6198f273e',
    'native_inventory': 'ea97f740296d82e90bcca292ce166bdd917ec8b6bdce4be826d1a53c85b2b97d',
    'native_outcomes': '4ea934edfdba4651ae5036d144b2a8744cd5b393ff061bcdef9eac7a15b950a8',
    'native_acceptance': '4befed8de3db0976ebf07846711e2ef0187d99aa98bc2c5df1c03e5f021c84a0',
    'historical_summary': '777d215bea881209a543cef07ddd2f2b31323338b62d7ebe3a869050384ad0db',
    'cpu_protocol': '6bb5b47e515a05d46bac860d76768585244b05003718b9531f1a5fce1b0ba65b',
}
sha = lambda raw: hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True,
                       separators=(',', ':'), allow_nan=False)+'\n').encode()


def strict_json(raw):
    def pairs(items):
        value = {}
        for key, item in items:
            core.require(key not in value, 'duplicate JSON key')
            value[key] = item
        return value
    return json.loads(raw, object_pairs_hook=pairs,
        parse_constant=lambda value: (_ for _ in ()).throw(ValueError('nonfinite JSON')))


def source_pin():
    root = Path(__file__).parent
    return sha(canonical({p.name: sha(p.read_bytes()) for p in sorted(root.glob('*.py'))}))


def atomic(path, value):
    raw = canonical(value); temporary = path.with_suffix(path.suffix+'.tmp')
    with temporary.open('xb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    os.replace(temporary, path)


def pinned(path, pin):
    core.require(path.is_file() and not path.is_symlink(), 'unsafe/missing input')
    raw = path.read_bytes(); core.require(sha(raw) == pin, 'input byte pin mismatch')
    return raw


def authorize(raw, external_pin, scope):
    core.require(sha(raw) == external_pin, 'external permit pin mismatch')
    value = strict_json(raw)
    core.require(set(value) == {'schema', 'scope', 'owner_reference', 'review_reference',
                               'execution_reference', 'input_access_reference'}, 'permit fields')
    core.require(value['schema'] == 'july-weak-fusion-one-use-v1' and value['scope'] == scope, 'permit scope mismatch')
    core.require(set(scope) == {'source_sha256', 'protocol_sha256', 'input_inventory_sha256',
                               'cache_review_sha256', 'output'}, 'scope fields')
    core.require(scope['source_sha256'] == source_pin() and scope['protocol_sha256'] == PROTOCOL
                 and scope['cache_review_sha256'] == CACHE_REVIEW, 'frozen source/protocol/cache review mismatch')
    for key in ('owner_reference', 'review_reference', 'execution_reference', 'input_access_reference'):
        core.require(type(value[key]) is str and re.fullmatch(
            r'https://github\.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/\d+#(?:issuecomment|pullrequestreview)-\d+', value[key]), 'actual authenticated reference required')
    core.require(value['execution_reference'] != IMPLEMENTATION_ONLY and
                 value['execution_reference'] != value['review_reference'], 'distinct execution authorization required')
    core.require(re.fullmatch('[0-9a-f]{64}', scope['input_inventory_sha256']) is not None, 'inventory pin required')
    return value


def read_data(inventory_raw):
    inventory = strict_json(inventory_raw)
    core.require(set(inventory) == {'schema', 'files'} and inventory['schema'] == 'july-weak-input-bindings-v1'
                 and set(inventory['files']) == set(PINS), 'input inventory fields')
    files = {}
    for name, binding in inventory['files'].items():
        core.require(set(binding) == {'path', 'bytes', 'sha256'} and binding['sha256'] == PINS[name], 'fixed input provenance mismatch')
        raw = pinned(Path(binding['path']), PINS[name]); core.require(len(raw) == binding['bytes'], 'input size mismatch')
        files[name] = raw
    # No truth decode until every input and external pin has passed.
    get = lambda name: strict_json(files[name])
    users = get('sample')['users']; bridge = get('bridge')
    outcomes = get('native_outcomes'); cache = get('cache'); history = get('historical_summary')
    core.require(users == bridge['manifest']['selected_users'] == cache['users'] == [r['user_id'] for r in outcomes], 'saved roster/order mismatch')
    core.require(bridge['manifest']['cutoff'] == '2021-07-01' and get('native_acceptance')['status'] == 'PASS', 'date/native acceptance mismatch')
    records = {r['user_id']: r for line in files['cpu_full50'].splitlines()
               if (r := strict_json(line))['user_id'] in set(users)}
    cpu, llm = {}, {}
    for u, record, out in zip(users, bridge['records'], outcomes):
        pool = record['payload']['ordered_candidates']; row = records[u]['full_rankings']
        core.require(pool == row['restricted_latest_buy'] and set(row['lightgbm']) == set(pool) and sha(canonical(pool)) == out['pool_sha256']
                     and out['accepted'] is True, 'same pool/acceptance required')
        core.require(cache['rankings'][u]['lightgbm'] == row['lightgbm'][:10]
                     and cache['rankings'][u]['constrained'] == out['ranking'], 'cache ranking mismatch')
        cpu[u], llm[u] = row['lightgbm'], out['ranking']
    for name in ('lightgbm', 'protected_H3'):
        values = cache['scores'][name]
        core.require(len(values) == 200 and all(type(v) in (float, int) and math.isfinite(v) and 0 <= v <= 1 for v in values), 'cached score validity')
        core.require(abs(sum(values)/200-history['metrics'][name]['mean']) <= 1e-12, 'cache aggregate mismatch')
    core.require(sum(cache['rankings'][u]['protected_H3'] != cpu[u][:10] for u in users) == history['H3_order_changed_vs_CPU']
                 and sum(set(cache['rankings'][u]['protected_H3']) != set(cpu[u][:10]) for u in users) == history['H3_membership_changed_vs_CPU'], 'cache ranking aggregate mismatch')
    truth = get('truth')
    return dict(users=users, eligible=bridge['manifest']['eligible_assets'], cpu=cpu, llm=llm,
                truth={u: truth[u] for u in users}, cached={'CPU': cache['scores']['lightgbm'], 'H3': cache['scores']['protected_H3']})


def validate_protocol(raw):
    core.require(sha(raw) == PROTOCOL, 'protocol hash mismatch')
    cells = strict_json(raw)['cells']
    core.require(tuple((v['id'], v['K'], v['alpha']['numerator'], v['alpha']['denominator']) for v in cells) == core.CELLS, 'six-cell scope mismatch')


def validate_output(report, private, cpu=None, cached=None):
    core.require(set(private) == {'users', 'predictions', 'scores', 'paired_deltas', 'paired_directions'}, 'private output fields')
    core.require(len(report['cells']) == 6 and [r['cell'] for r in report['cells']] == [c[0] for c in core.CELLS]
                 and report['scoring_evaluations'] == 1200 and report['bootstrap_draws'] == 10000
                 and report['winner_selected'] is False and report['bootstrap_seed'] == 20261209
                 and report['simultaneous_intervals'] is False, 'output cell/count mismatch')
    core.require(len(private['users']) == len(set(private['users'])) == 200 and
                 set(private['predictions']) == set(private['scores']) == {c[0] for c in core.CELLS}, 'private output coverage')
    names = {c[0]+'/'+ref for c in core.CELLS for ref in ('CPU', 'H3')}
    core.require(set(private['paired_deltas']) == set(private['paired_directions']) == names, 'paired output coverage')
    for row, (name, k, n, d) in zip(report['cells'], core.CELLS):
        core.require(row['protected'] == k and row['alpha'] == f'{n}/{d}' and row['users'] == 200
                     and row['nonempty'] == 38 and row['empty'] == 162 and row['fallbacks'] == 0
                     and row['protected_prefix_valid'] == 200, 'output metadata mismatch')
        core.require(len(private['predictions'][name]) == len(private['scores'][name]) == 200, 'output user count')
        for order, score in zip(private['predictions'][name], private['scores'][name]):
            core.ranking(order, 10)
            core.require(type(score) in (int, float) and math.isfinite(score) and 0 <= score <= 1, 'output score')
        total = sum(private['scores'][name])
        core.require(abs(row['mean']-total/200) <= 1e-12 and
                     abs(row['nonempty_mean']-total/38) <= 1e-12, 'saved vector aggregate mismatch')
        if cached is not None:
            for ref in ('CPU', 'H3'):
                delta = [a-b for a,b in zip(private['scores'][name], cached[ref])]
                paired = row['paired'][ref]
                core.require(private['paired_deltas'][name+'/'+ref] == delta and
                    private['paired_directions'][name+'/'+ref] == ['positive' if v>1e-12 else 'negative' if v< -1e-12 else 'tie' for v in delta], 'private paired directions mismatch')
                core.require(abs(paired['mean']-sum(delta)/200) <= 1e-12 and
                    paired['positive'] == sum(v>1e-12 for v in delta) and
                    paired['negative'] == sum(v< -1e-12 for v in delta) and
                    paired['tie'] == sum(abs(v)<=1e-12 for v in delta), 'saved paired contrast mismatch')
        if cpu is not None:
            for uid, order in zip(private['users'], private['predictions'][name]):
                core.require(set(order) <= set(cpu[uid]) and order[:k] == cpu[uid][:k], 'saved output pool/prefix mismatch')
    canonical(report); canonical(private)  # Reject any nested nonfinite value.


def worker(request_path, request_pin):
    request = strict_json(pinned(request_path, request_pin)); output = Path(request['output'])
    core.require(request_path.resolve().parent == output.resolve() and (output/'OPERATOR.lock').is_file(), 'worker claim scope')
    core.require(type(request['parent_pid']) is int and request['parent_pid'] == os.getppid()
                 and (output/'OPERATOR.lock').read_text(encoding='ascii') == str(request['parent_pid']), 'worker parent/lock binding')
    scope = request['scope']; core.require(scope['output'] == str(output.resolve()), 'canonical output binding')
    authorize(pinned(output/'PERMIT.json', request['permit_sha256']), request['permit_sha256'], scope)
    with (output/'CLAIM.json').open('xb') as claim:
        claim.write(str(os.getpid()).encode()); claim.flush(); os.fsync(claim.fileno())
    validate_protocol(pinned(Path(request['protocol']), PROTOCOL))
    pinned(Path(request['cache_review']), CACHE_REVIEW)
    phase_name = 'integrity'; started = time.monotonic(); phase_start = started; timings = {}
    def checkpoint():
        now = time.monotonic()
        core.require(now-started <= 240 and now-phase_start <= supervisor.CAPS[phase_name], 'worker phase/total cap')
    def phase(name):
        nonlocal phase_name, phase_start
        checkpoint(); timings[phase_name] = time.monotonic()-phase_start
        core.require(list(supervisor.CAPS).index(name) == list(supervisor.CAPS).index(phase_name)+1, 'phase order')
        phase_name = name; phase_start = time.monotonic(); atomic(output/'PHASE.json', {'phase': name})
    try:
        atomic(output/'PHASE.json', {'phase': 'integrity'})
        data = read_data(pinned(Path(request['inventory']), scope['input_inventory_sha256']))
        report, private = core.calculate(data, phase=phase, checkpoint=checkpoint)
        validate_output(report, private, data['cpu'], data['cached'])
        atomic(output/'PRIVATE.json', private); atomic(output/'REPORT.json', report)
        checkpoint(); timings['serialization'] = time.monotonic()-phase_start
        atomic(output/'STAGES.json', timings)
    except BaseException as exc:
        atomic(output/'FAILURE.json', {'phase': phase_name, 'error': type(exc).__name__, 'retry': False})
        raise


def launch(args):
    output = args.output.resolve()
    scope = dict(source_sha256=args.source_sha256, protocol_sha256=PROTOCOL,
        input_inventory_sha256=args.inventory_sha256, cache_review_sha256=CACHE_REVIEW, output=str(output))
    # Authentication precedes input discovery, output creation or subprocess launch.
    permit_raw = pinned(args.permit, args.permit_sha256)
    authorize(permit_raw, args.permit_sha256, scope)
    core.require(not args.output.is_symlink() and sys.platform in ('win32', 'linux'), 'unsafe output/unsupported supervisor platform')
    output.mkdir(parents=False, exist_ok=False)
    try:
        (output/'OPERATOR.lock').write_text(str(os.getpid()), encoding='ascii')
        (output/'PERMIT.json').write_bytes(permit_raw)
        req = dict(output=str(output), parent_pid=os.getpid(), scope=scope, permit_sha256=args.permit_sha256,
            inventory=str(args.inventory.resolve()), protocol=str(args.protocol.resolve()), cache_review=str(args.cache_review.resolve()))
        atomic(output/'REQUEST.json', req)
        result = supervisor.monitor([sys.executable, '-B', '-m', 'individual.xiayuqi.july_weak_fusion_v1.runner', '_worker',
            '--request', str(output/'REQUEST.json'), '--request-sha256', sha(canonical(req))], output)
        core.require(result['termination_confirmed'] and result['exitcode'] == 0 and result['reason'] is None
                     and result['elapsed_seconds'] <= 240 and 0 < result['peak_rss_bytes'] <= 2**30, 'supervised run not acceptable')
        core.require((output/'CLAIM.json').read_bytes() == str(result['known_pid']).encode(), 'actual child PID claim mismatch')
        core.require(not (output/'FAILURE.json').exists(), 'worker failure')
        stages = strict_json((output/'STAGES.json').read_bytes())
        core.require(set(stages) == set(supervisor.CAPS) and all(type(v) in (int, float) and math.isfinite(v)
            and 0 <= v <= supervisor.CAPS[k] for k, v in stages.items()), 'saved phase caps')
        bindings = strict_json(pinned(args.inventory, args.inventory_sha256))['files']
        cpu_rows = pinned(Path(bindings['cpu_full50']['path']), PINS['cpu_full50'])
        cpu = {r['user_id']: r['full_rankings']['lightgbm'] for line in cpu_rows.splitlines() if (r := strict_json(line))}
        validate_output(strict_json((output/'REPORT.json').read_bytes()), strict_json((output/'PRIVATE.json').read_bytes()), cpu)
        (output/'OPERATOR.lock').unlink()
        inventory = {p.name: dict(bytes=p.stat().st_size, sha256=sha(p.read_bytes())) for p in output.iterdir() if p.is_file()}
        atomic(output/'INVENTORY.json', inventory)
        verify_saved(output, sha((output/'INVENTORY.json').read_bytes()))
        return {'status': 'complete', 'inventory_sha256': sha((output/'INVENTORY.json').read_bytes())}
    except BaseException as exc:
        try:
            atomic(output/'BLOCKED.json', {'error': type(exc).__name__, 'retry': False})
        except OSError:
            pass  # Filesystem failure may prevent a receipt; existing directory still prevents reuse.
        raise


def verify_saved(output, external_inventory_pin):
    """Saved-file evidence checks only: no fusion, scoring, truth or bootstrap."""
    core.require(not output.is_symlink() and not any((output/n).exists() for n in
        ('BLOCKED.json', 'FAILURE.json', 'OPERATOR.lock')), 'failed/incomplete run')
    inventory = strict_json(pinned(output/'INVENTORY.json', external_inventory_pin))
    expected = {'stdout', 'stderr', 'PHASE.json', 'SUPERVISION.json', 'PERMIT.json', 'CLAIM.json',
                'REQUEST.json', 'PRIVATE.json', 'REPORT.json', 'STAGES.json'}
    core.require(set(inventory) == expected and {p.name for p in output.iterdir()} == expected|{'INVENTORY.json'}, 'exact saved evidence coverage')
    for name, binding in inventory.items():
        core.require(set(binding) == {'bytes', 'sha256'}, 'inventory binding fields')
        raw = pinned(output/name, binding['sha256'])
        core.require(len(raw) == binding['bytes'], 'saved evidence size')
    request = strict_json((output/'REQUEST.json').read_bytes())
    core.require(request['output'] == request['scope']['output'] == str(output.resolve()), 'saved output scope')
    authorize((output/'PERMIT.json').read_bytes(), request['permit_sha256'], request['scope'])
    observed = strict_json((output/'SUPERVISION.json').read_bytes())
    core.require(observed['termination_confirmed'] is True and observed['reason'] is None
                 and type(observed['exitcode']) is int and observed['exitcode'] == 0
                 and type(observed['known_pid']) is int and observed['known_pid'] > 0
                 and type(observed['elapsed_seconds']) in (int,float) and math.isfinite(observed['elapsed_seconds'])
                 and 0 <= observed['elapsed_seconds'] <= 240 and type(observed['peak_rss_bytes']) is int
                 and 0 < observed['peak_rss_bytes'] <= 2**30, 'saved process outcome')
    core.require((output/'CLAIM.json').read_bytes() == str(observed['known_pid']).encode(), 'saved supervised PID/claim mismatch')
    stages = strict_json((output/'STAGES.json').read_bytes())
    core.require(set(stages) == set(supervisor.CAPS) and all(type(v) in (int,float) and math.isfinite(v)
        and 0 <= v <= supervisor.CAPS[k] for k,v in stages.items()), 'saved phase timings')
    bindings = strict_json(pinned(Path(request['inventory']), request['scope']['input_inventory_sha256']))['files']
    raw_cpu = pinned(Path(bindings['cpu_full50']['path']), PINS['cpu_full50'])
    cpu = {r['user_id']:r['full_rankings']['lightgbm'] for line in raw_cpu.splitlines() if (r:=strict_json(line))}
    private = strict_json((output/'PRIVATE.json').read_bytes())
    sample = strict_json(pinned(Path(bindings['sample']['path']), PINS['sample']))['users']
    core.require(private['users'] == sample, 'saved roster order')
    cache = strict_json(pinned(Path(bindings['cache']['path']), PINS['cache']))['scores']
    validate_output(strict_json((output/'REPORT.json').read_bytes()), private, cpu,
                    {'CPU':cache['lightgbm'], 'H3':cache['protected_H3']})
    return {'status': 'verified_saved_evidence', 'cells': 6, 'users': 200, 'scoring_calls': 0}


def main():
    parser = argparse.ArgumentParser(__doc__); subs = parser.add_subparsers(dest='operation', required=True)
    p = subs.add_parser('execute')
    for name in ('output', 'permit', 'inventory', 'protocol', 'cache-review'):
        p.add_argument('--'+name, type=Path, required=True)
    for name in ('permit-sha256', 'source-sha256', 'inventory-sha256'):
        p.add_argument('--'+name, required=True)
    w = subs.add_parser('_worker'); w.add_argument('--request', type=Path, required=True); w.add_argument('--request-sha256', required=True)
    v = subs.add_parser('verify'); v.add_argument('--output', type=Path, required=True); v.add_argument('--inventory-sha256', required=True)
    args = parser.parse_args()
    if args.operation == '_worker':
        worker(args.request, args.request_sha256)
    elif args.operation == 'execute':
        print(json.dumps(launch(args)))
    else:
        print(json.dumps(verify_saved(args.output, args.inventory_sha256)))


if __name__ == '__main__':
    main()
