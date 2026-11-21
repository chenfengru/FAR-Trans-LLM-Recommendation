# Session 3 paired statistical analysis plan — proposed for review

**21 November 2026. Implementation + synthetic verification, not a frozen protocol.**

## Agreements read and endpoint scope

Re-read the latest bodies/comments/reviews and inline-comment endpoints in PRs
#13–#18 before this extension. The PR #13
[ownership/endpoint confirmation](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/13#issuecomment-7033486056)
agrees that paired raw invalidity is the research-specific primary endpoint,
purchase nDCG@10 remains the course's primary recommendation metric, consistency
uses the both-raw-valid subset, fallback-inclusive nDCG retains all users, and
statistical pairing uses users. Repeated-A0 diagnostics stay separate. PR #15's
[two-gate review](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/15#issuecomment-7050381083)
requires input reproducibility and a leak-safe builder before inference. PR #17
still has only the Mac handoff request; PRs #16/#18 have no new review agreements.
All inline-comment endpoints were empty. No new runtime/split approval was found.

This extends PR #18's normalized evaluator on its own existing branch, preserving
teammates' code, Session 2 and prior private outputs. No real labels, scores or
model outputs were read to choose/test the methods or parameters.

**Proposed confirmatory contrast, contingent on joint/instructor approval:** A1
versus A0 raw invalidity in the separately reserved April historical holdout,
two-sided exact McNemar at a proposed nominal alpha 0.05. March development
analyses are exploratory, not an extra independent confirmatory test. April is
the limited historical holdout described in PR #15, not certified pristine of all
prior exposure and not the official final benchmark.

The nDCG intervals below are **secondary/exploratory inference**, including the
conditional nonempty-truth endpoint, even though all-user nDCG remains the
course-required primary recommendation metric. Additional permutations (A2),
subgroups, endpoints, windows, and repeated-A0 tests are exploratory unless
separately preregistered. No multiplicity correction is implemented; expanding
the confirmatory family requires a jointly reviewed multiplicity plan. No
equivalence/noninferiority test or margin is implemented.

## Statistical units, populations and window separation

- Unit: one original user with one core A0 and one core A1 output under identical
  frozen candidates/features/settings and common truth. Invalid/error/missing
  outputs retain the declared Control fallback; do not remove those users.
- McNemar uses all paired users and raw validity, independent of purchase labels.
- Bootstrap population 1: **all users**, including empty truth scored zero and
  all failures/fallbacks. Population 2: **users with nonempty eligible truth**,
  retaining failures/fallback scores within that common subset. Do not apply a
  both-raw-valid mask to utility intervals.
- Proposed March development: cutoff 2021-03-01, relevance
  `[2021-03-01,2021-04-01)`. Proposed April holdout: cutoff 2021-04-01, relevance
  `[2021-04-01,2021-05-01)`. Run the evaluator **once per window**, with distinct
  pinned inputs/output directories. Each statistical report records its exact
  cutoff/end; there is no pooled-window analysis API.
- Never combine March/April or additional permutations as independent people.
  If later work combines windows with repeated users, a user-clustered design
  must be reviewed and implemented first. The present per-window bootstrap does
  not estimate joint cross-window covariance or model-generation variability.
- Both-raw-valid Overlap@10/order agreement remain descriptive, with their own
  denominator; no significance test on these consistency endpoints is added.

## Two-sided exact McNemar

Use this **A0-row, A1-column** validity table, after independent strict parsing:

| | A1 valid | A1 invalid |
| --- | ---: | ---: |
| A0 valid | a = valid_valid | b = valid_invalid |
| A0 invalid | c = invalid_valid | d = invalid_invalid |

`N=a+b+c+d`, discordant pairs `m=b+c`. Report all four cells, b, c, m, both
invalidity rates `(c+d)/N`, `(b+d)/N`, and their **A1−A0** difference `(b−c)/N`.
A positive difference means more invalid outputs in A1, not an improvement.

Under the paired marginal-equality null, `X | m ~ Binomial(m, 1/2)`. Implement:

```text
p = min(1, 2 * sum(comb(m, k), k=0..min(b,c)) / 2**m)
```

This is the doubled smaller exact tail, **not** asymptotic chi-square, continuity
correction or mid-p. Binomial coefficients are accumulated with an integer
recurrence; the reduced exact fraction is retained alongside the float p-value.
It is an exact calculation under the paired/independent-user assumptions, not a
claim of power or correctness of upstream native classification.

- N>0 and m=0: p=1, observed invalidity difference=0.
- N=0: p, rates and difference are **JSON null**, with zero cell/discordant counts.
  An empty cohort supplies no evidence; it does not license dropping planned users.
- Single discordant user: p=1 even if the observed rate difference is +1 or −1.
- Arm swap exchanges b/c, reverses rate difference and preserves two-sided p.

Hand-calculated examples implemented in the tests:

| a,b,c,d | m | A1−A0 rate difference | Expected exact p | Observed |
| --- | ---: | ---: | ---: | --- |
| 4,6,0,0 | 6 | 0.6 | 2/64 = 1/32 = 0.03125 | matched |
| 3,5,0,2 | 5 | 0.5 | 2/32 = 1/16 = 0.0625 | matched |
| 2,3,1,2 | 4 | 0.25 | 2(1+4)/16 = 5/8 = 0.625 | matched |
| 3,0,0,2 | 0 | 0 | 1 | matched |
| 0,0,0,0 | 0 | undefined | undefined | matched |

## Paired bootstrap for nDCG@10

**Proposed parameters chosen before verification, without real outcomes:**

| Setting | Proposal |
| --- | --- |
| Resamples B | **10,000** |
| Bootstrap RNG seed | **20261121** |
| RNG | Local `random.Random(seed).randrange(n)` |
| Interval | **95% percentile**, quantiles 0.025 and 0.975 |
| Quantile rule | Linear/type-7 interpolation at index `(B−1)q` |
| Direction | **A1−A0** |

This local seed is distinct from interpreter `PYTHONHASHSEED=0`, user-selection
seed 42, proposed A1 binding seed 3101 and any model-generation seed. The RNG is
reset separately for each population/window; no global RNG state is modified.
Reusing the declared seed across reports is a reproducibility convention, not a
claim that overlapping populations/windows have independent intervals. Record
Python/runtime, source hashes, seed, B and quantile method with every result.
Retain the frozen user order when mapping sampled indices to pairs; preserve the
normalized input hashes rather than silently reordering an equivalent user set.

For n paired users, let `D_i = nDCG_A1,i − nDCG_A0,i` using fallback-inclusive
saved rankings. The reported point estimate is `mean(D_i)`. For each of B draws,
sample n indices uniformly with replacement and compute the mean of their D_i.
This is equivalent to sampling the complete A0/A1 pair with the same index;
**never bootstrap the two arms independently**. Sort only the B bootstrap means,
not users, candidate lists, predictions or inputs. For sorted values z and
`h=(B−1)q`, interpolate `z[floor(h)]*(1−w) + z[ceil(h)]*w`, `w=h−floor(h)`.

N=0 returns null mean/interval, zero performed resamples and the requested
parameters. N=1 or constant observed differences can produce a zero-width interval;
`degenerate_interval` is reported. No BCa/basic/studentized interval, bootstrap
p-value, adaptive resample count or seed search is implemented. Do not change B,
seed, endpoint, cohort or window based on real p-values, interval width or gains.

Synthetic hand verification:

- Differences `[0,1]`; explicitly enumerate four paired resamples `(0,0)`, `(0,1)`,
  `(1,0)`, `(1,1)` via a test RNG. Means are `[0,.5,.5,1]`, point mean .5.
  With B=4, linear percentiles are **[.0375,.9625]**; observed exactly to float tolerance.
  Eight index draws are required, not separate draws for the two arms.
- Identical paired score arrays give difference 0 and interval [0,0].
- One user with A0=.25, A1=.75 gives difference .5 and interval [.5,.5].
- Arm swap preserves sampled indices and reverses the mean/interval endpoints
  (within floating-point tolerance). Seeded reruns are identical and global RNG
  state is unchanged. Small B values in unit tests are test mechanics, not a
  change to the proposed B=10,000 analysis setting.

## Expected and observed synthetic integration

The existing four-user fixture has A0/A1 fallback-inclusive score differences
`[r−1, −1, +1, 0]`, where `r=1/log2(3)`. Each validity cell is 1. Expected raw
invalidity difference=0 and McNemar p=1 (b=c=1); these match the updated CLI.

Using **B=10,000 and seed 20261121**, the CPython 3.13.14 synthetic CLI produced:

| Population | n | Mean A1−A0 nDCG | Observed 95% percentile interval |
| --- | ---: | ---: | --- |
| All synthetic users | 4 | −0.09226756160713562 | [−0.7500000000000000, 0.6577324383928644] |
| Nonempty synthetic truth | 3 | −0.12302341547618083 | [−1.0000000000000000, 1.0000000000000000] |

The all-user point estimate is `(r−1)/4`; conditional estimate is `(r−1)/3`.
Both observed means match those hand calculations. The very wide intervals are
synthetic evidence that the implementation retains failures/empty truth and
reflects this tiny empirical sample, not evidence about FAR-Trans performance.
The interval values are finite-seed results, not claimed analytic confidence bounds.

**Verification:** the full evaluator suite passes **34 tests on CPython 3.10.11**
and **34 on 3.13.14**, both Windows AMD64: 19 core regression methods plus 15 new
statistical methods (subtests not inflated into the count). The synthetic CLI
with explicit B/seed succeeded on 3.13.14. Separate synthetic March/April calls
retain distinct dates and n=4 each; there is no combined n=8 analysis. No real
March100 or April300 labels/scores were loaded.

## Limits and interpretation

- Few discordant pairs yield coarse exact p-values and little power. For example,
  five one-direction discordances give p=.0625, six give .03125. Report b/c/m and
  the effect, not a p-value alone. **Nonsignificance does not establish equivalence.**
- Single-user or all-identical bootstrap intervals can be degenerate despite large
  population uncertainty. Many empty-truth users may leave little effective utility
  information; show both denominators. More resamples do not create more users or
  purchases, and a zero-width empirical interval is not proof of no treatment effect.
- Percentile-bootstrap coverage may be poor for tiny, sparse/discrete or biased
  empirical samples. Intervals assume users are the sampling units; correlated
  market/asset shocks, nonrandom selection, prior development inspection and shared
  model/runtime effects limit broader generalization. This is not a causal financial
  suitability/profit claim or a measure of decoder-repeat uncertainty.
- Additional endpoint inference is exploratory and unadjusted. No superiority,
  equivalence or official benchmark claim follows from these synthetic checks.
- Native schemas/adapters, model/prompt provenance and Mac input parity remain
  unresolved in the existing interface review. This implementation validates the
  statistical calculations, not those external inputs or an approved real run.

## Commands and preserved artifacts

Run the full synthetic suite from this PR branch:

```powershell
python -B -m unittest discover -s hw3/tests -p 'test_*.py' -v
```

The [evaluator README](../hw3/evaluation/README.md) supplies the checksum-pinned
synthetic CLI, now with `--bootstrap-seed 20261121 --bootstrap-resamples 10000`.
Use separate fresh directories for March and April after a future approved
handoff; never concatenate their normalized input records to gain sample size.
Summary schema v2 records the plan, exact window and parameters. Original v1
outputs, Session 2 files and old test-run artifacts remain untouched. Synthetic
CLI output is under ignored `outputs/synthetic-statistics-march/`; no user-level
artifact is committed. This plan and parameters need joint confirmation, not a
unilateral protocol freeze. AI assistance is disclosed; only synthetic execution
is claimed.
