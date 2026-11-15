# Paired comparison

Differences are Qwen+Fallback minus Control on identical users and truth.

| Population | Mean difference | Wins / ties / losses | Paired bootstrap 95% interval |
|---|---:|---:|---:|
| Primary, all 100 | −0.010703326533028934 | 1 / 97 / 2 | [−0.028927892607143724, 0.001211942005371281] |
| Secondary, nonempty 11 | −0.09730296848208121 | 1 / 8 / 2 | [−0.2455693097158501, 0.011017654594284372] |

The scheme was declared before evaluation labels: CPython 3.10.11 `random.Random(1702)`, 10,000 ordinary paired user bootstrap replicates, sampling with replacement. The primary replicate draws 100 complete user pairs, including empty-truth users. Means use `math.fsum`; percentile endpoints use linear interpolation at q × 9,999. The secondary procedure resets seed 1702 and draws 11 pairs from the nonempty subset. Ties use absolute difference ≤ 1e-12. This is not a stratified primary bootstrap.

The point estimate favors Control. Both intervals include zero; neither improvement nor equivalence is established. Only 11 users have nonempty truth and only three have nonzero paired differences. Resampling 10,000 times does not create additional independent experiments. A single cohort, model revision and generation configuration limit generalization.

As an additional validity-conditioned diagnostic, the 77 valid-output users have Qwen mean 0.0024794917685575933 and Control mean 0.01637991583742634 (difference −0.013900424068868746; 1 win, 74 ties, 2 losses). Nine have nonempty truth, with means 0.02121342957543719 and 0.14013927994242537. This subset may reflect selection by input-dependent output validity and is not the primary population.

The 23 fallback users have identical system and Control means 0.060297948140632246, including two nonempty users. Their performance cannot be attributed to a valid LLM ranking. No failed or zero-positive users were removed.
