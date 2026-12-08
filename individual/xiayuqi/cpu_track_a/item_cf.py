"""Binary co-purchase cosine; no labels, fitting search, or third-party imports.

Callers must supply an audited eligible universe and cleaned Buy-only events.
The core enforces dates, but does not replace official raw-data preprocessing.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import date
from itertools import combinations
from math import fsum, sqrt
from types import MappingProxyType
from typing import Iterable, Mapping
import hashlib
import json


def _identifier(value: str) -> str:
    if not isinstance(value, str) or not value or value != value.strip():
        raise ValueError("IDs must be nonempty strings without edge whitespace")
    return value


def _day(value: str) -> date:
    if not isinstance(value, str):
        raise ValueError("Date must be an ISO day")
    parsed = date.fromisoformat(value)
    if parsed.isoformat() != value:
        raise ValueError("Date must be exactly YYYY-MM-DD")
    return parsed


@dataclass(frozen=True)
class Purchase:
    user_id: str
    asset_id: str
    day: str


@dataclass(frozen=True)
class ScoredAsset:
    asset_id: str
    score: float
    distinct_buyers: int


@dataclass(frozen=True)
class ItemCF:
    cutoff: str
    eligible: frozenset[str]
    histories: Mapping[str, frozenset[str]]
    buyers: Mapping[str, int]
    similarities: Mapping[tuple[str, str], float]
    history_sha256: str

    def similarity(self, left: str, right: str) -> float:
        if left == right:
            return 0.0
        return self.similarities.get(tuple(sorted((left, right))), 0.0)

    def rank(self, user_id: str, candidates: Iterable[str], *,
             k: int = 10, expected_pool_size: int = 50) -> tuple[ScoredAsset, ...]:
        """Rank the supplied fixed pool; repeat purchases remain eligible.

        Ties: descending distinct buyers, then ascending original asset string.
        No rounding, pool-dependent normalization, pruning, or self-similarity.
        Candidate presentation order cannot change scores or tie order.
        """
        _identifier(user_id)
        pool = tuple(candidates)
        if (type(k) is not int or type(expected_pool_size) is not int
                or not 1 <= k <= expected_pool_size or len(pool) != expected_pool_size):
            raise ValueError("Invalid k or pool size")
        for asset in pool:
            _identifier(asset)
        if len(set(pool)) != len(pool) or not set(pool) <= self.eligible:
            raise ValueError("Pool must contain distinct eligible original assets")
        history = sorted(self.histories.get(user_id, ()))
        rows = [ScoredAsset(asset, fsum(self.similarity(asset, old) for old in history),
                            self.buyers.get(asset, 0)) for asset in pool]
        return tuple(sorted(rows, key=lambda row:
                            (-row.score, -row.distinct_buyers, row.asset_id))[:k])


def fit(purchases: Iterable[Purchase], eligible_assets: Iterable[str], *,
        cutoff: str) -> ItemCF:
    """Build one immutable binary model from ALL authorized historical users.

    Repeated purchases count once per user/asset. All events must be strictly
    pre-cutoff, including ineligible-asset events (checked before exclusion).
    Future rows raise an error instead of being silently available to fitting.
    """
    boundary = _day(cutoff)
    assets = tuple(eligible_assets)
    for asset in assets:
        _identifier(asset)
    if not assets or len(assets) != len(set(assets)):
        raise ValueError("Eligible universe must be nonempty and unique")
    eligible = frozenset(assets)
    histories: dict[str, set[str]] = {}
    for event in purchases:
        if not isinstance(event, Purchase):
            raise ValueError("Only canonical Purchase records are accepted")
        user, asset = _identifier(event.user_id), _identifier(event.asset_id)
        if _day(event.day) >= boundary:
            raise ValueError("Purchase at or after cutoff")
        if asset in eligible:
            histories.setdefault(user, set()).add(asset)
    buyers: Counter[str] = Counter()
    pairs: Counter[tuple[str, str]] = Counter()
    sealed_histories = {}
    for user in sorted(histories):
        history = sorted(histories[user])
        sealed_histories[user] = frozenset(history)
        buyers.update(history)
        pairs.update(combinations(history, 2))
    similarities = {pair: count / sqrt(buyers[pair[0]] * buyers[pair[1]])
                    for pair, count in sorted(pairs.items())}
    canonical = {"cutoff": cutoff, "eligible": sorted(eligible),
                 "binary_histories": [[user, sorted(history)]
                                      for user, history in sealed_histories.items()]}
    digest = hashlib.sha256(json.dumps(canonical, ensure_ascii=True,
                            separators=(",", ":"), sort_keys=True).encode()).hexdigest()
    return ItemCF(cutoff, eligible, MappingProxyType(sealed_histories),
                  MappingProxyType(dict(buyers)), MappingProxyType(similarities), digest)
