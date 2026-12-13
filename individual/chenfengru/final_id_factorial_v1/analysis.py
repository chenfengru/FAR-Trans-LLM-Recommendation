"""Label-free analysis of raw Stage 1 responses in original-asset space."""
from collections import Counter
from dataclasses import dataclass
from random import Random
from statistics import mean
from typing import Mapping

from .design import CONDITIONS, ORDER, Route

EDGES = ('I0/I1', 'I2/I3', 'I0/I2', 'I1/I3', 'I0/I3')
DRAWS = 10_000
SEED = 20261209


@dataclass(frozen=True)
class Attempt:
    status: str
    raw: str | None = None
    eos: bool | None = None
    finish_reason: str | None = None


def accept(route: Route, attempt: Attempt):
    """Report raw validity and EOS independently before applying acceptance."""
    if attempt.status not in {'completed', 'operational_failure', 'not_started'}:
        raise ValueError('unknown attempt status')
    if attempt.status == 'not_started' and any(
        field is not None for field in (attempt.raw, attempt.eos, attempt.finish_reason)
    ):
        raise ValueError('not-started route has execution evidence')
    if attempt.eos is not None and type(attempt.eos) is not bool:
        raise ValueError('EOS evidence must be boolean or null')
    native_complete = None
    if attempt.eos is not None:
        native_complete = attempt.eos and attempt.finish_reason == 'stop'
    raw_valid, ranking = None, None
    if attempt.raw is not None or attempt.status == 'completed':
        try:
            ranking = route.condition.project(attempt.raw)
            raw_valid = True
        except ValueError:
            raw_valid = False
    if attempt.status != 'completed':
        disposition = attempt.status
    elif raw_valid is not True:
        disposition = 'invalid_raw'
    elif native_complete is not True:
        disposition = 'incomplete_eos'
    else:
        disposition = 'accepted'
    return raw_valid, native_complete, disposition, ranking if disposition == 'accepted' else None


def _mean(values):
    return mean(values) if values else None


def _pair(left, right):
    left_ranks = {a: i for i, a in enumerate(left)}
    right_ranks = {a: i for i, a in enumerate(right)}
    common = left_ranks.keys() & right_ranks.keys()
    return dict(overlap_at_10=len(common)/10, dissimilarity=(10-len(common))/10,
                exact_order=left == right,
                common_rank_movement=_mean([abs(left_ranks[a]-right_ranks[a]) for a in common]))


def _edge(pairs):
    results = [_pair(x[3], y[3]) for x, y in pairs if x[3] is not None and y[3] is not None]
    transitions = Counter(f'{x[2]}->{y[2]}' for x, y in pairs)
    return dict(planned=len(pairs), both_valid=len(results),
                rank_movement_defined=sum(r['common_rank_movement'] is not None for r in results),
                transitions=dict(sorted(transitions.items())),
                **{key: _mean([r[key] for r in results if r[key] is not None])
                   for key in ('overlap_at_10', 'dissimilarity', 'exact_order', 'common_rank_movement')})


def _percentile(samples, fraction):
    ordered = sorted(samples)
    index = (len(ordered) - 1) * fraction
    lo = int(index)
    hi = min(lo + 1, len(ordered) - 1)
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (index - lo)


def _bootstrap(rows):
    names = ('id_sensitivity', 'position_sensitivity', 'paired_difference')
    if not rows:
        return {name: dict(mean=None, ci95=None) for name in names}
    rng = Random(SEED)
    values = [[] for _ in names]
    for _ in range(DRAWS):
        indices = [rng.randrange(len(rows)) for _ in rows]
        for j, samples in enumerate(values):
            samples.append(sum(rows[i][j] for i in indices) / len(indices))
    return {name: dict(mean=mean(row[j] for row in rows),
                       ci95=[_percentile(values[j], .025), _percentile(values[j], .975)])
            for j, name in enumerate(names)}


def analyze(routes: tuple[Route, ...], attempts: Mapping[str, Attempt]):
    """Require explicit status for every route, including any unstarted suffix."""
    expected = []
    for index in range(50):
        rotation = index % len(ORDER)
        expected.extend((index, name, False) for name in ORDER[rotation:] + ORDER[:rotation])
        if index < 10:
            expected.append((index, 'I0', True))
    ids = {route.route_id for route in routes}
    if ([(r.user_index, r.condition.name, r.repeat) for r in routes] != expected
            or len(ids) != 210 or ids != set(attempts)):
        raise ValueError('require exact ordered Stage 1 schedule and complete route accounting')
    grouped = {i: {} for i in range(50)}
    observations = {name: [] for name in (*CONDITIONS, 'I0-repeat')}
    for route in routes:
        attempt = attempts[route.route_id]
        checked = accept(route, attempt)
        name = 'I0-repeat' if route.repeat else route.condition.name
        if route.repeat and route.condition != grouped[route.user_index]['original_I0']:
            raise ValueError('I0 repeat differs from original condition')
        if not route.repeat and name == 'I0':
            grouped[route.user_index]['original_I0'] = route.condition
        grouped[route.user_index][name] = checked
        observations[name].append((route, attempt, checked))

    primary = []
    for quartet in grouped.values():
        ranks = {arm: quartet[arm][3] for arm in CONDITIONS}
        if all(ranking is not None for ranking in ranks.values()):
            d = lambda a, b: _pair(ranks[a], ranks[b])['dissimilarity']
            s_id = (d('I0', 'I1') + d('I2', 'I3')) / 2
            s_pos = (d('I0', 'I2') + d('I1', 'I3')) / 2
            primary.append((s_id, s_pos, s_id - s_pos))

    def arm_summary(rows):
        statuses = Counter(checked[2] for _, _, checked in rows)
        started = len(rows) - statuses['not_started']
        positions = []
        for route, _, (_, _, _, ranking) in rows:
            if ranking is not None:
                index = {asset: i for i, asset in enumerate(route.condition.display, 1)}
                positions.extend(index[asset] for asset in ranking)
        accepted = statuses['accepted']
        return dict(planned=len(rows), started=started, accepted=accepted,
                    accepted_per_planned=accepted/len(rows),
                    accepted_per_started=accepted/started if started else None,
                    raw_validity={k: sum(c[0] is v for _, _, c in rows)
                                  for k, v in [('valid', True), ('invalid', False), ('unknown', None)]},
                    native_completion={k: sum(c[1] is v for _, _, c in rows)
                                       for k, v in [('complete', True), ('incomplete', False), ('unknown', None)]},
                    dispositions=dict(sorted(statuses.items())), selected_rows=len(positions),
                    mean_selected_row_position=_mean(positions))

    return dict(schema='g2-stage1-label-free-summary-v1', planned_routes=len(routes),
                complete_accepted_quartets=len(primary),
                bootstrap=dict(draws=DRAWS, seed=SEED, unit='complete accepted user quartet'),
                primary=_bootstrap(primary), uniform_row_position_reference=25.5,
                arms={name: arm_summary(rows) for name, rows in observations.items()},
                edges={edge: _edge([(q[a], q[b]) for q in grouped.values()])
                       for edge in EDGES for a, b in [edge.split('/')]},
                repeatability=_edge([(q['I0'], q['I0-repeat']) for q in grouped.values()
                                     if 'I0-repeat' in q]))
