"""Proposed user-paired statistics; no data readers, inference or protocol freeze.

McNemar: two-sided doubled smaller Binomial(m, 1/2) tail, not mid-p.
Bootstrap: paired users, 10,000 resamples, seed 20261121, linear percentiles.
Defaults are proposals for review, chosen without real labels or outcomes.
"""
from fractions import Fraction
import math
import random

from hw3.evaluation.checks import require

BOOTSTRAP_SEED = 20261121
BOOTSTRAP_RESAMPLES = 10_000
TRANSITIONS = ("valid_valid", "valid_invalid", "invalid_valid", "invalid_invalid")
PLAN_VERSION = "hw3-paired-statistics-proposal-v1"


def bootstrap_parameters(seed, resamples):
    require(type(seed) is int and seed >= 0, "Bootstrap seed must be a nonnegative integer")
    require(type(resamples) is int and resamples >= 2, "Require at least two bootstrap resamples")


def exact_mcnemar(transitions):
    """Accept the full A0-row/A1-column validity table; retain all frozen users."""
    require(type(transitions) is dict and set(transitions) == set(TRANSITIONS), "Invalid validity table")
    require(all(type(v) is int and v >= 0 for v in transitions.values()), "Invalid transition count")
    table = {key: transitions[key] for key in TRANSITIONS}
    n = sum(table.values())
    b, c = table["valid_invalid"], table["invalid_valid"]
    m = b + c
    result = {"method": "two_sided_exact_mcnemar_doubled_binomial_tail", "users": n,
              "validity_transitions_a0_to_a1": table,
              "a0_valid_a1_invalid": b, "a0_invalid_a1_valid": c, "discordant_pairs": m,
              "invalidity_rate_a0": (c + table["invalid_invalid"]) / n if n else None,
              "invalidity_rate_a1": (b + table["invalid_invalid"]) / n if n else None,
              "invalidity_difference_a1_minus_a0": (b - c) / n if n else None,
              "two_sided_p_value": None, "p_value_exact_fraction": None,
              "status": "defined" if n else "undefined_empty_cohort"}
    if not n:
        return result
    # Integer binomial recurrence avoids approximation/overflow in tail summation.
    term, tail = 1, 1
    for k in range(1, min(b, c) + 1):
        term = term * (m - k + 1) // k
        tail += term
    p = min(Fraction(1, 1), Fraction(2 * tail, 1 << m))
    result["two_sided_p_value"] = float(p)  # m=0, n>0 gives p=1
    result["p_value_exact_fraction"] = str(p)
    return result


def linear_percentile(sorted_values, probability):
    """Type-7/linear quantile: index (B-1)q, interpolate adjoining order stats."""
    require(bool(sorted_values), "Cannot take a percentile of an empty sample")
    require(type(probability) in (int, float) and math.isfinite(probability) and 0 <= probability <= 1,
            "Invalid percentile probability")
    h = (len(sorted_values) - 1) * probability
    lo, hi = math.floor(h), math.ceil(h)
    if sorted_values[lo] == sorted_values[hi]:
        return sorted_values[lo]
    weight = h - lo
    return (1 - weight) * sorted_values[lo] + weight * sorted_values[hi]


def paired_bootstrap(a0, a1, *, seed=BOOTSTRAP_SEED, resamples=BOOTSTRAP_RESAMPLES):
    """Resample n user pairs with replacement, never the two arms independently.

    Averaging a paired difference vector under shared sampled indices is exactly
    the paired-bootstrap construction. Scores must already include any fallback.
    Returns undefined means/interval for n=0, not fabricated zero or NaN.
    """
    bootstrap_parameters(seed, resamples)
    require(type(a0) is list and type(a1) is list and len(a0) == len(a1), "Unpaired score lists")
    require(all(type(v) in (int, float) and math.isfinite(v) and 0 <= v <= 1 for v in a0 + a1),
            "Invalid nDCG value")
    differences = [right - left for left, right in zip(a0, a1)]
    n = len(differences)
    result = {"method": "paired_user_percentile_bootstrap", "users": n,
              "difference_direction": "A1-A0", "confidence_level": 0.95,
              "quantile_method": "linear_index_(B-1)*q", "seed": seed,
              "rng": "random.Random(seed).randrange(n)", "resamples_requested": resamples,
              "resamples_performed": 0, "mean_difference": None, "ci95_percentile": None,
              "degenerate_interval": None, "status": "undefined_empty_population" if not n else "defined"}
    if not n:
        return result
    rng = random.Random(seed)  # local generator; never change global RNG state
    means = [math.fsum(differences[rng.randrange(n)] for _ in range(n)) / n for _ in range(resamples)]
    means.sort()  # sorts bootstrap statistics only, never candidates, users or outputs
    lower, upper = (linear_percentile(means, q) for q in (0.025, 0.975))
    result.update(mean_difference=math.fsum(differences) / n, ci95_percentile=[lower, upper],
                  degenerate_interval=lower == upper, resamples_performed=resamples)
    return result
