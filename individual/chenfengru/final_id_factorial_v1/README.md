# G2 Stage 1: ID binding × row position

Pure transformation, scheduling and saved-response analysis for [the pinned
protocol](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/blob/7313ff96e3bac683eade50f334eeef073344ddd5/docs/final-id-factorial-c2-plan-2026-12-08.md).
This is a new feature-only renderer. A0 prompt-byte equivalence has not been
established.

- Build each `Case` with its user ID, canonical 50-asset pool and exact three
  Control feature values keyed by asset. `schedule` takes the authenticated
  first 50 users in frozen order. Source selection and authentication belong
  to a later input adapter.
- Baseline permutations use V1 hash domains and seeds. Alternate sort keys
  hash canonical UTF-8 JSON with LF, as
  `[g2-feature-only-factorial-v1, domain, seed, user, asset]`,
  with domains `alternate-alias` and `alternate-display`, then break ties
  by asset ID. Identical whole permutations fail. The repeat shares the same
  condition object and prompt hash while retaining a distinct route ID.
- A future runner supplies one `Attempt` per route, with an explicit
  `not_started` status for routes never attempted. The frozen Stage 1 plan
  is Free-form. Condition descriptors contain no decoder controls.
- `analyze` produces only aggregates. It requires strict projection,
  native EOS/stop and a completed status for acceptance. Primary metrics
  use complete quartets. Edge summaries include their own both-valid
  denominators and each pair's mean common-asset rank movement, averaged
  across pairs with common assets. Intervals use paired resamples of
  complete users and linearly interpolated percentile endpoints.
  Selected row means are descriptive. A single fixed permutation per
  factor limits generalization.

Run the invented tests:

```sh
python3 -B -m unittest individual.chenfengru.final_id_factorial_v1.test_factorial -v
```

Later gates are the authenticated three-feature May50 handoff, exact
renderer and profile review, tokenizer preflight and separate execution
authorization. Stage 2 requires its own approval.
