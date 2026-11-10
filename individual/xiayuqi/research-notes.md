# Xia Yuqi — Individual Session 1 Research Position

**Status:** Provisional personal proposal for teammate feedback; not a final team decision or an individual homework submission

**Course:** HSE LLM4Rec — FAR-Trans final project

**Date:** 10 November 2026

**Author:** Xia Yuqi
**Related proposal:** [Chen Fengru's individual proposal](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/blob/feature/chenfengru-research-proposal/individual/chenfengru/research-notes.md)

These notes state my current position and suggestions for discussion. They do not claim that our team has already agreed on the research question or divided the work. The provisional data count below came from an OpenCode-assisted audit; the official course evaluation protocol is still pending.

## 1. Primary direction I support

I support Chen Fengru's proposal to first build a reproducible conventional recommendation pipeline, then test whether one frozen, zero-shot LLM reranking step improves future-purchase ordering on FAR-Trans. The conventional pipeline would still produce a valid Top-10 list if the LLM fails or adds no value.

> **Proposed primary research question:** For investors eligible under the course's FAR-Trans protocol, does a frozen zero-shot LLM reranker improve mean future-purchase nDCG@10 over a deterministic history-and-popularity ranker when both receive the same candidate assets and pre-cutoff feature values?

The intervention is the ranking rule, not a change to candidate generation or information available to the model. Both arms should use the same users, ordered candidate lists, prediction horizon, relevance labels, and scoring code. A paired per-user comparison would show the direction and uncertainty of the difference. I do not assume the LLM will win: a small, negative, or mixed result would also be useful evidence for this specific setup.

## 2. How I would strengthen the comparison

1. **Predefine the deterministic control.** Specify its feature definitions, scoring formula, weights, normalization, and tie-breaking rule before looking at evaluation outcomes. Include a simple popularity-only check and, if time permits, one established traditional recommender as a secondary reference. This would help distinguish useful LLM behavior from a weak hand-built control. Secondary checks would not become additional primary research questions.
2. **Measure candidate coverage before ranking.** Report the fraction of future-purchased assets present in each fixed candidate list and an attainable ranking ceiling under that list. Do not add future positive assets to the candidates. If coverage is poor, a ranking comparison alone cannot solve the retrieval problem.
3. **Check point-in-time validity.** Use only transactions and asset information available before the prediction cutoff. Asset metadata has incomplete historical coverage; missing fields need a documented, identical policy in both arms. Exclude post-cutoff snapshots and any features computed from future prices, purchases, or archive-wide outcomes.
4. **Make LLM behavior auditable.** Freeze the model and prompt, preserve candidate order, require valid unique candidate IDs in the output, and specify parsing, retry, and fallback rules. Report invalid outputs, fallback frequency, latency, and inference cost alongside nDCG@10.
5. **Report paired uncertainty.** Evaluate both rankers on exactly the same users. Along with mean nDCG@10 and the paired difference, report a confidence interval or another prespecified uncertainty summary. Any reduced evaluation sample must be permitted by the instructor and selected before inspecting results.

## 3. Sparse-history analysis

I would predefine a **subgroup analysis**, not another primary question, for users with few transactions before the cutoff. My provisional definition is **1–5 transaction rows**, counting buys and sells. In my preliminary OpenCode check, using **2022-01-01 only as an illustrative cutoff**, **2,019** users with 1–5 earlier transactions made a later purchase. This supports feasibility but is not the official eligible cohort or an nDCG result. We should finalize the threshold, prediction window, and treatment of users without future purchases after receiving the course rules. We should report the subgroup size and compare its paired ranking difference with that of other eligible users without claiming a subgroup effect from a small or imprecise contrast.

## 4. Relationship to my earlier idea

My earlier research idea compared an **LLM-generated summary of a user's past transactions** with the **original structured history**, while keeping the ranker fixed. That changes the history representation. Chen Fengru's proposed main experiment changes the ranking method while keeping the candidate and feature information fixed. Combining both changes in one comparison would make the result difficult to attribute. I suggest choosing the reranker comparison as our single Session 1 primary question and keeping the summary-versus-structured-history test as a possible extension only after the main pipeline works.

## 5. Suggested collaboration and four-session path

The following is a suggested division, not an agreed assignment. Reusable candidate generation, feature building, ranking, output validation, and evaluation code should live under `shared/` and be reviewed by the other team member. I can lead the sparse-cohort definition, candidate-coverage audit, temporal feature checks, and nDCG@10 evaluation. Chen Fengru could lead the deterministic baseline and initial candidate-generation design. We should decide together on the LLM, prompt, and fallback policy. Each person should prepare and submit their own Session 1 report and native AI-session export.

1. **Session 1:** agree on the single question, review relevant papers and a real dataset record, document the planned comparison, and submit individual reports and AI exports.
2. **Session 2:** confirm official eligibility, split, labels, and prediction rules; build and verify candidate generation, the deterministic ranker, and the scorer.
3. **Session 3:** freeze the model and prompt, run the LLM reranker on the approved cohort, and log validation failures, fallback, time, and cost.
4. **Session 4:** compare paired Top-10 results, examine uncertainty and failure cases, and prepare final team deliverables.

## 6. Questions for Chen Fengru

1. Is the deterministic history-and-popularity rule sufficiently strong once its formula is fixed? Which traditional method is the most useful secondary reference within our time budget?
2. Does a predeclared 1–5-transaction subgroup add useful insight without overcomplicating the primary experiment?
3. How should we handle missing pre-cutoff asset metadata while keeping the two ranking arms information-matched?
4. Is the suggested ownership of shared components workable, or would you prefer a different split?
5. Which official protocol details should we resolve before we lock the candidate universe and evaluation cohort?

## 7. Current limits

The official split, eligible users and assets, repeated-purchase policy, future-purchase window, and submission format are pending. No LLM reranking, nDCG comparison, or investment-utility result is claimed here. Team feedback and any final decision should be recorded only after our discussion.
