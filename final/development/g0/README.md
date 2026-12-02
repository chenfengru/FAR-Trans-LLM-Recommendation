# G0: chronological development retrieval audit

Question: does the frozen CBF Top50 omit historical development positives, or is
most recoverable nDCG lost by ranking within that pool? No Qwen or training.

Freeze three independent snapshots: March 1, May 1 and July 1, 2021. Targets are
60 calendar days, end-exclusive: April 30, June 30 and August 30. March/May are
training-development observations; July is validation. No model is fitted here.
Source coverage preflight confirmed transactions from January 2018, targets through
the final week, and cutoff-specific eligible universes of 757, 764 and 774 assets.
Cohorts contain all as-of-known customers with at least one retained eligible past
Buy: 8,293, 10,178 and 10,604 users. No target-activity selection or official user list.

```sh
python3 -B -m unittest discover -s final/development/g0/tests -v
python3 -B -m final.development.g0.audit \
  --data-dir <existing-raw-data-directory> \
  --official-package <existing-FAR_Trans_FKN_Final.zip> \
  --output <new-private-directory>
```

Run synthetic tests before historical execution. Only standard-library code is
required. The output directory must not exist; it contains only aggregate.json
and REPORT.md, with private permissions. Never publish private paths/records.
There are no per-user predictions, truth sets or scores written to disk.

## Protocol and isolation

The supplied official starter and evaluator source members are byte-pinned. The
vendored starter is verified equivalent after CRLF/LF normalization. Reuse its
CBF content scoring, deterministic order, popularity and binary full-universe
nDCG. Never invoke its label-building loader or the official evaluator. The
reader opens only four raw sources: transactions, asset information, customer
information and closing prices. The completed A0 root, saved official scores,
benchmark metrics and official cohort files are not inputs.

All raw bytes are hashed to pin exact inputs. CSV fields must be decoded to locate
timestamp, but rows dated September 1 or later are discarded before consuming
identity, asset, event type, amounts or features. Thus official-window records are
not used as labels. At each cutoff, metadata/profile snapshots and prices are
strictly earlier; eligible assets have latest metadata and any positive earlier
price, exactly as the official starter. Exact full-row duplicates and negative-ID
reconstructed positions are removed. Target truth is distinct eligible Buy assets
in [cutoff, cutoff+60 days); historically purchased assets remain eligible/relevant.

## Predeclared comparisons

All pools have exactly 50 unique eligible assets:

- CBF50: unmodified original normalized token-vector CBF, count-weighted Buy
  profile, lexical ties, popularity fallback for zero content scores.
- Recent-Buy50: descending last historical Buy day, lexical ties, then full-universe
  popularity fill. This includes single and repeated historical purchases.
- Repeat-Buy50: descending historical Buy count, descending last Buy day, lexical
  ties, then popularity fill. No fitted weights or search.
- Union50: round-robin CBF, Recent-Buy50, Repeat-Buy50, skipping duplicates until
  50 slots. This changes composition, not budget. Prefix order is only allocation.

Oracle nDCG measures each pool's best possible ranking, with IDCG over all eligible
truth including outside-pool positives. Candidate recall is macro-all (empty=0),
macro-nonempty and micro. Ranking coverage means ten distinct eligible outputs;
truth-hit coverage is separately reported. Every 50-slot pool is ranked with the
same original full-universe CBF score order restricted to that pool, isolating pool
membership from the scoring rule. End-to-end Latest Buy is an additional ten-slot
reference with its original recency/popularity ranking. Its ten-slot oracle and
recall are not matched-budget retrieval comparisons.

## Interpretation limits and next gate

Report all-user nDCG (empty truth zero) and nonempty nDCG, coverage, candidate
counts and cohort/universe hashes. Cross-window cohorts are dependent; cohort and
asset-universe drift prevent interpreting differences between dates as causal.
Oracle-minus-CBF is within-pool ranking headroom; nonempty-user fraction minus
oracle is outside-pool retrieval loss. Neither guarantees a learnable improvement.
No confidence/power claim follows from raw cohort counts. Do not train LambdaMART
until this audit is reviewed. Increasing pool budget was not tested in G0.
