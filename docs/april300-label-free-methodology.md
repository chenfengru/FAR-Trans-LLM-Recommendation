# April300 label-free analysis

This module checks the previously sealed April300 input and output artifacts
locally. It requires no model, package installation, or outcome data. It
uses the independent saved-native evaluator and keeps experiment sources and
parameters unchanged.

## Running locally

Use the existing unoptimized CPython environment and a fresh hash seed from
the repository root. The command discovers the original private packet and
sealed run from the registered worktrees. Each invocation creates a new,
owner-only Git-ignored output directory.

```sh
PYTHONHASHSEED=0 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
  python3 -B -m hw3.analysis.april300_label_free
```

Use `--test-log` to attach the saved synthetic test log. The optional log
can include one `TEST_RESULT ` line followed by a JSON object per executed
suite with keys `group` (`new` or `existing`), `python`, `tests`, `failures`,
`errors`, and `skipped`. This preserves the actual test counts in the report.

The process requires the original input, native export, normalized export,
and audit receipt checksums. It verifies each entry in the final receipt
inventory and runs the independent saved-native auditor read-only. The
Journal inventory SHA-256 is the digest of canonical JSON mapping each
run-relative event path to the event file's SHA-256. The recovery check binds
the original pending A1 spool, its single error seal, and the first newly
reserved slot. Original artifact and source hashes are checked again before
output is written. The process blocks model imports, sockets, model and
outcome file access, and writes outside the new output directory.

## Populations and interpretation

All 300 paired users contribute to raw validity and the two-sided exact
McNemar test. Operational status, native completeness, raw validity,
and Control fallback are recorded independently. The interrupted A1
reservation contributes to invalidity as an operational failure.

The ranking analysis uses both-raw-valid users after independently mapping
each arm's aliases back to original asset IDs. It reports overlap divided
by ten, complete order and first-position agreement, equal-position counts,
and separate Top10 entry/exit counts. In each pair, rank movement includes
only shared assets. Its signed difference is A1 minus A0 in one-based ranks
so positive values indicate a later position. The descriptive movement
histograms are asset counts. The report also gives a user-weighted mean of
per-user mean absolute movement among users with shared assets.

The all-user Control-fallback comparison is descriptive sensitivity evidence.
The frozen design uses one A1 permutation. Ranking differences document
binding sensitivity for this setup. Future outcomes are needed to compare
recommendation accuracy. The analysis does not evaluate relevance.

The Chinese report and JSON summary contain aggregate counts only. The
per-user file, original evidence and generated receipts stay in private,
ignored outputs. The analysis source, synthetic tests and methodology are
the material intended for review.
