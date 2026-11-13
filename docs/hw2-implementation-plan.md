# Homework 2 — Implementation Plan

**Project:** Lightweight Zero-Shot LLM-Based Financial Asset Reranking on FAR-Trans  
**Team:** Chen Fengru and Xia Yuqi  
**Date:** 13 November 2026  
**Status:** Proposed Session 2 implementation plan; awaiting Yuqi's review. No model runs claimed.

## 1. Research Question and continuity

For eligible FAR-Trans investors, does a frozen zero-shot LLM reranker improve future-purchase nDCG@10 compared with a deterministic history-and-popularity ranker when both use identical candidate assets and pre-cutoff features?

The primary question remains unchanged from Session 1. Homework 2 requires implementing the intervention, running an actual open-weight model and comparing results; a proposal or exported prompt alone is insufficient.

**Explicit changes from the provisional Session 1 design:**
- Homework 2 uses the instructor's fixed teaching protocol (100 sampled warm users, cutoff 2021-06-01, 30-day future window), not an illustrative 2022 cutoff or a provisional 200-user sample.
- The ranker-only candidate pool is the instructor Starter's **CBF top 50**, not our earlier popularity top 20. The deterministic and LLM ranking conditions must share these 50 candidates in the same order.
- All **four provided baselines** remain mandatory, alongside our deterministic control and the proposed LLM intervention.
- Real LLM execution and verified results move forward to Homework 2 instead of being deferred to Session 3.
- These are teaching settings and do not assert the final project benchmark protocol.

## 2. Fixed Homework 2 Protocol

| Setting | Value |
| --- | --- |
| Evaluated users | Starter's deterministic 100-user warm cohort with purchase history |
| Cutoff | 2021-06-01 |
| Evaluation horizon | Following 30 days (end exclusive in Starter) |
| Repeated purchases | Allowed; do not use `--exclude-seen` |
| Empty future-purchase truth | nDCG@10 = 0 in all-user mean |
| Primary metric | Mean purchase nDCG@10 across all 100 users |
| Additional metric | Mean nDCG@10 among users with nonempty truth; also report count |
| Reference nonempty count | 11/100 in instructor's README; confirm in our own run |
| Ranker candidate count | Starter default: 50 |
| Ranker candidate retrieval | Instructor's CBF top-50 pool, unchanged |
| Recommendation output | 10 distinct eligible asset IDs |
| Protocol checks | Match users, cutoff, horizon, eligibility and full `protocol_hash` |

Do not remove hard users, failed outputs or users with empty future-purchase truth. The full hash belongs in experiment artifacts; the PDF can show a shortened reference.

## 3. Required Instructor Baselines

Run the **unmodified** instructor Starter implementations:
1. Popularity — distinct historical buyers;
2. CBF — content-based historical purchase similarity;
3. Latest Buy — recent past Buy interactions;
4. Latest Buy or Sell — recent past transaction events (Sell is not a dislike).

We will pin the instructor's upstream repository revision `51337032503c56e3a28ef646a24aa016782e1bd3`. A copied identity `extensions.py` is an example, **not** an LLM model.

Our own deterministic history-and-popularity rule is an **additional control** and does not replace any of the four required baselines.

## 4. Primary Controlled Experiment

We will implement two additional rankings over the **same frozen per-user CBF candidates**.

### A. Deterministic control

For user \(u\) and candidate asset \(i\):

\[
S(u,i)=\frac{\min(b_{ui},3)}{3}+a_{ui}+p_i.
\]

Here:
- \(b_{ui}\): number of prior user Buy transactions for that asset;
- \(a_{ui}\): fraction of user's prior Buy transactions in that candidate's point-in-time category;
- \(p_i\): distinct pre-cutoff buyer count, normalized within the frozen candidate pool.

Use data strictly before cutoff \(T\), the Starter's exclusion and eligibility rules, and the latest unambiguous asset metadata before \(T\). Freeze missing-data conventions, scoring precision, equal weights, and a deterministic candidate-order tie-break. These weights are provisional; they are not a tuned result. The homework permits repeat recommendations, so historical prior buys are not automatically zero.

### B. Frozen zero-shot LLM reranker

Choose a publicly available **open-weight** instruction model. Record model repository, exact revision/hash, code, prompts, dependencies, generation settings, hardware, elapsed runtime and inference failures.

The model must receive **exactly the same 50 candidate IDs and numerical feature rows** that are used by the deterministic control, and output ten unique ranked IDs. No task-specific fine-tuning, additional investor profile features, future purchases, or post-cutoff metadata.

**Caution:** the Starter's generic exported ranker prompt contains fields such as asset names and profile context. For this controlled comparison we must build our **own task-specific prompt from the frozen three-feature manifest**, instead of silently feeding the LLM extra input fields unavailable to the control. The resulting response file must still satisfy the instructor's response schema.

**Primary outcome:** paired, per-user LLM-enabled minus deterministic-control nDCG@10 under the same teaching protocol. The mandatory instructor baselines are broader reference methods, not evidence that those four methods used identical internal representations.

## 5. Integration with the Instructor Starter

Keep `third_party/teacher_far_trans/starter.py` unchanged and record the upstream commit. The Starter's default Ranker seam gives `rerank(context, candidate_ids)` its **CBF top-50** candidate IDs when no encoder is supplied.

- **Official baseline:** run Starter without an extension and preserve `protocol.json`, `contexts.jsonl`, `predictions.csv`, `per_user.csv`, `metrics.json`.
- **Deterministic control:** run our ranker-only plugin with `--plugin`. Our precomputed, pre-cutoff feature manifest supplies identical historical popularity/category/prior-buy values; do not access future truth.
- **Actual LLM intervention:** perform genuine model inference, produce one `ranker` response per selected user with `user_id`, `stage`, `protocol_hash`, and `ranked_ids`, then evaluate via `--stage ranker --responses`.
- Starter does **not** accept `--plugin` and `--responses` in the same invocation. Use separate runs, compare full protocol hashes, selected users and frozen candidate manifests, then consolidate the official four baselines and two custom conditions in the report.
- **Fallback distinction:** the Starter's built-in `--on-invalid fallback` falls back to **CBF**, not our custom deterministic ranker. If our inference adapter repairs/fills using the deterministic control, log those repairs separately before passing a valid response into Starter. Report both adapter failures and any Starter-level CBF fallback. Do not hide failures or misattribute fallback output to pure LLM reasoning.

## 6. Implementation and Verification

| Stage | Deliverable / acceptance |
| --- | --- |
| Official baseline | Four methods actually run, own results and full protocol hash recorded |
| Deterministic control | Valid Top-10 on the same CBF top-50 pool; deterministic repeatability |
| Shared feature manifest | Pre-cutoff, identical user/candidate values for both main arms |
| LLM inference | Real open-weight model calls, saved valid or failed outputs, version and runtime |
| Output validation | JSON, ten unique allowed IDs, repair/fallback counts and failure cases |
| Reproducibility | Starter SHA, dataset SHA, model SHA, command line, hardware and settings |
| Evaluation | Six-row results table; users, nonempty users, both nDCG means (4 decimals), elapsed time, failures |
| Personal verification | At least one real user's ranked IDs and nDCG computation checked independently |

Measure runtime rather than inventing timings. Label per-method timing versus full-run timing appropriately. The starter does not automatically write separate elapsed method times.

For tests, also check the handling of repeated buys, reconstructed initial positions, duplicated rows, as-of metadata and no-future-leakage. Do not import labels into inference inputs.

## 7. Team Responsibilities — Proposed Update

| Workstream | Proposed lead | Review |
| --- | --- | --- |
| Official baseline execution and result verification | Xia Yuqi | Chen Fengru |
| Historical feature construction and deterministic ranker | Chen Fengru | Xia Yuqi |
| Temporal metadata and candidate coverage checks | Xia Yuqi | Chen Fengru |
| Open-weight LLM inference integration | Chen Fengru | Xia Yuqi |
| Prompt and fallback policy | Joint decision | Joint review |
| nDCG validation and result comparison | Xia Yuqi | Chen Fengru |
| Individual result verification | Each student | Independently |
| Individual PDF and native AI-session export | Each student | Independently |

This is a **proposed update** to the confirmed Session 1 split; it does not become an agreed team decision until Yuqi confirms it in GitHub discussion.

## 8. Definition of Done

1. Run all four instructor baselines without changing their implementations.
2. Implement and execute the deterministic control over the fixed CBF top-50 pool.
3. Run a genuine, pinned open-weight model for the required 100-user cohort.
4. Compare the LLM and deterministic control using identical candidates and feature values.
5. Verify matching dataset/protocol hashes, users and evaluation conditions.
6. Report both means, runtime, failure and fallback cases.
7. Independently verify at least one meaningful user-level result and document the actual check.
8. Record experiment commit, commands, environment and AI assistance, then produce each student's own PDF (five pages excluding references) and native session export.

## 9. Deferred Work

Candidate-count tuning, alternative retrieval, few-shot prompts, LLM-generated summaries, matched-history swaps, large-model comparisons, subgroup hypotheses and bootstrap analysis are **optional future work**, not prerequisites for the minimum Homework 2 implementation.

## 10. Integrity, Scope and Sources

Never copy the instructor's README scores as our own independent measurements. No fabricated prompts-as-inference, dataset-wide verification claims, zero-positive-user exclusions or profitability claims. Only actual executed results go into the Homework 2 Experiments section.

**Primary sources:**
- [Instructor Homework 2 instructions](https://github.com/dryjins/RecSys-LLMs/blob/51337032503c56e3a28ef646a24aa016782e1bd3/project/far-trans/instructions/homework2.md)
- [Instructor Starter README](https://github.com/dryjins/RecSys-LLMs/blob/51337032503c56e3a28ef646a24aa016782e1bd3/project/far-trans/README.md)
- [Session 1 Research Plan](research-plan.md)
- [Existing Team Plan](team-plan.md)
