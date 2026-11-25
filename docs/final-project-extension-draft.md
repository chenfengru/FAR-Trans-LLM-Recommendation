# Final Project — proposed title and extension plan

**Date:** 25 November 2026  
**Status: INITIAL DRAFT — PENDING INSTRUCTOR FEEDBACK AND TEAM CONFIRMATION — NO-GO for new experiments.**  
**Proposed by:** Chen Fengru (AI-assisted drafting). The revised title, responsibilities and experimental design are proposals, not a confirmed team decision or instructor approval.

## 1. Proposed title and motivation

**Accuracy and Robustness of Zero-Shot LLM Reranking for Financial Asset Recommendation**

Previous working title: *Lightweight Zero-Shot LLM-Based Financial Asset Reranking on FAR-Trans*.

The previous title appropriately described the initial ranker intervention in Sessions 1–2. Session 3 extended that comparison with a controlled identifier-binding perturbation, candidate-coverage and oracle diagnostics, and exploratory feature ablations and protected-prefix hybrids. On the frozen April300 inputs, the already documented label-free analysis reports a mean asset Overlap@10 of 0.323411 and exact ordered Top10 agreement for only 1 of 299 both-valid pairs. This motivates studying ranking robustness alongside purchase accuracy, without assuming that an LLM or a hybrid improves recommendation quality. The one A1 operational failure is not evidence of an identifier-binding or format failure. A single permutation does not establish generalization; independent real-artifact replay remains pending.

The revised title preserves the original zero-shot Ranker track, FAR-Trans task and nDCG@10 objective, but explicitly reflects the additional robustness question. It does not assert a new architecture, a successful hybrid or an established performance improvement. Retrieval improvements are proposed as a controlled extension of the same pipeline, not a replacement of the original question.

See the [original agreed team plan](team-plan.md), [frozen Session 3 protocol](april300-protocol-freeze.md), [label-free methodology](april300-label-free-methodology.md), [historical evaluation implementation](april300-authorized-historical-scoring.md) and [exploratory extension](april300-hybrid-extension.md). Historical purchase scores and private evidence remain outside Git.

## 2. Research objective

**Primary question (proposed, retaining the original controlled comparison):** Does zero-shot LLM reranking add purchase-ranking utility over a conventional ranker when candidate information, ordered candidates and evaluation conditions are matched?

Supporting questions:

- How sensitive are decoded asset rankings to arbitrary candidate-ID reassignment, relative to repeat-run variability?
- How do candidate coverage and a stronger recency–frequency baseline affect the observed incremental value of LLM reranking?
- Can a bounded or selective LLM intervention reduce ranking instability without sacrificing purchase accuracy or unacceptable inference cost? This is exploratory unless separately frozen and validated.

Mean purchase nDCG@10 on all evaluated users remains the course outcome, with the nonempty-truth mean and count reported separately. The original Session 3 primary diagnostic (paired raw invalidity, exact McNemar) and all original experimental endpoints remain unchanged. New endpoints and comparisons must be agreed before any extension execution.

## 3. Proposed responsibilities (not yet agreed)

| Workstream | Proposed lead | Existing work to reuse | Proposed next step |
| --- | --- | --- | --- |
| Retrieval and independent evaluation | Xia Yuqi | Candidate coverage, oracle, evaluator and historical-input audits | Design a pre-cutoff candidate generator using recent/frequent purchases and popularity fill; compare against original Top50 at matched size before considering other sizes. Report macro/micro recall, constrained oracle, matched-ranker scores and timing. |
| Classical ranking | Chen Fengru | Latest Buy / Latest Buy or Sell references; Buy Count Only, popularity and category-affinity ablations | Check whether a joint recency–frequency implementation already exists locally; if not, propose a small deterministic fusion with explicit tie rules and missing-history handling. Compare with Latest Buy, Buy Count Only and the original Control using the same candidate pool. |
| LLM robustness | Chen Fengru | Frozen A0/A1 ID-swap run; strict parser, fallback, sealed journal and ranking-sensitivity metrics | Check existing local repeatability evidence first; if absent, propose a small predeclared repeated-A0 and additional-permutation experiment using the same inputs and settings to distinguish repeat-run variability from ID sensitivity. |
| Constrained / selective LLM reranking | Chen Fengru | Two protected-prefix hybrid families already evaluated locally; agreement gate implemented and synthetic-tested only | Decide whether further intervention testing is justified by independent development evidence. Reuse existing implementations; do not repeat the historical hybrid grid merely to find a better result. |
| Protocol and final integration | Both | Existing FAR-Trans interfaces, pinned revisions and evaluator | Agree the data split, feature and candidate contract, timing boundaries, comparisons, evaluation and selection criteria. Independently review the resulting evidence and prepare the final paper and presentation. |

No assignment of responsibility in this document implies that Yuqi has accepted the proposed changes. The original agreed ownership record remains intact.

## 4. Proposed staged experiment plan

All stages below are conditional on the gate in Section 5.

| Stage | Proposed comparison | Purpose |
| --- | --- | --- |
| V1 — preserved Session 3 | Original Top50 with original Control / frozen A0 and A1 | Historical reference; do not alter or regenerate the sealed April300 experiment. |
| V2 — retrieval extension | Original versus improved retrieval at matched candidate size, with unchanged conventional ranker | Isolate candidate generation; measure recall, oracle and nDCG. |
| V3 — ranking extension | Original Control, Latest Buy, Buy Count Only and a joint recency–frequency rule on the same improved candidates | Isolate the incremental ranking contribution. |
| V4 — LLM extension, conditional | Strong conventional ranker versus matched LLM or constrained hybrid on identical ordered candidates and feature rows | Measure whether LLM intervention adds value; report accuracy, stability, invalidity, fallback, intervention rate and latency. |

A possible recency–frequency rule is a weighted combination of a time-decay signal based on the last eligible pre-cutoff buy and capped buy count. The decay, weights, cold-start policy and tie rules are not selected or authorized. Recency and frequency have already been examined individually; a joint rule must not be described as an existing evaluated method without evidence.

The repeatability experiment is a supporting diagnostic, not a new official benchmark. Candidate changes require newly generated matched LLM predictions if the LLM comparison is ultimately run; saved April300 A0 rankings cannot be treated as predictions for new candidate lists. Any new features used in a same-information comparison must be supplied identically to both arms. Agreement with the traditional ranker is not itself proof of better relevance. Selective intervention is optional and may be rejected if it adds no reliable value.

## 5. Mandatory feedback and execution gate

**No implementation, tuning, new data access, model inference, new scoring or experiment execution under this extension plan until all of the following are satisfied:**

1. Receive the instructor's feedback on Session 3 and the proposed final-project title, scope and extension.
2. Revise this draft in response to that feedback. Resolve any course constraints, including whether a purely conventional final submission is permitted if LLM reranking adds no value.
3. Obtain both team members' explicit agreement on the revised responsibilities, comparisons and priorities; document the decision.
4. Audit previous exposure to March, April, HW2 June and other historical data. Define authorized development and independent validation scopes, point-in-time features, fixed cohorts, selection rules and metrics before observing new outcomes. April300 has already informed these hypotheses and is not a fresh independent validation set. Preserve the official final evaluation for its announced use; no tuning on final outcomes.
5. Freeze the revised protocol and obtain the applicable explicit data-access/execution authorization. Repository access, source merge, draft feedback or previous local historical authorization alone do not grant new execution or sharing rights.

If feedback changes the direction, update the plan before starting. If approved scope is narrower, omit optional work rather than silently expand it. No existing authorization, release access or evidence-transfer policy is changed by this draft.

## 6. Immediate work before feedback

Finish the individual Session 3 report, personal verification documentation and native AI-session export using existing evidence. Keep the original experimental protocol and recorded results intact. Await feedback and discuss this proposal with Yuqi; no new extension experiments are proposed for immediate execution.

Final project deliverables remain the official benchmark output under the instructor's rules, reproducible code, short paper and presentation. Negative or mixed findings are valid; the final method must be selected using permitted development evidence, not assumed LLM gains.
