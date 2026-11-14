# Fixed CBF top-50 coverage and attainable ranking ceiling

## Reproduction

From the existing `feature/xiayuqi-session2-baselines` worktree root:

```powershell
python -m unittest discover -s individual/xiayuqi/hw2 -p "test_coverage.py" -v
python individual/xiayuqi/hw2/audit_coverage.py
```

The baseline must already exist at `local/baseline/` beneath this individual
folder. The audit verifies all four CSV SHA-256 values and the full saved
protocol hash before using the exact saved cohort. It does not rerun or
overwrite baseline artifacts. Python 3.13.14 was used for this audit.

## Population and fixed candidates

100 deterministic warm users, 767 eligible assets, exactly 50 ordered candidates
per user. Cutoff: 2021-06-01; truth window: [2021-06-01, 2021-07-01).
Repeat purchases are allowed. There are 11 nonempty-truth users and 89 empty-truth
users. Truth contains distinct eligible purchased assets per user, not transaction
counts. Negative transaction IDs are excluded and exact duplicate rows removed.

Protocol SHA-256:

```text
7d4a2c42b747dbb058afcfdc62d8339f19242a4c2c72c433f4926684df93ad3f
```

## Coverage results

Let `C_u` be the frozen 50 candidates and `T_u` all eligible future purchases.

| Diagnostic | Actual result |
| --- | ---: |
| Eligible positive user–asset pairs | 18 |
| Pairs present in candidates | 6 |
| Micro candidate recall: sum intersections / sum truth sizes | 0.3333333333 |
| Macro candidate recall over 11 nonempty users | 0.4242424242 |
| Nonempty users with at least one covered positive | 6 / 11 |
| Nonempty users with every positive covered | 4 / 11 |
| Nonempty users with no covered positives | 5 / 11 |

Recall is undefined for empty truth; those 89 users are excluded only from the
explicitly labeled macro recall. They remain in the primary nDCG mean with zero.

## Attainable Top-10 ceiling

Define `D(m) = sum_{r=1}^m 1/log2(r+1)` and:

```text
oracle_nDCG@10(u) = D(min(10, |C_u intersect T_u|)) / D(min(10, |T_u|))
```

Empty truth has ceiling zero. This is the exact attainable upper bound for a
reranker constrained to these candidates: place retrieved positives first and
fill remaining slots with unique candidates. The denominator includes positives
missed by retrieval. The audit constructs such a ranking for every user and
checks it against the unchanged instructor scorer. Labels are used to construct
this oracle only for evaluation, never as candidate or model inputs.

| Ranking diagnostic | All 100 users | 11 nonempty users |
| --- | ---: | ---: |
| Actual CBF nDCG@10, independently recomputed | 0.0201000117 | 0.1827273794 |
| Oracle attainable nDCG@10 | 0.0491574961 | 0.4468863278 |

The oracle can retrieve 6 positive pairs in its Top-10 lists in total. Its macro
recall@10 on nonempty users is 0.4242424242. Oracle rankings use future labels and
are not a deployable method or a measured LLM result. These ceilings constrain
this fixed CBF pool, not methods with a different candidate set.

## Temporal and correctness verification

- `historical_inputs()` accepts no labels and returns no truth. It builds Buy
  history strictly before the cutoff, as-of metadata strictly before the cutoff,
  and asset eligibility from metadata plus a positive earlier close price.
- `generate()` uses the unchanged instructor tokenization, CBF scoring, stable
  ordering, and popularity fallback. The regenerated cohort, full eligible set,
  and complete contexts equal the saved baseline artifacts exactly.
- A second full-data generation uses temporary CSVs with **all cutoff-day and
  later rows physically absent**, including future transactions, metadata,
  profiles, and prices. Cohort, inputs, ordered candidates and CBF rankings must
  remain identical. Temporary CSVs reside under ignored `local/` and are removed
  automatically when that check completes.
- Only after these candidate checks does `future_truth()` read labels for coverage
  and scoring. No label is passed into candidate generation or model inputs.
- Every candidate/history metadata timestamp is earlier than 2021-06-01. The
  latest eligible asset snapshot is 2021-05-26; the latest selected user snapshot
  is 2021-05-28. None of the 767 eligible assets lacks a category token.
- All 100 independently computed CBF scores, truth counts, and ordered Top-10
  predictions agree with the saved baseline; each is below its candidate ceiling.
- As-of validity is verified against recorded timestamps. Actual publication
  times and model-pretraining contamination are not established by this check.

### Tests

Ten audit tests passed (final run: 0.122 seconds): partial-coverage denominator,
Top-10 cap with more than ten positives, empty and uncovered truth, independent
rank discounts, cutoff-day Buy as truth rather than history, exclusive window end,
future-row mutation invariance, unavailable/future-only metadata and prices,
missing category without future backfill, physical removal of future rows, and
label deduplication/initial-position exclusion. These are additional to the 58
instructor tests previously passed. The final full-data audit, including physical
future-row removal, took 12.758814 seconds internally measured wall time. No audit
or test errors occurred.

## Personal verification artifacts

- `coverage-summary.json`: aggregate figures, checks, full hash, exact interpreter,
  command, and elapsed audit time; no user IDs or per-user predictions.
- `local/coverage-per-user.jsonl`: all 100 users' candidate IDs, eligible truth,
  coverage, CBF ranks and explicit nDCG terms, plus evaluation-only oracle rankings.
- `local/verification-example.json`: one real partial-coverage case with all 50
  ordered candidate IDs, eligible future purchases, source transaction IDs/dates
  and CSV record numbers, Top-10 scoring terms, and oracle calculation.

The chosen example is selected using outcomes for explanation only; it does not
change the cohort, candidates, model inputs, or aggregate metrics. Its CBF hit is
at rank 6: `DCG = 1/log2(7) = 0.3562071871080222`; six eligible positives give
`IDCG = 3.304666305987414`; nDCG is `0.10778915452451095`. Only one positive is in
the pool, so moving it to rank 1 attains `1/IDCG = 0.3026024134988135`.

All user-level artifacts remain Git-ignored. The tests and audit were executed
by the AI agent; Xia Yuqi should inspect the source records and calculation
personally before claiming personal verification in the individual report.
