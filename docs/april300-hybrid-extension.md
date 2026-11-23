# April300 deterministic feature and hybrid extension

This is a post-hoc exploratory extension of the historical April300 study. The
original protocol, predictions and evaluation stay on their reviewed commits and
in their original owner-only output directories. The extension reuses saved A0
predictions and the original private normalized April truth under separately
recorded authorization. It makes zero model calls and accesses no final course
evaluation data.

## Fixed variants

- Feature ablations use the frozen six-decimal feature rows and the original
  deterministic Control scorer. Full Control, No Buy Count, No Category Affinity,
  No Popularity, Buy Count Only and Popularity Only share the original Top50
  and candidate-index tie rule. Each omitted contribution is set to zero on a
  temporary copy. This is a deterministic-ranker feature ablation.
- Control-protected and Starter Latest-Buy-Top50-protected hybrids each use the
  grid `k ∈ {0, 3, 5, 10}`. Take that many assets from the protected ranking,
  append unique saved A0 assets in order, then fill from the protected ranking
  if necessary. `k=0` reproduces A0 exactly. `k=10` reproduces the corresponding
  protected baseline exactly. A full, validated A0 Top10 always has enough
  distinct eligible items to finish the merge. The saved Starter Top10 is
  sufficient, and no Starter CSV or candidate reconstruction is needed.
- Agreement gating has a synthetic-only grid of `3, 5, 7` shared Top10 assets.
  Choose A0 only when its overlap count strictly exceeds the threshold.
  Evaluating or selecting the thresholds requires separate development-scope
  authorization. The April outcomes are outside this optional gate's scope.

## Reproduce with approved local evidence

Use the clean extension checkout based on PR #28. Run the new extension tests
and related existing synthetic suites under both CPython 3.10.11 and 3.12.12.
Record each suite's result as a JSON line prefixed with `EXTENSION_TEST_RESULT `
with the exact commit in `revision`, runtime in `python`, suite in `group`
(`extension` or `related`), and `tests`, `failures`, `errors`, `skipped`.
The execution receipt binds the actual test log to the source revision.

```sh
PYTHONHASHSEED=0 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
  python3.10 -B -m hw3.analysis.april300_extension_runner --execute-authorized \
  --authorization-file /private/path/to/recorded-task.txt \
  --test-log /private/path/to/test-log.txt --test-log-sha256 '<recorded SHA-256>'
```

The entry point checks the specific local authorization document, original source
hashes, exact frozen run and saved baseline. The original CSV SHA-256 pins are
bound by the previous run's verified receipt. This extension does not reopen
those CSVs. It writes the complete variant plan and new predictions to a fresh
owner-only ignored directory, then independently rechecks the saved original
run and source pins. Only after verifying the on-disk prediction seal does it
open the exact original normalized truth and aggregate summary. It uses the
saved, hash-verified prediction lists for scoring and checks the seal again
before writing results. Original outputs are read-only.

The scorer uses the unchanged independent nDCG@10 implementation with full
eligible-truth IDCG. It reports 300 paired users and the same 48 nonempty-truth
users, the paired mean and distribution versus both original Control and A0,
and the matching traditional baseline for each hybrid. The report separates
changes in membership, order and position from changes in accuracy and measures
the distance to the original Top50 oracle. Deterministic diagnostic cases use
the first matching user in frozen order. No new significance tests or
hyperparameter selection use the observed April outcomes.

Review the evaluated methods alongside the original A1 and unrestricted Latest
Buy aggregates. Only the corresponding classical baseline can establish an
observed improvement for its hybrid. Prospective validation requires a separately
authorized development or evaluation split. All real results, diagnostic cases
and new ranking lists stay in ignored local outputs.
