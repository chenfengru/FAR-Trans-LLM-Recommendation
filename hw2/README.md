# Homework 2 — scaffold only

This PR adds **directory responsibilities and the instructor Starter**, not a working student model or measured results. Plan changes are in a **separate** draft PR: [Homework 2 implementation plan, draft PR #6](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/6).

## Directories

- `ranking/` — historical feature builder and own deterministic ranker (Chen proposes to lead)
- `inference/` — genuine open-weight LLM calls, fixed zero-shot prompt and logged output validation
- `evaluation/` — protocol-hash checks, six-method report table, paired comparison and personal verification (Xia proposes to lead)
- `tests/` — new student tests on synthetic inputs and strict time boundaries
- `../third_party/teacher_far_trans/` — untouched, commit-pinned instructor Starter with four official baselines

## Baseline command from repository root

```bash
python3 -m unittest discover -s third_party/teacher_far_trans -p 'test_*.py' -v
python3 third_party/teacher_far_trans/starter.py run \
  --data-dir data \
  --output-dir outputs/hw2/baseline
```

Use the Starter default 100 users and CBF top-50 candidate policy before changing any experiment parameters. Four provided baseline method names are `popularity`, `cbf`, `latest_buy`, `latest_buy_or_sell`.

Later, use `rerank(context, candidate_ids)` for our deterministic plugin; for LLM, run real inference and feed results through the Starter `--stage ranker --responses` interface. The Starter does **not** allow `--plugin` and `--responses` together. Both methods need the same frozen candidate IDs and three-feature manifest. Do **not** pass extra profile/asset-name fields to one arm only.

Generated contexts, predictions, customer IDs, raw prompts/responses, AI session logs, model weights and local results should be kept in Git-ignored local folders. No empty placeholder Python modules are added, to avoid confusing unfinished methods with working implementations.
