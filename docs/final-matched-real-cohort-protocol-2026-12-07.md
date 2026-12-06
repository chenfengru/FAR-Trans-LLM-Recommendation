# Matched real-cohort evaluation — proposal for joint approval

7 December 2026. **Design and authorization audit only. No real execution is
authorized by this document.** Synthetic method development is closed; reuse the
[frozen method](final-constrained-method-freeze-2026-12-07.md) without tuning.

## Reviewed authority and current readiness

Read live PR #32, #39, #43 and #44 discussions and the PR #43 source/docs at
`4f24637ab9ce45d14526eb31a39869bea795aa67`. No real CSV, input bundle or truth
was opened. The local old official-Final adapter is a separate September/A0
contract; it must not be substituted for the May input contract.

- [PR #32](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/32)
  records scientific/exposure gates. Its closure did not waive them.
- [PR #39](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/39)
  accepts bounded CPU preparation and independent review, not a new experiment.
  Yuqi's aggregate reconciliation is not transaction-level historical replay.
- [PR #43 confirmed window/reference](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/43#issuecomment-7462302743):
  cutoff 2021-05-01; truth interval **[2021-05-01, 2021-06-30)**, exactly 60 days,
  June 30 excluded. Primary metric is **all-user binary nDCG@10**, explicit empty
  truth contributes zero, IDCG uses the full eligible relevant set. Primary
  deterministic reference is pool-restricted Latest Buy. Item-CF and three-feature
  Control remain exploratory, with different information scope.
- [PR #43 latest CPU status](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/43#issuecomment-7462725454):
  source/synthetic-only, missing concrete native acceptance and selection contract.
  Reported 52 unit tests, 360 source checks and 2,000 metric checks are Yuqi's
  evidence, not newly reproduced real-data results.
- [PR #44](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/44)
  supplied the V1 source/synthetic prompt proposal. Its visible discussion contains
  no Yuqi acceptance of the subsequently developed constrained method, exact May
  sample, new native output schema or failure-scoring policy.

**Exact authorized May cohort: none established in the reviewed records.**
The proposed parent is the historical warm May cohort, expected 10,178 users and
764 eligible assets from prior G0/G1; those counts are expectations, not fresh
verification or an approved selected cohort. A tentative 200-user sample is not
frozen. No applicable permission to open May inputs/truth or execute this method
was identified. The present user request expressly prohibits those actions.
This is an unresolved scientific/interface/execution gate, not a request to repeat
permission already given for source preparation or prior April300/A0 work.

## Input and source acceptance, before inference

Yuqi's reviewed bridge `track-a-recent-buy-inputs-v1` accepts four separately
byte-pinned CSVs: `transactions.csv`, `customer_information.csv`,
`asset_information.csv` and `close_prices.csv` (columns in input_bridge.py).
It hashes/CSV-decodes complete files,
so future bytes can be encountered; it date-gates before projecting/converting
future row fields and retains only strictly pre-cutoff inputs. If that physical
file access is outside the eventual authorization, require an independently
prepared and authenticated pre-cutoff export; do not claim the existing reader
never reads future bytes. No label-bearing snapshot() or scorer enters preparation.

Historical exact-row dedup precedes negative transaction-ID/initial-position
exclusion; retain distinct repeated Buys. Eligible assets require as-of metadata
and a finite positive historical close. Warm users require an as-of profile and
an eligible historical Buy. Population distinct buyers uses the authorized
historical population, including buyers outside the evaluation subset. Verify
these rules against the jointly pinned source and official historical protocol.

Recent-Buy50: unique eligible purchased assets by latest Buy **day** descending,
original asset string ascending; fill from distinct-buyer popularity descending,
original ID ascending, skipping duplicates, until exactly 50. Restricted Latest
Buy ranks that same pool with the same recency and popularity fill, yielding its
canonical first ten. Repeats across time remain eligible; within-list duplicates
are forbidden. Do not optimize the pool after seeing scores.

Freeze exact CSV/source pins, cutoff, full cohort/universe hashes, ordered selected
users, all per-user ordered pools, aligned features/full candidate sequences and
separate reference sidecar. Reconstruct the bundle from separately authenticated
historical sources and compare the entire envelope, not self-supplied hashes.
G0/G1 have no historical per-user pool seal: create an explicitly dated new seal
and never invent a historical equality claim. Stop on any source/cohort/universe
mismatch, non-50 pool, ineligible/duplicate asset or feature/sequence mismatch.
Check forward/inverse round trips for all 50 assets, separate display/mapping
seals, exact V1 messages/template and paired rendered-token hashes.

The V1 adapter checks internal record hashes, not external authenticity. Original
identifiers, source records, native responses and per-user results remain private.
Inputs and future truth must live in separate authorized locations/processes;
the inference reader must not accept truth/evaluation paths. The original source
CSV permission must explicitly cover its complete-file hashing behavior.

## Fixed comparison and outcome-blind selection

Methods on exactly the same users and pools:

1. Restricted Recent-Buy50 / Latest Buy reference.
2. Frozen V1 Free-form, one attempt.
3. Frozen V1 Constrained, one attempt.

Proposed primary contrast: Constrained minus restricted Latest Buy, all-user binary
nDCG@10. Free-form minus reference and Constrained minus Free-form are prespecified
secondary contrasts; validity is an engineering endpoint. Giving the deterministic
reference access to the same facts does not mean it uses every feature. This
comparison does not isolate a causal sequence benefit or compare fairly to CF
population information absent from the prompt. No claim of official improvement.

Subject to approval, select the first 200 users using the existing V1
`outcome_blind_sample(..., n=200, seed=20261208)` from the independently verified
full warm cohort. Seal order and sample before model outputs or labels; never
filter on future activity, relevance, prompt success or observed gains. If the
team chooses another size, freeze it before execution with a new selection receipt.
Predeclare history-only segments 1, 2–4, >=5 distinct eligible purchased assets;
warm users have no zero-history group. Report group sizes and later empty-truth
shares; do not change bins after observing gains. May is exposed development,
not an untouched confirmation sample. Full-May CPU summaries are separate evidence.

## Native acceptance, service and intention-to-evaluate

Propose no fallback for either LLM, preserving the approved experimental method:
one attempt, strict parser, valid ten original assets after one inverse mapping,
EOS+stop and successful operational state. Constraint-enforced EOS must have its
own label. Valid-looking partial output on operational failure is unserved.
Overflow, timeout, model error or unconfirmed worker termination fails closed;
stop without replacement or retry. Preserve raw and partial evidence and all
fixed-cohort routes, including not-started users if the run aborts.

**Failure scoring requires joint approval before scoring.** Proposed primary
intention-to-evaluate estimand assigns zero ranking utility to each invalid or
unserved method/user, retains every fixed user in the denominator, and reports
raw validity, service coverage and operational/missingness counts separately.
This is a proposed loss convention, not a claim that the current team scorer
accepts invalid rankings or an official submission would be valid. Missing truth
must stop evaluation; it must never be treated as empty truth.

The current PR #43 `matched_scoring.py` rejects missing/incomplete users and
invalid Top10s; it cannot implement this status-aware estimand as-is. A separately
reviewed native/status adapter and synthetic tests must connect full-cohort status
to scoring. Do not pass an invented repaired ranking or silently drop failures.
Until approved/implemented, an incomplete real run has no reportable primary
quality score under that API; report the blocked status and engineering failures.

No May fallback policy is established in the reviewed records. Historical A0's
Control fallback is a different frozen protocol. If the team explicitly retains
an existing authorized fallback, report raw LLM intention-to-evaluate results
and separately labeled fallback-assisted system results, with reasons and shares;
do not introduce fallback in this proposal or credit its ranks to the raw LLM.

## Scoring and uncertainty, only after sealing

An independently authorized scorer constructs cleaned binary future Buy sets in
the confirmed 60-day interval with eligibility, exact dedup/initial exclusions
and repeated-purchase rules pinned to the historical protocol. Deduplicate truth
by asset for binary relevance. Keep all eligible relevant assets in IDCG, including
outside-pool assets; empty-truth users have zero contribution. No outcome enters
inference, sampling, prompt choice or method selection.

Publish all-user means and paired per-user differences for the fixed cohort.
Propose 10,000 paired user bootstrap resamples, fixed seed 20261209, percentile
95% intervals; resample the whole fixed cohort with all three methods together.
Keep per-user scores/differences private. Intervals describe sampled-user
uncertainty conditional on this exposed window/pool, not new time-window
generalization; secondary comparisons/segments are descriptive without a new
confirmatory claim. Report effect size and uncertainty even when negative.

Secondary common-valid analysis uses the same intersection of users with valid,
served outputs in both LLM arms (baseline required valid), with its exact size,
exclusions and truth counts. It is selected by method success and can be biased;
it cannot replace the primary full-cohort analysis. Also report nonempty-truth
mean/count and full-cohort service coverage without silently changing denominators.

For retrieval context report macro recall among nonempty truth and micro recall,
plus oracle nDCG@10 computed with min(10, pool∩truth size) ideal hits and full-truth
IDCG. Average oracle on the same all-user denominator as achieved nDCG; label
nonempty variants separately. Every ranker shares this ceiling; it is not a
ranking improvement or a new retrieval experiment.

Before label access seal source/config/environment, selected users, pools/features,
mapping/presentation, per-user prompt/rendered tokens, attempts/statuses, raw
outputs, inverse-mapped rankings and file-byte inventory. Yuqi independently
verifies native acceptance/mapping/EOS and output seals before separate scoring.
No future truth or per-user scores may enter inference logs, Git or public comments.

## Operational pilot and cost, pending separate authorization

Propose **20 users**, the first 20 in the frozen outcome-blind sample, not chosen
by future outcomes or synthetic-like history. At most 40 calls: one Free-form and
one Constrained per user, alternating within-pair order by fixed sample index;
same prompt/token hashes, cache/seed resets, no retry/fallback/repair. Score-free
operational acceptance first; do not read pilot labels to change the method or
select the subsequent cohort. If authorized and fully compatible, seal/reuse
these outputs in the fixed-cohort evaluation rather than rerunning favorable cases.

Keep 8192 input/256 output limits, local offline model and unchanged decoding.
Use one supervised child with a 600s hard load+generation deadline, confirmed
termination on timeout and persistent failure receipts; no replacement worker
without confirmation. Forty calls project roughly 187s generation from synthetic
means, plus loading/preparation/persistence. This is a planning estimate, not
real-cohort runtime evidence. Tokenize only explicitly authorized outcome-free
inputs before approval of inference; no adaptive truncation or user replacement.

If the proposed 200-user evaluation is later approved, 400 calls project about
31.2 minutes generation. Propose ten sequential batches of 20 users/40 calls,
600s per worker, at most 6000s worker budget; new loads/persistence add costs.
Batch policy and stop behavior require reviewed integration before execution.
Report load, preprocessing/tokenization, per-call and end-to-end wall time, all
attempts including failures, mean/median/p95/max, token totals and paired latency
differences. Record active/cache/peak allocator bytes, cumulative-peak scope,
batch resets and OS memory separately; do not call allocator peaks total memory.

## Remaining blockers and next action

No new inference command is ready for approval: the existing executors are
synthetic-only and cannot consume an authenticated real May bundle. Do not
replace synthetic guards or use the official A0 runner as a shortcut.

Next: jointly accept this method/source contract and exact sample/pilot/budgets;
confirm applicable May source-file access and separately gated truth/scoring
permission; authenticate the input-only bridge/source/cohort/universe pins;
independently accept the new pool/feature manifest; review the real-input executor
and native/status-aware scoring adapter with invented tests. Yuqi must explicitly
review the constrained EOS/acceptance/failure contract. Then request authorization
for the bounded 20-user operational pilot with an actual pinned CLI and hashes.
No further synthetic method tuning is warranted. No push or merge is requested.

## Source-level integration follow-up

`individual/chenfengru/final_native_v1/` now proposes invented-only native
acceptance and a separate pending-policy status-scoring wrapper. It tests against
the exact reviewed PR #43 bridge/scorer without changing their bytes. This is
neither the real-input executor nor permission to open May records or labels.
The proposed ledger/independent reconstruction attestation require team review
and actual producer support; old receipts must not be retroactively populated
with unavailable metadata. See that package README and the source handoff plan.
