# Session 3 independent evaluator — synthetic implementation evidence

**Draft for Chen's review, 21 November 2026. No real evaluation or protocol freeze.**

## Scope and source review

Read the latest PR #14 (`9674fdef6b9de62d5cc561f628b83a076eb91a26`) alias/prompt
interfaces and two discussion comments, PR #16 (`ef63dd5e9a5d11fba93cc163f8a7cde9ebbde03e`)
builder/protocol and its empty discussion, and PR #17 (`feb1385b2ab2d63321d9b0e1493d5eb1f3eda1f7`)
independent validation/interface limits and handoff-request comment. Reviews and
inline-comment endpoints were empty. Mac artifacts/runtime confirmation remain
pending there; this work does not repeat or replace the input-reproducibility audit.

The new branch starts at latest main `70a323e`, in a separate worktree. Additions
are exclusively under `hw3/evaluation/`, `hw3/tests/` and this sanitized report.
Session 2, course files, prior work and teammate branches/sources are preserved.
No teammate PR has been merged or edited by this evaluator work; the statistical
follow-up updates this evaluator's own PR #18 only.

Implementation independently validates and scores **provided normalized saved
outputs**. It imports neither the Session 2 scorer nor Chen's alias/parser modules.
Only synthetic fixtures were generated/read. No real future labels, saved model
responses or CSVs were opened, no model run and no real scores computed.

## Implemented contract

See the full [input contract and commands](../hw3/evaluation/README.md).
The three proposed normalized schemas are evaluator-owned, not claimed native
runner log formats. Native adapters, finish-reason mapping, retry/repair accounting,
settings-hash preimage, actual tokenizer/system-prompt provenance and future truth
handoff remain explicitly unresolved. Nothing fabricates these missing fields.

- Exact frozen user pairing/order, universe, 50 candidates and feature order.
- C01..C50 bijections, A0 identity/A1 nonidentity, independently checked mapping hash.
- Rendered numeric row parity, non-ID instruction/suffix parity, common settings pin.
- One normalized record per user/arm, protocol/input/mapping/settings bindings.
- Independent strict raw JSON validation, no repair/normalization. Valid outputs
  alone are inverse-mapped; all failures get the frozen Control asset list directly.
- Operational raw invalidity/counts/categories, A0→A1 transitions, both-raw-valid
  asset Overlap@10/exact order, fallback-inclusive nDCG all-user/nonempty populations.
- User-paired A1−A0 descriptive mean/sign counts. The initial core implementation
  had no inferential methods; the proposed statistical extension is described below.
- Empty conditional means are explicit null, with zero subset counts.
- SHA-pinned CLI inputs and new ignored/untracked private outputs, no overwrite.

The fallback namespace-collision test uses **fabricated assets named C01..C50**
and an A1 permutation. It patches the inverse mapper to raise on any call: all
failure rankings must remain unchanged Control asset lists. This directly checks
the double-inverse-mapping failure that cannot be detected by namespace assumptions.

## Hand-calculated four-user example

Each user has a fabricated 50-asset pool. All Control lists contain assets 10–19.
For the first three users, the only relevant asset is asset 0; user 4 has empty
truth. A0 valid rankings put asset 0 first. The both-valid user's A1 puts asset 0
second and shares exactly five of A0's ten assets. Let `d = 1/log2(3)`.

| Synthetic user | A0/A1 raw state | A0 fallback-inclusive nDCG | A1 fallback-inclusive nDCG |
| --- | --- | ---: | ---: |
| 1 | valid / valid | 1 | d |
| 2 | valid / invalid | 1 | 0 (Control) |
| 3 | invalid / valid | 0 (Control) | 1 |
| 4 | invalid / invalid | 0 (empty truth) | 0 (empty truth) |

Thus each validity transition occurs once; both invalidity rates are 2/4, and
the invalidity difference is `(1 - 1)/4 = 0`. Only user 1 contributes consistency:
Overlap@10 = 5/10 and exact-order agreement = 0. All-user A0 = 2/4; A1 = `(1+d)/4`.
Nonempty counts are 3; A0 = 2/3, A1 = `(1+d)/3`. Paired nDCG differences are
`[d-1, -1, +1, 0]`, not independent arm samples. The ideal denominator test also
adds an eligible out-of-pool truth asset and verifies `1/(1+d)` for a rank-one hit.

**Measured synthetic CLI results** (four-decimal display, unrounded internally):

| Metric | A0 | A1 | A1−A0 |
| --- | ---: | ---: | ---: |
| Raw invalidity rate | 0.5000 | 0.5000 | 0.0000 |
| nDCG@10, all 4 users | 0.5000 | 0.4077 | −0.0923 |
| nDCG@10, 3 nonempty users | 0.6667 | 0.5436 | −0.1230 |

Both-raw-valid N=1 (fraction 0.2500), Overlap@10 0.5000, exact-order agreement
0.0000. Four transition counts are each 1. Paired all-user nDCG has 1 positive,
2 negative and 1 exact-zero difference. These are **synthetic verification numbers**,
not new FAR-Trans results or evidence about A0/A1 model performance.

## Initial core verification (commit e3e827a)

| Execution | Measured result |
| --- | --- |
| CPython 3.10.11 / Windows AMD64, new evaluator suite | **19 tests passed** |
| CPython 3.13.14 / Windows AMD64, same suite | **19 tests passed** |
| Synthetic generator + checksum-pinned evaluator CLI on 3.13.14 | **Succeeded**, matched the hand calculations above |

The tests include valid, duplicate, out-of-pool/padded IDs, malformed/trailing/
fenced JSON, truncation, wrong lengths/types, nonstandard constants, incorrect
mapping/hash/payloads, candidate/order/settings/template drift, pairing failures,
explicit missing/error attempts, empty conditional populations independently,
eligible out-of-pool truth, fallback namespace collision, tracked/unignored/external
output rejection, Git failure, exclusive no-overwrite writes, checksum failures
and redacted CLI errors. Multiple cases are subtests; the reported count is test
methods, not an inflated case count. Existing PR #14/#16/#17 suites were not rerun;
this implementation has no dependency on their unmerged code.

Actual synthetic inputs/results remain in Git-ignored `outputs/`; fixture source
is committed under `hw3/tests/`. Runtime/source hashes and the three file hashes
are recorded by the evaluator. Documentation contains no real user/asset records.

## Statistical extension — proposal, synthetic verification only

The [statistical analysis plan](session3-statistical-analysis-plan.md) adds
two-sided exact McNemar testing and paired-user 95% percentile bootstrap intervals.
Proposed bootstrap defaults are **10,000 resamples, seed 20261121**. These were
chosen without real labels/outcomes and remain subject to joint review.

The updated complete suite passes **34 tests on CPython 3.10.11** and **34 on
3.13.14**, both Windows AMD64 (19 core methods plus 15 new statistical methods).
The checksum-pinned synthetic CLI also succeeded on 3.13.14: two discordant
pairs, McNemar p=1, invalidity difference 0; all-user nDCG difference −0.0923,
95% CI [−0.7500, 0.6577]; nonempty difference −0.1230, CI [−1.0000, 1.0000].
These are synthetic checks, not real March/April results.

Summary output is now v2, with exact window, parameters and endpoint-role labels.
Empty cohorts/subsets return explicit null statistics; no-discordance with N>0
returns p=1. Separate synthetic March/April integration calls verify window
separation without pooling users. Existing v1 outputs and Session 2 artifacts are
preserved. Additional endpoint inference is exploratory and nonsignificance is
not evidence of equivalence. Formulas, hand examples and limitations are in the plan.

## Remaining limitations and decisions

This is a working normalized-input evaluator with synthetic tests, not a native
inference-log adapter or an approval of a production handoff. Structural hashes
cannot prove actual prompt transmission, model identity, the historical validity
of source features, the origin of Control rankings or the correct construction of
future labels. Those need the sealed native artifacts and agreed adapter contract.
There is no real scoring, native baseline generation, native runtime/token
accounting or model inference in this work. Bootstrap/McNemar/CI calculations
are now implemented and verified **synthetically**, not on real labels.
Multi-window/repeated-user
statistical aggregation remains out of scope; each call covers one fixed window
with unique users and one normalized core record per arm.

Chen and Yuqi still need to confirm the native handoff/normalization fields and
the split, runtime and seed decisions through review. The input audit's
`PYTHONHASHSEED=0`, selection seed 42 and proposed A1 seed 3101 are distinct and
are neither generated nor frozen by this evaluator.

AI assisted implementation, synthetic checks, metric arithmetic and documentation.
Only the executions listed above are claimed; no completed HW3 experiment is claimed.

## Exceptional-status / recovery follow-up (22 November)

See [the detailed source-pinned audit and Mac commands](session3-native-status-recovery.md).
Latest inspected native main is `b268b8f`; evaluator core remains pinned to `9a29335`.
On each of native Windows Python 3.10.11 and 3.13.14, the expanded suite schedules
58 methods: **43 pass and 15 Mac/POSIX methods are explicitly skipped/unexecuted**.
Passing portable cases are normalized fixtures, not actual Journal exports.

The new Mac driver is prepared to generate saved synthetic evidence through actual
Journal/Spool/runner/export code and independently audit it, including recovery and
unchanged-byte checks. It was **not run here**. Locking, durability, native export
parity and interruption/recovery acceptance remain pending; no filesystem mocks
or compatibility-runtime results are presented as an actual-Journal pass.
