# Separately authorized April300 historical evaluation

The scoring entry point is `hw3.analysis.april300_authorized_accuracy`.
It is separate from PR #27's original synthetic and sealed-verification
commands and retains their code and source pins. It has no inference or
official evaluation mode. A run is scoped to the existing 300 users, 763
eligible assets, 600 sealed predictions, and eligible Buy truth on
`[2021-04-01, 2021-05-01)`.

The runner authenticates the exact author, account, timestamp and body digest
of the separate historical-scoring approval. Network use is limited to the
authenticated GitHub comment retrieval before the local audit guard.
[Owner approval record](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/27#issuecomment-7111799152)

## Gates and local reproduction

1. Use the exact reviewed clean checkout and Mac CPython 3.10.11 in a fresh
   process with `PYTHONHASHSEED=0`, `HF_HUB_OFFLINE=1` and
   `TRANSFORMERS_OFFLINE=1`.
2. Run the synthetic authorization/entry-point tests and the upstream
   synthetic suites. Save their actual log with one `AUTH_TEST_RESULT`
   JSON line containing `python`, `new_tests`, `total_tests`, `failures`,
   `errors`, `skipped` and `source_sha256`. The hash map comes from
   `source_checks()` on the exact tested sources. Failures, errors and skips
   must be zero.
3. From the repository root, use the same interpreter for the eligible
   historical run. The log path and its hash are private values from step 2.

```sh
PYTHONHASHSEED=0 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
  python3 -B -m hw3.analysis.april300_authorized_accuracy \
  --execute-authorized --test-log /absolute/private/test-log.txt \
  --test-log-sha256 '<exact recorded log SHA-256>'
```

The runner discovers the approved historical directory and sealed input
from existing worktrees. It validates the frozen protocol, raw four-file
SHA-256 pins, byte-equivalent Mac data provenance, expected test log, and
complete saved prediction inventory. It rejects other CSV paths. Starter
determines the authorized April truth with its original calendar-day,
deduplication, negative-ID and eligibility rules. The output truth keeps
the evaluator's exact v1 schema. A companion integrity receipt binds
its canonical bytes to the four source hashes, protocol and normalized
inputs. Before outputs are published, the original CSV hashes, saved
candidate/control and prediction checks, and source hashes are reverified.

## Interpretation and evidence handling

The main contrast is A0 minus matched Control. A1 minus A0 is the
single identifier-binding ablation. Both retain all 300 users and the
operational A1 fallback. The planned paired bootstrap uses 10,000
resamples and seed 20261121 for each population. The Top50 oracle uses
full eligible-truth IDCG and only bounds candidate-constrained methods.
All 12 methods are checked against the unchanged Starter scorer and
independent evaluator. Methods with no separately measured latency
have a null runtime rather than an inferred duration.

Prediction integrity and model execution provenance are distinct from
the historical evaluation. No new generation is performed. Results
address this historical window under the frozen setup. They do not
establish official Leaderboard scores, stock returns or a pristine
holdout. Inference, source CSVs, actual scores, user-level rankings,
truth, and the aggregate report update are kept in local owner-only
Git-ignored storage. No evaluation outputs belong in the Draft PR.
