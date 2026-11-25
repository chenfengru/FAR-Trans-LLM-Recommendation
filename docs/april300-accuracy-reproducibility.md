# April300 accuracy handoff and reproducibility

This worktree can verify sealed prediction evidence and run a complete
accuracy evaluation on generated synthetic fixtures. The current CLI accepts
no real CSV, truth or scoring arguments. The prior label-free implementation
and the frozen run stay on their original branches and in private storage.
[PR #26](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/26)

## Run locally

From the repository root, use the existing CPython 3.10.11 interpreter.
This also matches the historical input-generation runtime; use that exact
runtime for any separately authorized real CBF benchmark.

```sh
export PYTHONHASHSEED=0 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
python3 -B -m unittest discover -s hw3/tests -p 'test_april300_*.py' -v
python3 -B -m unittest -v hw3.tests.test_independent_eval hw3.tests.test_paired_statistics
python3 -B -m unittest discover -s third_party/teacher_far_trans -p test_starter.py -v
python3 -B -m hw3.analysis.april300_accuracy_handoff --synthetic
python3 -B -m hw3.analysis.april300_accuracy_handoff --verify-sealed
```

The synthetic demo writes a new private, ignored directory with its invented
CSV fixture, normalized synthetic truth, exact unrounded scores, per-user
synthetic case results, a four-decimal table, source hashes and SHA-256
manifest. Sealed verification reads only checksum-matched saved evidence
and writes an aggregate receipt to a different fresh private directory.
It verifies all 1,825 receipt entries, the canonical event inventory, and
all 600 saved attempts via the unchanged independent auditor. CLI runs use
an audit hook to deny network access, model imports, writes outside their
output, and CSV access outside the generated fixture. The tracked branch
contains only implementation, invented tests and documentation.

## Synthetic verification

On macOS arm64, CPython 3.10.11 and 3.12.12 each passed all 32 new tests,
34 existing independent evaluator/statistics tests and 58 original
Starter tests, with zero failures, errors or skips. The four-user demo
exercises all 12 methods, the full-truth IDCG hand calculation, and an
interrupted A1 Control fallback. A separate invented integration test
retains all 300 user pairs through scoring. Test logs and source checksums
remain local.

## Design

- **Truth.** Starter reconstructs binary eligible future Buy relevance in
  `[2021-04-01, 2021-05-01)`. The adapter checks the complete eligible
  universe, retains the frozen order and empty users, and binds the truth
  document to the original protocol hash and canonical inputs SHA-256.
- **Methods.** Use matched deterministic Control, frozen candidate order,
  and the two saved LLM arms with original Control fallback. Compare them
  with Popularity, CBF, Latest Buy, and Latest Buy or Sell, each unrestricted
  and constrained to the frozen Top50. Popularity counts distinct historical
  buyers, CBF evaluates the profiles using all eligible historical assets,
  and recency uses Starter ties and scope-specific popularity fill. The
  original Starter's method named Latest Buy or Sell actually considers
  every retained historical event kind; the adapter preserves that behavior.
- **Accuracy.** The independent evaluator computes binary nDCG at ten with
  full eligible-truth IDCG and keeps empty users at zero. Each method uses
  the same paired cohort and nonempty subset. Every score is also checked
  against the original Starter, to absolute tolerance 1e-12. The A1−A0
  percentile bootstrap uses paired users, B=10,000 and seed 20261121.
  Other contrasts have descriptive means, quartiles and sign counts.
- **Coverage and failures.** The Top50 oracle and cap apply only to
  constrained rankings. Coverage has macro and micro summaries.
  Each diagnostic category selects its first eligible example in frozen
  order, before rendering. Categories and examples can overlap. The
  private sidecar separates the score of the served ranking (possibly
  Control) from validity and operational status.

## Separate approval required for historical scoring

Stop after the synthetic suite and sealed prediction verification. To
continue later, obtain an explicit approval with this scope:

> I authorize local, read-only access to the checksum-pinned historical
> FAR-Trans CSVs for the frozen April300 cohort solely to construct eligible
> Buy truth in [2021-04-01, 2021-05-01) and score the already sealed predictions
> and planned baselines. Keep results private. The official final/hidden data,
> new inference, retries and modification of sealed artifacts remain excluded.

After approval, verify all four raw CSV sha256 values against the frozen
historical protocol before invoking the truth or baseline loaders. Record
the exact allowed source paths and check the cutoff, universe, cohort order,
and all sealed predictions. Run the authorized adapter once in a fresh
ignored directory and bind the canonical truth SHA to the frozen input,
manifest and output receipt. Use the pure in-memory `evaluate_accuracy`
handoff with the prevalidated prediction envelopes, then verify every
original file hash again. Keep the eight classical prediction sets, truth,
scores and private case records outside Git. This branch has intentionally
no command that opens real CSVs or scores saved real users.

The separate local `homework3.md` was unavailable in the checked worktrees.
The [paper-style draft](april300-hw3-report-draft.md) follows the requirements
supplied by the user and the checked course brief and Starter instructions.
Review actual PDF pagination after formatting and complete the individual
hand check before submission. The real AI-session export is the current
Codex conversation with its tool receipts. Prepare the actual platform
export later per the course instructions.
