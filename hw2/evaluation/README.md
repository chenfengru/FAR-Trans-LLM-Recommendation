# Evaluation module — planned work

Proposed lead: Yuqi; Chen independently verifies at least one user.

- Run all four original teacher baselines without modifying them.
- Verify identical complete `protocol_hash`, users, cutoffs, eligibility and frozen candidate pools across custom runs.
- Compare six conditions in the final table: four provided baselines, our deterministic control and the actual LLM intervention.
- Report all-100 and nonempty-future-purchase nDCG@10 separately to four decimals; include users, nonempty user count, runtime and failures.
- Label whole-run runtime if per-method timing has not been measured; retain full protocol hashes locally.
- Manually verify one user's candidate IDs, relevant future purchases and nDCG calculation.
- Do not drop empty-truth users or interpret predicted purchases as investment profitability.

No metrics or completed experiment claims are present in this scaffold.
