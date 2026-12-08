# Independent G0/G1 source review

2 December 2026. Scope: source inspection and synthetic-only independent execution; no historical dataset/labels, training, model calls, official scoring, PR approval or merge.

## Exact reviewed revisions

- G0 PR #40: fb73d3219462f6074e40c7853f66ac5f26e05765.
- G1 PR #41: 8b196d23a448b2c83c575fe6cdd88b2e26330813; stacked on #40.
- Dependencies extracted byte-exact from main ecf6626a4fff5e08a24d2051b4dcfa64b09e96e8: teacher starter SHA-256 c19b21adeb824737d09835fb5b8818e2d310fee83e5af909eaf8897ea1705b24; integer scorer SHA-256 bd530100271e4f7f3f46f8646b0e2f2fe068fff6c895b278a5d02e00700fde0b.
- Isolated snapshot under ignored outputs/g0-g1-independent-source-review-20261202. Current worktree/source branches preserved. No applicable local or remote AGENTS.md was found in the prior/current project inventory.

## Findings and disposition

No blocking implementation defect was identified in the requested date, retrieval, feature-normalization, tie, or metric logic. This is bounded source/test evidence, not acceptance of the historical aggregate results or authorization for G2.

### G0 reviewed invariants

- Global reader drops September-1-or-later rows based on timestamp before downstream identity/type/numeric consumers. Raw-byte hashing and CSV decoding still see the source bytes; this does not mean the source file itself contains no official-window rows.
- Strict pre-cutoff metadata, profiles, positive-price eligibility and Buy history; distinct eligible targets in [cutoff, cutoff+60 days). Exact-row deduplication precedes negative transaction-ID exclusion; repeat buys remain targets.
- March/May/July cutoffs end exclusively April 30/June 30/August 30. Training-development target windows finish before July; July target window finishes before September. Cohorts are dependent and already-exposed development evidence.
- Recent/Repeat pools use history prefixes plus deterministic popularity fill; Union is deduplicated round-robin with fixed 50-slot budget. Cold CBF uses popularity. Common full-universe CBF scores/order are restricted to each pool.
- Full eligible truth determines oracle IDCG and achieved nDCG; empty-truth users remain in the primary mean. Latest Buy's 10-output reference is not a matched-budget 50-pool retrieval arm.

### G1 reviewed invariants

- Identical ordered pool is supplied to three-feature Control and restricted Latest Buy for each pair. Explicit checks enforce pool budget, membership, feature alignment, no mutation and valid unique Top10.
- Category snapshots are strictly pre-cutoff; conflicting latest categories become unknown. Unknown-category buys remain in the affinity denominator. Missing categories receive zero affinity.
- Distinct-buyer popularity is cutoff-global but divided by the maximum inside the particular pool. Ratios use exact half-even six-decimal arithmetic; Control uses the existing integer scorer and original pool order for ties.
- Restricted Latest Buy uses last eligible Buy day descending, asset ID ascending, then in-pool popularity fill; unrestricted reference uses the same rule.
- Retrieval metrics are checked equal between rankers on a fixed pool. G0 summaries are separately reconstructed and compared; G0 token-CBF and G1 three-feature Control are correctly distinguished.

## Nonblocking evidence and interpretation gaps

1. G1 historical replay requires the exact private G0 aggregate SHA-256 003b76b696c89d51ac5b238b9174402e526deb8dae5a7634db24889f21b1c96b and historical source map. The source-only PRs do not deliver it. Request the original aggregate and original G1 summary via an agreed private channel before claiming independent historical reproduction; do not generate a substitute or weaken pins.
2. Full-cohort historical run/integrity paths were not exercised here. Existing synthetic tests mostly cover helpers and policy arithmetic. No claim is made that reported July metrics or 116,300 paired checks were independently reproduced.
3. Pool-relative normalization and pool-order tie breaks change with retrieval. Retrieval comparisons fix the algorithm, not each asset's numerical score. The supplied README/report already discloses this; preserve it in the paper.
4. Recent-Buy50 contains substantial popularity fill. Keep prefix/fill composition and avoid attributing all coverage improvement solely to recency. G0/G1 results cannot be compared directly to the official 500-user scores.
5. Exact runtime/hash seed matters for the inherited float/set-based CBF implementation. Historical runtime evidence should be retained; the current synthetic test is not a cross-runtime parity certification. A supplementary invented example produced equal orders for hash seeds 0 through 9 on Python 3.13.14; this is one case, not a determinism proof.
6. PR #39 contains historical statements that G0/G1 source is not yet pushed. Source delivery is now complete in #40/#41; update coordination status without rewriting historical evidence.

## Independent synthetic tests

Windows Python 3.13.14; PYTHONHASHSEED=0; PYTHONDONTWRITEBYTECODE=1; python -B.

- python -B -m unittest discover -s final/development/g0/tests -v: 9/9 PASS, 0 failures/errors/skips, 0.010 s.
- Then python -B -m unittest discover -s final/development/g1/tests -v: 8/8 PASS, 0 failures/errors/skips, 0.002 s.

No dependency installation or dataset access. Separate inherited-CBF hash-seed diagnostic used invented assets only.

## Scope and next decision

G2 acceptance is not implied. A reasonable bounded proposal is source/protocol review first, then a predeclared deterministic recency/frequency rule on fixed candidates if separately agreed. LightGBM remains optional; no new training or private-label reads performed. ID factorial is a separate proposed protocol and MLX task, not part of this review.

## Deadline check

The locally supplied FKN_Final_Defence_Instructions.md still states team submission on 1 December 2026, 18:00 MSK. No updated teacher announcement was present in the inspected source. The 2 December 17:00 feedback plan and reported 15 December defence are different events; neither establishes an extended team-submission deadline. Request the written announcement covering team submission and defence separately, with exact time/time zone. Do not silently overwrite the official package.

AI-assisted source review and execution disclosed. This report was prepared locally; its subsequent publication does not broaden the reviewed scope or authorize G2 execution.
