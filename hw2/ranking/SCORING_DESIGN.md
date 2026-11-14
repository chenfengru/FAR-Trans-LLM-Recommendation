# Deterministic score — Chen's Homework 2 workstream

Use the instructor's fixed ordered CBF top-50 pool and Yuqi's shared, serialized
historical three-feature manifest. This code **does not build the feature manifest**,
read transactions/truth, invoke a model or change the candidate pool.

Mathematical score: `S(u,i) = min(b_ui,3)/3 + a_ui + p_i` (all weights = 1).

- `b_ui`: exact integer historical Buy count (the `min(3)` cap applies only in scoring)
- `a_ui`, `p_i`: Yuqi's proposed pre-cutoff six-decimal-quantized values, used as-is
- Sort by descending exact integer score `3_000_000 * S`.
- For exact ties, prefer the earlier **original CBF candidate position**.
- Return ten distinct IDs, with no future labels used in ranking.
- No scores are passed to the LLM; both arms share the **features**, not the rule.
- Run the paired control and LLM with one **identical full local protocol hash**.
  Mac LF and Windows CRLF input file hashes differ; build locally and verify.

## Run tests from repository root

`python3 -m unittest discover -s hw2/tests -p 'test_scoring.py' -v`

The tests use synthetic IDs only. They are **not** a 100-user run or nDCG result.
Yuqi's PR #9 is still under review: connect the plugin only after agreeing on the
shared builder's configurable local manifest/output paths.
