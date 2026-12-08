# G1 matched retrieval × ranking ablation

G1 extends frozen G0 without altering G0 source or outputs. It verifies the exact
G0 aggregate SHA and all recorded source pins before and after historical execution,
and reconstructs all G0 aggregate metrics and private Top10 list agreement.

```sh
python3 -B -m unittest discover -s final/development/g0/tests -v
python3 -B -m unittest discover -s final/development/g1/tests -v
python3 -B -m final.development.g1.audit \
  --data-dir <existing-raw-data> --official-package <existing-official-zip> \
  --g0-aggregate <frozen-g0-aggregate.json> --output <new-private-directory>
```

Run invented tests before historical data. Uses standard library only. No official
cohort, saved official scores, A0 files, inference or training. G0's reader gates
September-onward rows by timestamp before using identities/types. Full raw bytes
are hashed for provenance. All feature/history consumers are strictly pre-cutoff;
only development targets within each 60-day window enter metrics. Reuse the G0
March/May/July windows, as-of universes, deduplication, reconstructed-position
exclusions, repeats, full-universe binary IDCG and empty-truth zero convention.

Matrix: Popularity50, original token-CBF50, Recent-Buy50 and unchanged G0 Union50
(round-robin CBF/recent/repeat, deterministic deduplication), each ranked by:

1. Frozen **three-feature Control**, named explicitly to distinguish it from G0's
   token-vector CBF. Score = min(prior buys,3)/3 + category affinity + pool-normalized
   popularity. Reuses the unchanged integer scorer in hw2/ranking/scoring.py.
   Ratios use frozen exact half-even six-decimal arithmetic. Category conflicts
   at latest pre-cutoff timestamp are unknown; no backfill. Unknown buys stay in
   the affinity denominator. Tie order is the original order of each pool.
2. Latest eligible historical Buy day descending, asset ID ascending; if fewer
   than ten eligible past purchases in the pool, fill by distinct-buyer historical
   popularity descending, asset ID ascending. Fill and ranking stay inside pool.

Unrestricted official-style Latest Buy is a separate full-universe 10-output
reference. Compare restricted/unrestricted under the identical Latest Buy rule;
do not interpret differences to three-feature Control as pure retrieval effects.
Pool-relative normalization and pool tie order can change with pool membership,
so fixed-rule retrieval comparisons do not promise fixed numerical asset scores.

Both rankers receive the same ordered pool; membership, feature alignment, 50-slot
budget and valid Top10 are checked per user. Source composition reports historical
purchase membership and deterministic first admission, including recent/repeat
popularity fill. Overlapping source lists are not exclusive causal explanations.

Only private aggregate.json and REPORT.md are created, refusing existing outputs.
JSON includes all/nonempty nDCG, macro-all/macro-nonempty/micro recall, oracle upper
bounds using matched denominators, counts, coverage, pair checks, source composition,
ranking-only and retrieval-only deltas, and exact integrity pins. Private comparisons
serialize aggregate agreement counts only. July is reused/exposed development
validation; no significance or official benchmark improvement is claimed.
