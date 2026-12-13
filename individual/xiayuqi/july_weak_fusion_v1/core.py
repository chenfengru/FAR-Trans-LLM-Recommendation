"""Exact-rational weak fusion and paired metrics, no file/model access."""
from fractions import Fraction
from math import isfinite, log2
import random
import time

CELLS = (("K3_A1_10", 3, 1, 10), ("K3_A1_4", 3, 1, 4),
         ("K5_A1_4", 5, 1, 4), ("K5_A1_2", 5, 1, 2),
         ("K7_A1_4", 7, 1, 4), ("K7_A1_2", 7, 1, 2))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def ranking(values, size):
    require(type(values) is list and len(values) == size and
            all(type(a) is str and a and a == a.strip() for a in values) and
            len(set(values)) == size, "invalid complete ranking")


def fuse_weak(cpu, llm, *, protected, alpha):
    ranking(cpu, 50); ranking(llm, 10)
    require(set(llm) <= set(cpu), "LLM outside pool")
    require(type(protected) is int and 0 <= protected <= 10, "invalid protected prefix")
    require(type(alpha) is Fraction and alpha >= 0, "alpha must be nonnegative exact Fraction")
    cr = {a: i for i, a in enumerate(cpu, 1)}
    lr = {a: i for i, a in enumerate(llm, 1)}
    def key(a):
        score = Fraction(1, 10+cr[a])
        if a in lr:
            score += alpha * Fraction(1, 10+lr[a])
        return -score, cr[a], a
    return cpu[:protected] + sorted(cpu[protected:], key=key)[:10-protected]


def ndcg10(order, truth):
    if not truth:
        return 0.0
    return sum(1/log2(i+2) for i, a in enumerate(order) if a in truth) / sum(
        1/log2(i+2) for i in range(min(10, len(truth))))


def percentile(values, p):
    values = sorted(values); x = (len(values)-1)*p; lo = int(x)
    return values[lo] + (values[min(lo+1, len(values)-1)]-values[lo])*(x-lo)


def shared_intervals(deltas, *, checkpoint=lambda: None):
    require(len(deltas) == 12 and all(len(v) == 200 for v in deltas.values()), "12 paired200 contrasts required")
    rng = random.Random(20261209)
    draws = {name: [] for name in deltas}
    for iteration in range(10000):
        indices = [rng.randrange(200) for _ in range(200)]
        for name, vector in deltas.items():
            draws[name].append(sum(vector[i] for i in indices)/200)
        if iteration % 25 == 0:
            checkpoint()
    return {name: [percentile(v, .025), percentile(v, .975)] for name, v in draws.items()}


def validate_data(data):
    require(set(data) == {"users", "eligible", "cpu", "llm", "truth", "cached"}, "normalized data fields")
    users = data["users"]; assets = data["eligible"]
    require(type(users) is list and len(users) == len(set(users)) == 200 and
            all(type(u) is str and u and u == u.strip() for u in users), "exact200 users required")
    require(type(assets) is list and len(assets) == len(set(assets)) == 774, "774 eligible assets required")
    require(all(type(a) is str and a and a == a.strip() for a in assets), "eligible IDs")
    for name in ("cpu", "llm", "truth"):
        require(type(data[name]) is dict and set(data[name]) == set(users), "cohort coverage mismatch")
    require(set(data['cached']) == {'CPU', 'H3'}, "cached references only")
    for values in data['cached'].values():
        require(type(values) is list and len(values) == 200 and
                all(type(v) in (float, int) and isfinite(v) and 0 <= v <= 1 for v in values), "invalid cached scores")
    for u in users:
        cpu, llm, truth = data['cpu'][u], data['llm'][u], data['truth'][u]
        ranking(cpu, 50); ranking(llm, 10)
        require(set(cpu) <= set(assets) and set(llm) <= set(cpu), "pool mismatch")
        require(type(truth) is list and len(truth) == len(set(truth)) and set(truth) <= set(assets), "full eligible truth required")
    require(sum(bool(data['truth'][u]) for u in users) == 38, "38 nonempty truth users required")


def calculate(data, *, phase, checkpoint):
    """Only called by the separately authorized worker or invented tests."""
    validate_data(data)
    users = data['users']; nonempty = [i for i, u in enumerate(users) if data['truth'][u]]
    phase('scoring')
    scores, predictions, report, deltas = {}, {}, [], {}
    for name, k, numerator, denominator in CELLS:
        cell_start = time.monotonic()
        vector, orders, changes = [], [], []
        for u in users:
            cpu, llm = data['cpu'][u], data['llm'][u]
            order = fuse_weak(cpu, llm, protected=k, alpha=Fraction(numerator, denominator))
            require(order[:k] == cpu[:k] and len(set(order)) == 10 and set(order) <= set(cpu), "output invariant")
            vector.append(ndcg10(order, set(data['truth'][u])))
            orders.append(order)
            changes.append((order != cpu[:10], set(order) != set(cpu[:10]),
                            len(set(order)-set(cpu[:10])), len(set(order)&set(cpu[:10]))))
            checkpoint()
        scores[name], predictions[name] = vector, orders
        contrasts = {}
        for ref in ('CPU', 'H3'):
            delta = [a-b for a, b in zip(vector, data['cached'][ref])]
            deltas[name+'/'+ref] = delta
            contrasts[ref] = dict(mean=sum(delta)/200,
                positive=sum(v > 1e-12 for v in delta), negative=sum(v < -1e-12 for v in delta),
                tie=sum(abs(v) <= 1e-12 for v in delta), provenance='primary exploratory authenticated CPU cache' if ref == 'CPU' else 'secondary exploratory limited historical H3 cache provenance')
        report.append(dict(cell=name, protected=k, alpha=f'{numerator}/{denominator}',
            users=200, nonempty=38, empty=162, mean=sum(vector)/200,
            nonempty_mean=sum(vector[i] for i in nonempty)/38, paired=contrasts,
            changed_order=sum(c[0] for c in changes), changed_membership=sum(c[1] for c in changes),
            new_members=sum(c[2] for c in changes), mean_CPU_overlap=sum(c[3] for c in changes)/200,
            protected_prefix_valid=200, fallbacks=0))
        report[-1]['fusion_validation_scoring_seconds'] = time.monotonic()-cell_start
    phase('bootstrap')
    intervals = shared_intervals(deltas, checkpoint=checkpoint)
    for row in report:
        for ref in ('CPU', 'H3'):
            row['paired'][ref]['ci95'] = intervals[row['cell']+'/'+ref]
    phase('serialization')
    return dict(cells=report, scoring_evaluations=1200, bootstrap_draws=10000,
                bootstrap_seed=20261209, simultaneous_intervals=False, winner_selected=False), dict(
                    users=users, predictions=predictions, scores=scores, paired_deltas=deltas,
                    paired_directions={name: ['positive' if v > 1e-12 else 'negative' if v < -1e-12 else 'tie'
                                              for v in vector] for name, vector in deltas.items()})
