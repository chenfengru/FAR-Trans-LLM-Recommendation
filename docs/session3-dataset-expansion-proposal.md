# Session 3 dataset expansion — pre-outcome feasibility proposal

**Draft for Chen's review, 20 November 2026. No protocol freeze or new model results.**

## Recommendation

Prefer **100 development users at 2021-03-01, relevance [2021-03-01,
2021-04-01)**, then **300 different holdout users at 2021-04-01, relevance
[2021-04-01, 2021-05-01)**. Keep exactly **50 ordered CBF candidates** per user,
repeat purchases allowed, A0/A1 one attempt per arm/user. Propose user seed
**42**, A1 alias seed **3101**, `PYTHONHASHSEED=0`; no A2 in the core budget.
This is feasible on pre-cutoff availability and gives a separate evaluation
window and user sample. It does **not** establish purchase-positive power or a
pristine final test. Both team approval and instructor confirmation remain open.

June expansion to 300 or 500 is also feasible. It is the simpler development-only
option, but seed-42 nested samples include every already-inspected HW2 user and
share its relevance period. Do not call either June expansion a fresh holdout.
The recommendation uses availability, separation, and bounded call count;
future purchases, candidate recall, and model performance were not selection inputs.

## Sources read and authority

- [PR #13](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/13):
  proposal plus all three discussion comments; Yuqi's responsibilities and
  Chen's confirmation. Latest proposal branch was read directly.
- [PR #14](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/14):
  scaffold/workplan and Chen's
  [feasibility request](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/14#issuecomment-7045238717).
  Both PR review lists and inline-comment endpoints were empty when read.
- Instructor [Homework 3](https://github.com/dryjins/RecSys-LLMs/blob/main/project/far-trans/instructions/homework3.md),
  Git blob `79a3c55a9f1a8da4df937692e195b1b62716f714`, fetched from GitHub;
  local supplied `session/s3/homework3.md` was also read. Larger development
  samples or separate windows are permitted if selected before method comparison.
- Local project brief and Session 2 implementation requirements; unchanged
  instructor Starter and published HW2 feature policy.

HW3 ultimately requires actual inference, main comparison, focused ablation,
failure analysis, four baselines, both nDCG populations, provenance and individual
manual verification. This proposal supplies feasibility evidence only. Official
final evaluation arrives at least 100 hours before the final deadline; its positive
user count and exact set remain unknown. These historical windows are development
data, never official leaderboard substitutes.

## Audit method and measured aggregates

Base is latest `origin/main`, `d34ce27`, in a separate worktree. Raw CSVs were read
from the existing local data directory. Full source-byte and Starter SHA-256s,
runtime and all aggregate counters are in
[`session3-expansion-aggregates.json`](session3-expansion-aggregates.json).

At each T, use only snapshots and positive closes strictly before T. Eligible
assets have both as-of metadata and an earlier positive close; no future survival
filter or archive-wide limit table. Warm users have an as-of profile and at least
one retained Buy in eligible assets. Retain exact-full-row deduplication, exclude
negative transaction IDs (reconstructed initial positions). Sell is activity,
not dislike. Historical popularity includes all historical buyers, not just the
sample. This matches Starter warm eligibility, with repeat purchases allowed.

The audit calls only the existing historical CBF retrieval helpers to check
Top-50 pools; it runs no model, baseline evaluation, deterministic Control ranking,
new nDCG, or other outcome score. Three-feature ratios are not materialized here;
coverage counters check their historical prerequisites instead.

| Pre-cutoff measurement | March 1 | April 1 | June 1 |
| --- | ---: | ---: | ---: |
| As-of profiles | 21,588 | 23,136 | 23,571 |
| Warm eligible users | 8,293 | 9,986 | 10,404 |
| Eligible historical Buy rows | 97,584 | 105,534 | 116,343 |
| Eligible-user Buy count min / median / max | 1 / 3 / 2,823 | 1 / 2 / 2,842 | 1 / 3 / 2,973 |
| Eligible users with 1–3 Buy rows | 4,285 | 5,798 | 5,943 |
| Eligible assets | 757 | 763 | 767 |
| Missing/ambiguous confirmed-policy category | 3 | 3 | 3 |
| Missing subcategory / sector / industry | 253 / 363 / 406 | 253 / 365 / 409 | 253 / 366 / 411 |
| Missing raw category / market ID | 0 / 0 | 0 / 0 | 0 / 0 |
| Last retained transaction | Feb 26 | Mar 31 | May 31 |
| Last earlier positive close | Feb 26 | Mar 31 | May 31 |

All historical transaction ranges start 2018-01-02; earlier positive-price
ranges start 2018-01-01. Missing strings are stripped/casefolded and include
blank, Not_Available, NaN, NULL, None, N/A and NaT. The three ambiguous categories
have conflicting latest-date snapshots; do not backfill from later snapshots.
Starter's raw category token exists but does not resolve those conflicts.

| Proposed sample | March dev100 | April holdout300 | June300 | June500 |
| --- | ---: | ---: | ---: | ---: |
| Users | 100 | 300 | 300 | 500 |
| Sample retained Buy rows | 1,034 | 3,414 | 3,452 | 5,698 |
| Buy count min / median / max | 1 / 4 / 109 | 1 / 3 / 252 | 1 / 3 / 221 | 1 / 3 / 272 |
| Sample Buy+Sell rows | 1,703 | 5,482 | 5,531 | 9,309 |
| Users with 1–3 Buy rows | 49 | 174 | 165 | 283 |
| Distinct candidate rows | 5,000 | 15,000 | 15,000 | 25,000 |
| Missing candidate category rows | 0 | 0 | 0 | 0 |
| Unknown-category historical Buy rows | 0 | 0 | 0 | 0 |
| Users with zero pool popularity maximum | 0 | 0 | 0 | 0 |
| CBF cold/fallback users | 0 | 0 | 0 | 0 |
| Overlap with reconstructed HW2 users | 79 | 18 | 100 | 100 |

Every sampled user has 50 distinct candidates. With no seen-item exclusion and
757+ eligible assets, 50 candidates are structurally available for **every** warm
eligible user; actual ordered retrieval was measured only for the samples.
Larger universes and complete sampled categories do not imply relevance coverage.
Profile values are eligibility context only and excluded from A0/A1 prompts.
Missing profile-field quality is not independently audited here; its provenance
remains unsuitable for adding profile features.

## Exact reproducible proposed selection

Identifiers remain strings, preserving leading zeros. Sort eligible users by
`(SHA256(UTF8("42:" + user_id)).hexdigest(), user_id)`; take first N.

```text
E(T) = as_of_profile_users(T) intersect retained_eligible_buy_users(T)
MarchDev = first_100(hash42_sort(E(2021-03-01)))
AprilHoldout = first_300(hash42_sort(E(2021-04-01) minus MarchDev))
June300 = first_300(hash42_sort(E(2021-06-01)))
June500 = first_500(hash42_sort(E(2021-06-01)))
```

No recency, future activity, positive-label, score, or validity stratification.
Fail if N cannot be filled; do not replace failed-inference or empty-truth users.
HW2 overlap is reconstructed with Starter's seed-42 first 100 rule from June
history, **not** read from saved predictions. June membership is used only for
retrospective overlap reporting, never to select March/April users.

For repeatability, propose the first **10 MarchDev users sorted with hash seed
43**, and **two additional A0 attempts each**. Keep every attempt. These are
development-only diagnostics; one-attempt A0/A1 comparisons use their original
attempts. Permutation seed 3101 is fixed independent of outcomes; pin Python
runtime because Chen's scaffold uses `random.Random(seed).shuffle`. The local
audit used Python 3.13.14; Mac run-runtime parity must be checked before freezing.
Generation/model seeds and deterministic-runtime settings must be explicitly
recorded by Chen; propose generation seed 0 where supported, without claiming
greedy decoding alone guarantees repeatability.

## Split integrity and overlap

- March relevance is **31 days**, April **30 days**. Use exact calendar endpoints;
  do not accidentally apply a 30-day March horizon (which ends March 31).
  June follows HW2: [2021-06-01, 2021-07-01), 30 days.
- March/April relevance intervals and selected user sets are disjoint (0 shared
  users). The eligible populations overlap by 8,293 users and 757 assets.
  Of April's selected 300, 238 were already March-eligible. Selected pool asset
  unions share 353 assets. User-disjoint is not asset-disjoint.
- April history intentionally includes transactions from March, including some
  March development labels. This is chronological information available at April
  prediction time, not independent training data. Build and seal April inputs
  separately; never use April/May labels to alter them.
- All selected March and April users are June-eligible. HW2 June histories can
  contain earlier April purchases; June results have already informed the broad
  question. Thus “holdout” means **reserved from new A0/A1 output/label inspection**,
  not provably never accessed anywhere in Session 2. No saved April outcomes or
  A0/A1 outputs were inspected in this audit. An access log was unavailable, so
  global historical untouchedness cannot be certified.
- A no-prior-HW2-user filter based on June membership would use later eligibility
  at earlier cutoffs. We deliberately avoid that filter. If strict independence
  from all prior inspection is required, obtain an instructor-approved fresh set;
  do not retrospectively promise it for these historical data.
- If future designs reuse users across dates, cluster uncertainty by original
  user across windows and permutations. Do not treat date-user pairs as independent
  people or pool development and holdout into one confirmatory estimate. A0/A1
  remain paired by user within each window.

## Candidate, feature, and evaluation contract proposed for later approval

Freeze exact ordered 50-row CBF lists, user ordering, eligible universe and the
three-feature manifest separately per cutoff before inference. Use confirmed HW2
arithmetic: uncapped prior Buy counts; category affinity denominator includes all
retained Buys, unknown category contributes no matching numerator; distinct-buyer
popularity normalized to each pool maximum; half-even six-decimal ratios.
Latest conflicting/missing category means unknown and zero affinity; no future
backfill. Existing HW2 interface enforces 100 users and June dates, so **do not
retag its manifests or bypass its validation**. A separate reviewed generalized
HW3 manifest builder is still needed. This audit is not that builder.

Both arms share every non-ID value, row position, candidate and initial order,
label set, model, template, decoding, parser and fallback. A0 = C01..C50 in row
order; A1 permutes only alias bindings. Freeze hashes for source bytes, filtered
history, user list, universe, ordered pools, features, alias maps, non-ID parity,
prompts, runtime, model/tokenizer and protocol including [start,end). Keep
user-level manifests and hashes private; publish only sanitized aggregate provenance.
Source-byte hashes cover the full local archive as provenance, not as selection
features; changing a future row may change source hash but must not change cohorts.

Four teacher baselines (Popularity, CBF, Latest buy, Latest buy or sell) must later
use the same per-window users/universe/labels. Preserve initial CBF order as matched
ranker reference and deterministic Control for declared fallback. Original-ID
Qwen HW2 results remain historical; any relevant new-window original-ID model
comparison needs separate approval and extra calls, not reused HW2 numbers.
Raw-invalid A0/A1 gets the frozen Control list already in asset-ID space; never
inverse-map it. No repairs/retries in the core arms. Retain failures in denominators.

After approval/freeze only: report all-user nDCG@10 with empty truth = zero;
nonempty mean and count; realized in-pool relevant pairs, recall and oracle ceiling
as diagnostics, not design choices. Research-specific primary diagnostic is paired
raw invalidity; consistency uses both-raw-valid users with its denominator.
Pair statistics by user. No such scores or label diagnostics were calculated here.

## Proposed model-call budget

| Design | Core A0+A1 | Extra A0 repeat checks | Total |
| --- | ---: | ---: | ---: |
| June300 development only | 600 | 20 on predeclared 10 development users | 620 |
| June500 development only | 1,000 | 20 on predeclared 10 development users | 1,020 |
| March100 dev + April300 holdout | 200 + 600 | 20 on 10 March users | **820** |

No extra holdout attempts, retries, A2, original-ID reruns or model sweeps included.
Adding A2 to both historical samples costs 400 more calls (1,220 total); defer it.
Teacher baselines and Control add no LLM calls. Historical 6.19 seconds/call from
PR #13 gives only a rough 84.6 minutes for 820 calls, not a measured runtime here;
prompt lengths, tokenization, model loading, preprocessing and hardware can change
it. Chen must estimate token/context fit and actual Mac runtime before approval.
If 820 is unaffordable, agree an exact smaller design before inference rather than
stopping or adding users based on results. No power guarantee follows from N=300.

## Reproduce and verify

From the repository root in PowerShell (choose fresh output names):

```powershell
$env:PYTHONHASHSEED='0'
python -B -m unittest discover -s shared/data_processing -p test_session3_expansion.py -v
python -B shared/data_processing/audit_session3_expansion.py --data-dir "PATH/TO/data" --private-dir outputs/session3-audit --aggregate-json docs/session3-audit-reproduced.json
git check-ignore outputs/session3-audit/selections.json
```

The CLI refuses overwriting existing outputs and rejects publishable/tracked or
external private targets. `outputs/` is already Git-ignored. Only aggregate JSON,
this proposal, audit source and synthetic tests belong in the PR.

Verification performed: five synthetic tests passed (cutoff-day/future row
invariance, Starter historical/pool parity, duplicate/initial-position policy,
deterministic nested/disjoint selection and insufficient-user rejection,
ambiguous-category no-backfill, private-output guards). Two complete local runs
produced identical selections/pools. No user-level data are committed.

## Open decisions and limitations

1. Chen/instructor approval of historical 100/300 calendar split and limited
   holdout interpretation; official final data remain reserved and unknown.
2. Mac call/token/time feasibility; exact runtime/model/generation pins and seed
   support; no new model execution authorized by this proposal.
3. Generalized HW3 feature builder, protocol sealing and independent handoff schema
   still require implementation/review; PR #14 remains independent.
4. Positive counts, relevant-pair recall and oracle ceilings are intentionally
   unmeasured until freeze. More users need not fix sparse future purchasing.
5. Missing metadata and snapshot-publication semantics, same-date full-metadata
   ties (Starter first-row policy), pre-2018 left truncation, and undated profile
   provenance limit claims. Do not add archive-wide limit prices, post-cutoff
   prices, profiles, questionnaires, or later asset survival to inputs.
6. Separate monthly populations/horizons may differ in activity and seasonality;
   don't attribute cross-window changes to alias treatment. Within-window A0/A1
   is the controlled contrast. Model pretraining may include post-2021 knowledge;
   anonymous labels reduce direct identity cues but don't certify temporal model purity.

Prepared with AI assistance for Yuqi's data-audit responsibility and Chen's review.
This is a measured feasibility proposal, not a jointly agreed protocol or a claim
of completed HW3 experiments.
