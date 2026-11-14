# Pinned instructor reference: tests and three-user prepare-only parity

This is the historical prepare-only check. Its feature-interface discussion is
**proposed, not agreed team policy**. Subsequent authored implementations and
historical affected counts are in `feature_prompt.py` and
[FEATURE_MANIFEST_PROPOSAL.md](FEATURE_MANIFEST_PROPOSAL.md); neither is an
executed deterministic-control or LLM experiment.

## Scope and result

Pinned instructor revision: `f6850861ea20a51e1fb018ee4e5f840c2ac759e0`.
No dependencies were installed, no model was downloaded/loaded, and no real
generation/inference occurred. Prepared prompts are inspection artifacts, not
measured model results. Existing baseline/coverage/evaluation result files are
protected by before/after hashes. Instructor source is not modified.

The source is a detached, sparse checkout at:

```text
local/instructor-reference-f6850861ea20a51e1fb018ee4e5f840c2ac759e0/
```

All paths in this note are beneath `individual/xiayuqi/hw2/` unless stated
otherwise. The sparse checkout includes `project/far-trans-llm/` and the sibling
`project/far-trans/` needed by an upstream test. That sibling's `starter.py` is
byte-identical to our `third_party/teacher_far_trans/starter.py`. The actual
prepare-only command explicitly uses our `third_party/` Starter and root `data/`.

## Reproducible commands

From the Session 2 worktree root, on first preparation:

```powershell
python individual/xiayuqi/hw2/check_instructor_prepare.py all
```

The script clones source only, checks out the exact revision, runs the reference
tests, and prepares three users only if tests pass. It refuses to overwrite the
prepared output directory. Recheck existing artifacts without re-preparing:

```powershell
python individual/xiayuqi/hw2/check_instructor_prepare.py check
```

Actual child test command, with working directory equal to the pinned
`project/far-trans-llm/` directory:

```powershell
python -m unittest discover -s . -p "test_*.py" -v
```

The prepare command below is shown with repository-relative paths; the recorded
execution uses equivalent absolute paths for the script, Starter, data and output:

```powershell
python individual/xiayuqi/hw2/local/instructor-reference-f6850861ea20a51e1fb018ee4e5f840c2ac759e0/project/far-trans-llm/ranker.py --starter-dir third_party/teacher_far_trans --data-dir data --output-dir individual/xiayuqi/hw2/local/instructor-prepare-check/prepared-three --max-users 3 --candidate-count 50 --model Qwen/Qwen3-1.7B --revision 70d244cc86ccca08cf5af4e1e306ecf908b1ad5e --prepare-only
```

The required model/revision arguments are labels for this command's CLI only:
the prepare-only branch returns before constructing the runtime/generator.
`--allow-download` is not supplied. No encoder experiment is executed.

## Executed checks

- Python 3.13.14.
- **26 upstream tests passed** (8 encoder + 18 ranker): suite time 0.207 s,
  measured test subprocess wall time 0.631458 s; exit code 0.
- These tests use arithmetic fixtures, fake generators, parsing, temporal checks,
  and CLI help. Fake-generator test outputs are not model inference/results.
- Three-user prepare-only subprocess: **5.858795 s**, exit code 0. This is prompt
  preparation time, not inference or recommendation-performance timing.
- Exactly one output file, `ranker_prompts.jsonl`, containing three records marked
  `stage=prepare_only_no_inference`. No predictions, metrics, generations or model
  cache were produced in the prepared-output directory.
- **Zero mismatches** for IDs, user order, full historical contexts, eligible asset
  membership/order, candidate membership/order, and prompt candidate presentation.
- The three users are the frozen protocol's positions 0, 1, 2 in order; each has
  the same 767 eligible assets and 50 CBF candidates as its original saved context.
- All four source CSV hashes match the frozen protocol. Historical-only cohort
  regeneration reproduces all 100 frozen users before comparing the three users.
- Prompt recent events and known metadata timestamps are strictly pre-cutoff.
- The inspection process imports neither torch nor transformers. Source remains
  clean at the pinned commit; original Starter and existing results stay unchanged.

Frozen 100-user protocol SHA-256:

```text
7d4a2c42b747dbb058afcfdc62d8339f19242a4c2c72c433f4926684df93ad3f
```

## Actual instructor payload versus the intended feature-only payload

The prepared instructor JSON contains `cutoff_exclusive`, `profile_as_of_cutoff`,
`buy_history_counts`, `recent_buy_events_oldest_to_newest`, `most_recent_buy`,
`chronology_note`, `candidate_assets`, and `repeat_purchases_allowed`.

Extra information relative to our intended candidate-row comparison includes:

- Customer type, risk level and investment capacity/statuses, plus profile date.
- Asset name, category/subcategory, sector/industry, market and metadata date for
  historical and candidate assets.
- Counts across the full historical purchased-asset list, rather than only each
  candidate's prior Buy count.
- Up to 15 dated recent Buy events, repeat events, explicit latest Buy, and recency
  and day-level tie information.

The upstream prompt does not directly provide our precomputed category-affinity
and normalized-popularity values. Removing extra fields alone would not construct
the intended three-feature input. No feature values were invented in this check.

## Exact interface for the smallest subsequent change

Proposed student-owned function (not implemented or executed in this step):

```python
build_feature_prompt(candidate_ids: list[str], feature_rows: list[dict]) -> str
```

Contract:

1. `candidate_ids` contains the frozen 50 distinct original IDs in CBF order.
2. `feature_rows` has exactly 50 rows in that same order; each row has exactly:
   `candidate_id: str`, `prior_asset_buys: int`, `category_affinity: float`, and
   `normalized_popularity: float`. Reject extra/missing fields, changed order/IDs,
   booleans-as-numbers, negative counts, nonfinite values, or affinities/popularity
   outside [0, 1].
3. Numerical definitions are proposed in the working plan: retained pre-cutoff Buy count for
   this user/asset; share of the user's pre-cutoff Buy rows in the as-of category;
   and distinct pre-cutoff buyers normalized by the maximum in the frozen pool.
   Use the same unambiguous as-of-category and zero/missing policies in both arms.
   Once precision is agreed, serialize the feature values once and have both
   consumers read those exact values; do not independently round/recompute them.
4. Prompt text consists of fixed instructions explaining those features and a
   JSON array of those rows only. No profile, name, raw category/sector/market,
   metadata timestamp, raw history, recency, truth, or extra per-user fields.
5. The proposed deterministic score would consume the same rows:
   `min(prior_asset_buys, 3)/3 + category_affinity + normalized_popularity`, with
   frozen candidate-order tie-breaking. The LLM returns a JSON array of exactly
   ten unique IDs from `candidate_ids`; existing upstream `parse_ranking()` can
   validate it unchanged.
6. Keep `user_id`, full protocol hash, ordered candidate/feature hashes, and model
   settings in a local request envelope, outside the model prompt. The eventual
   Starter response envelope remains `user_id`, `stage="ranker"`, `protocol_hash`,
   and `ranked_ids`.

The smallest next change is this student-owned prompt builder plus an adapter
passing its prompt to the pinned runtime, reusing parsing/logging and the existing
Starter response route. First implement/freeze the shared historical feature
manifest for both rankers; do not modify the instructor's rich-payload builder.
Information parity is not yet established merely because candidate parity passed.

## Artifact locations and attribution

- Shareable aggregate check metadata: `instructor-prepare-summary.json`.
- Ignored raw source: `local/instructor-reference-<revision>/`.
- Ignored prompts: `local/instructor-prepare-check/prepared-three/ranker_prompts.jsonl`.
- Ignored full IDs, eligible sets and candidate arrays:
  `local/instructor-prepare-check/three-user-comparison.json`.
- Ignored exact commands/timings and logs: `local/instructor-prepare-check/`.

The AI agent performed these automated checks. Xia Yuqi's personal result
verification remains pending. Deterministic-control and LLM experiments remain
not run; no new performance result is claimed.
