# FAR-Trans — Joint Working Plan (Session 1)

**Updated:** 10 November 2026  
**Contributors:** Chen Fengru and Xia Yuqi  
**Status:** Shared research direction **and initial work ownership confirmed by both contributors** in GitHub discussion on 10 November 2026. Evaluation rules, model choice, numerical settings and optional extensions remain provisional.  
**Purpose:** A concise team-facing synthesis. It does **not** replace either student's independently authored Session 1 report or native AI session export.

## 1. Project priorities

In order:

1. **Meet the instructor's requirements:** FAR-Trans, one specific primary research question, one main comparison, real dataset evidence, 3–5 verified references, reproducible experiments, valid Top-10 output and future-purchase nDCG@10.
2. **Finish within four project sessions:** prioritize an end-to-end traditional recommender before spending resources on an LLM; preserve a valid conventional fallback.
3. **Obtain a defensible empirical insight:** avoid claiming a new architecture; report negative or mixed results honestly, and add only low-cost secondary analysis.

## 2. Agreed primary direction

**Working title:** *Lightweight Zero-Shot LLM-Based Financial Asset Reranking on FAR-Trans*

**Exactly one primary research question:**

> For FAR-Trans investors eligible under the course protocol, does replacing a deterministic history-and-popularity ranker with a frozen zero-shot LLM reranker improve mean future-purchase nDCG@10 when both rank the same candidates using the same pre-cutoff features?

**One main paired comparison:**

| Element | Definition |
| --- | --- |
| Control | Deterministic history-and-popularity ranker |
| Proposed method | One frozen, zero-shot LLM listwise reranker; documented validation and fallback |
| Fixed across arms | Eligible investors, ordered candidate lists, candidate feature values, prediction cutoff, future labels, Top-10 evaluator |
| Primary outcome | Mean user-level purchase nDCG@10, plus paired LLM-minus-control difference |
| Deliverable | Valid Top-10 recommendations, with conventional predictions available if the LLM fails or is not chosen on permissible validation evidence |

The LLM changes the **ranking rule**, not retrieval, user eligibility or information available at prediction time. The instructor's official split, relevance definition, evaluation cohort and submission requirements take precedence over provisional choices below.

**Evidence of direction agreement:** [Xia's feedback on PR #1](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/1#issuecomment-6762582489), [Xia's response to Chen's proposal on PR #2](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/2#issuecomment-6762613691), and [Xia's independent proposal, PR #3](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/3). The more detailed methodology remains in [research-plan.md](research-plan.md).

## 3. Minimal implementation (provisional details to freeze before experiments)

`FAR-Trans → pre-cutoff candidate generation → shared feature table → {conventional or LLM ranking} → Top-10 → one nDCG@10 scorer`

- **Candidates:** a simple history-independent popularity retrieval path using data strictly before cutoff `T`; the current draft suggests at most 20 eligible assets per user, with stable ties. The candidate count, exclusions and universe must follow the official protocol. Measure candidate recall and oracle nDCG@10 on an approved development cohort, never insert future purchased assets.
- **Point-in-time features:** the current draft uses prior buys of the candidate asset, affinity to its historical asset category, and pre-cutoff distinct-buyer popularity. The cutoff and feature normalization must be identical for both arms. Use the latest unambiguous asset-category snapshot strictly before `T`; missing metadata follows a documented shared rule rather than filling from future snapshots. Exclude future prices, customer fields with uncertain dates and archive-wide hindsight.
- **Deterministic ranker:** the draft score is `min(prior_asset_buys,3)/3 + category_affinity + normalized_popularity`, with descending score and stable candidate-order tie-breaking. These equal weights are a **provisional specification**, not a tuned result; freeze them before using evaluation labels.
- **LLM:** choose one accessible instruction model and a single zero-shot prompt; pin version, decoding, candidate order, feature formatting, output-validation logic and maximum retries. Require 10 unique IDs from the fixed candidates, repairing/filling from the conventional ranker when needed. Log invalid responses, fallback frequency, tokens, latency and cost. One primary LLM inference per evaluated user is the target before retries.
- **Evaluation:** the same approved users and future-purchase ground truth for both arms. Report arm means, paired mean difference and uncertainty. Users with no eligible positives, repeated purchases and asset eligibility are subject to the instructor's announced rules; never silently substitute local conventions. A reduced research sample is allowed **only if the instructor permits it**.

## 4. Secondary checks, not new primary questions

| Check | Why it matters | Cost / constraint |
| --- | --- | --- |
| **Candidate recall and oracle nDCG@10** | Understand retrieval limits before interpreting reranking | No LLM calls; approved labels used only for diagnostics/evaluation |
| **Sparse-history subgroup (provisionally 1–5 pre-cutoff transactions)** | Check whether the paired ranker difference varies with available behavioral history | Uses existing predictions; report subgroup size and uncertainty, not a second main hypothesis |
| **Popularity-only deterministic ablation** | Test whether historical features help the conventional score | No LLM calls; do not mistake it for proof of the LLM's reasoning mechanism |
| **Established traditional recommender reference, if feasible** | Avoid overstating gains against a weak hand-built control | Optional after core benchmark is working |

Xia's OpenCode-assisted figure of **2,019** sparse investors with a later purchase at an *illustrative* 2022-01-01 cutoff is **not** the official cohort, official window, paired sample size or an nDCG result. It needs reproducible verification before use in a submission.

**Out of scope for the initial experiment:** LLM-generated transaction summary versus structured history (Xia's previous idea), matched wrong-user history swap (Chen's previous idea), and training/fine-tuning a large LLM. These could become future work, not simultaneous interventions.

## 5. Agreed initial responsibility split

| Work | Confirmed lead | Review / decision |
| --- | --- | --- |
| Initial candidate-generation design and deterministic ranking baseline | **Chen Fengru** | Xia reviews information parity and reproducibility |
| Sparse-user definition, candidate-coverage audit and point-in-time metadata checks | **Xia Yuqi** | Chen reviews leakage and eligibility assumptions |
| nDCG@10 scorer validation and evaluation conventions | **Xia Yuqi** | Chen independently checks hand-worked examples |
| LLM selection, prompt, parser, fallback policy and final integration | **Both** | Agree and freeze before experiments |
| Session 1 individual reports and native AI logs | **Each contributor independently** | Not replaced by shared code or documents |

The division was proposed in [Xia's PR #2 feedback](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/2#issuecomment-6762613691), accepted in [Chen's PR #3 comment](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/3#issuecomment-6762902291), and **explicitly confirmed by Xia** in [her reply on PR #3](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/3#issuecomment-6763012932). Shared code will still be peer-reviewed; task ownership can be adjusted by a new recorded agreement.

## 6. Four-session deliverables and exit conditions

| Session | Required result / gate |
| --- | --- |
| **1 — Research proposal** | One agreed candidate research question, verified real FAR-Trans record and 3–5 citations, documented actual discussion, *separate* individual PDFs and original AI session exports |
| **2 — Baseline** | Instructor protocol clarified; leakage-checked candidate and feature builders, conventional valid Top-10, unit-tested nDCG@10, development candidate coverage, model/cost feasibility |
| **3 — LLM experiment** | Freeze model, prompt and parser; run one paired LLM-versus-control comparison on an approved cohort; preserve valid conventional fallback and diagnostics |
| **4 — Final evaluation** | Report paired results, uncertainty, failures, ablation and optional subgroup/reference; package reproducible code, benchmark predictions, report and presentation |

If the LLM is worse than the baseline on permitted validation data, the conventional system remains a viable final submission path. Do **not** select between methods by inspecting hidden test outcomes.

## 7. Open decisions and evidence needed

1. **Instructor:** official train/validation/test split, prediction cutoff(s), future-purchase window, eligible investors/assets, repeated buys, zero-positive user conventions, permitted candidate sets, nDCG@10 implementation, Top-10 format and whether a reduced LLM research cohort is allowed.
2. **Feasibility:** actual candidate coverage under an approved evaluation protocol, available model and inference budget, point-in-time metadata gaps, and baseline strength.
3. **Team:** agree on the specific frozen LLM/model version, prompt, parsing/fallback policy, and whether to add an established secondary baseline. **Initial task ownership is already confirmed.**
4. **Individual verification:** each contributor must personally verify dataset evidence and paper claims, and independently write their required Session 1 Discussion / Individual Position and AI Usage Disclosure.

## 8. Discussion and version history

This plan summarizes **actual GitHub feedback**, not an imagined meeting:

- [PR #1 — initial proposal and Xia's response](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/1)
- [PR #2 — Chen's individual position and Xia's detailed response](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/2)
- [PR #3 — Xia's individual position, Chen's review and Xia's explicit ownership confirmation](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/3#issuecomment-6763012932)
- [Team decision log](team-decisions.md) tracks what is agreed and what is still conditional.

The shared plan may be revised after teammate feedback or instructor clarification. Changes should be documented rather than silently rewritten as if they had always been agreed.
