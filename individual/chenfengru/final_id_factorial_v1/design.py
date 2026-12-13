"""Frozen G2 feature-only prompt, independent treatments and Stage 1 schedule."""
from dataclasses import dataclass
import math
from typing import Mapping, Sequence

from hw2.inference.output_validation import parse_ranking
from individual.chenfengru.final_llm_v1 import prompt_contract as v1

SCHEMA = 'g2-feature-only-factorial-v1'
FEATURES = ('prior_asset_buys', 'category_affinity', 'normalized_popularity')
CONDITIONS = {'I0': (0, 0), 'I1': (1, 0), 'I2': (0, 1), 'I3': (1, 1)}
ORDER = ('I0', 'I1', 'I3', 'I2')
SYSTEM = (
    'Rank exactly ten distinct candidates by expected relevance to a future Buy event. '
    'Use only the three supplied features. Candidate aliases and row order convey no '
    'ranking preference. Return only a complete JSON array of ten unique supplied '
    'alias strings, in ranked order.'
)


@dataclass(frozen=True)
class Case:
    user_id: str
    canonical_assets: tuple[str, ...]
    features: Mapping[str, Mapping[str, int | float]]


@dataclass(frozen=True)
class Condition:
    name: str
    display: tuple[str, ...]
    alias_to_asset: tuple[tuple[str, str], ...]
    user_message: str

    def messages(self):
        return [{'role': 'system', 'content': SYSTEM}, {'role': 'user', 'content': self.user_message}]

    @property
    def prompt_sha256(self):
        return v1.digest(self.messages())

    def project(self, raw):
        inverse = dict(self.alias_to_asset)
        return tuple(inverse[alias] for alias in parse_ranking(raw, inverse))


def conditions(case: Case) -> dict[str, Condition]:
    """Build four arms from one validated immutable feature snapshot."""
    uid = v1.valid_id(case.user_id)
    assets = tuple(v1.valid_id(asset) for asset in case.canonical_assets)
    if len(assets) != 50 or len(set(assets)) != 50 or set(case.features) != set(assets):
        raise ValueError('require exactly 50 unique aligned candidate rows')
    rows = {}
    for asset in assets:
        values = case.features[asset]
        if set(values) != set(FEATURES):
            raise ValueError('require the exact three Control features')
        count = values['prior_asset_buys']
        if type(count) is not int or count < 0:
            raise ValueError('prior_asset_buys must be a nonnegative integer')
        for field in FEATURES[1:]:
            value = values[field]
            if type(value) not in (int, float) or not 0 <= value <= 1 or not math.isfinite(value):
                raise ValueError('require finite Control ratios between zero and one')
        rows[asset] = {field: values[field] for field in FEATURES}

    def baseline(domain, seed):
        return tuple(sorted(assets, key=lambda a: v1._order_key(domain, uid, a, seed)))

    def alternate(domain, seed):
        return tuple(sorted(assets, key=lambda a: (v1.digest([SCHEMA, domain, seed, uid, a]), a)))

    alias_orders = (baseline('independent-alias', 20261207), alternate('alternate-alias', 20261210))
    displays = (baseline('independent-display', 20261206), alternate('alternate-display', 20261211))
    if alias_orders[0] == alias_orders[1] or displays[0] == displays[1]:
        raise ValueError('alternate permutation equals baseline')
    bindings = [{asset: f'C{i:02d}' for i, asset in enumerate(order, 1)} for order in alias_orders]
    result = {}
    for name, (m, pos) in CONDITIONS.items():
        binding, display = bindings[m], displays[pos]
        inverse = tuple(sorted((alias, asset) for asset, alias in binding.items()))
        payload = {'candidate_rows': [
            {'alias': binding[asset], **rows[asset]} for asset in display
        ]}
        result[name] = Condition(name, display, inverse, v1.canonical(payload).decode().rstrip('\n'))
    return result


@dataclass(frozen=True)
class Route:
    user_index: int
    condition: Condition
    repeat: bool = False

    @property
    def route_id(self):
        suffix = '-repeat' if self.repeat else ''
        return f'{self.user_index:02d}-{self.condition.name}{suffix}'


def schedule(cases: Sequence[Case]) -> tuple[Route, ...]:
    """Freeze the supplied first 50 users in their existing cohort order."""
    if len(cases) != 50 or len({case.user_id for case in cases}) != 50:
        raise ValueError('require exactly 50 distinct users in frozen order')
    result = []
    for index, case in enumerate(cases):
        prepared = conditions(case)
        rotation = index % len(ORDER)
        for name in ORDER[rotation:] + ORDER[:rotation]:
            result.append(Route(index, prepared[name]))
        if index < 10:
            result.append(Route(index, prepared['I0'], repeat=True))
    return tuple(result)
