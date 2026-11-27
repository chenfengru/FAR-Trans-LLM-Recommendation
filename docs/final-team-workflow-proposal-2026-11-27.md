# FKN Final — proposed team ownership and execution order

**Prepared:** 2026-11-27  
**Proposed by:** Chen Fengru (AI-assisted draft; reviewed in chat)  
**Status:** PROPOSED — pending Xia Yuqi's explicit agreement, instructor feedback where required, and a separately frozen/authorized execution protocol. **Not evidence of team acceptance or permission to launch new experiments.**

This is a proposed update **for the FKN Final only**, not a retrospective revision of [the confirmed 10 November Session 1 plan](team-plan.md) or the sealed April300 protocol. It complements the draft Final research extension in [PR #32](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/32).

## 1. Proposed ownership

| Workstream | Primary lead | Collaboration / review |
| --- | --- | --- |
| Official Final package and protocol audit | **Xia Yuqi** | Chen reviews findings and applicable access/authorization constraints |
| Dataset, cutoff, asset/user eligibility and evaluator alignment | **Xia Yuqi** | Chen independently checks protocol fidelity and leakage risks |
| Reproduce all four official classical baselines | **Xia Yuqi** | Chen checks interpretation and comparability |
| Candidate generation / retrieval | **Xia Yuqi** | Jointly agree comparisons, candidate budgets and validity checks |
| Reranking implementation and matched experiments | **Xia Yuqi** | Chen jointly reviews hypotheses, controls, diagnostics and evidence |
| April300 A0/A1 ID-swap and robustness synthesis | **Chen Fengru** | Xia independently reviews evidence and stated limitations |
| Model stability, ranking behavior and failure-case analysis | **Chen Fengru** | Xia checks implementation-derived explanations |
| Experiment design and ablations | **Both** | Agree on an admissible development set, comparisons and fixed protocol |
| Final model selection and validation | **Both** | Select only using permitted development evidence; do not tune on final outcomes |
| Short paper | **Both** | Joint authorship, fact-checking, edit and review |
| Presentation and defense | **Both** | Joint preparation and shared ability to explain implementation and conclusions |
| Final reproducibility check and submission | **Both** | Independent cross-check before submission |

Assignments above describe **proposed leads**, not confirmation by Xia Yuqi. Changes to the earlier confirmed ownership take effect only after both contributors acknowledge the updated split.

## 2. Execution order (not a day-by-day calendar)

1. **Protocol and dataset verification.** Read the instructor's Final package; reconcile users, assets, cutoff, labeling window, scorer, required methods, output schema, source hashes and allowed development/evaluation usage. Record deviations from historical April300. Confirm team agreement and required permissions before running new experiments.
2. **Baseline reproduction.** Verify the four official classical baselines on the permitted setup; preserve exact commands, environment, seed(s), results and sanity checks. No unverified benchmark claims.
3. **Retrieval and reranking experiments.** Reuse approved existing components where possible. Compare candidate coverage and matched candidate budgets first; then evaluate rankers on identical candidates and point-in-time information. Record parser validity, fallback, latency and failure cases where applicable. Do not reuse saved April300 A0 scores for changed candidate lists.
4. **Ablation and robustness analysis.** Synthesize historical April300 A0/A1 evidence and limits separately from the Final evaluation. Treat historical post-hoc hybrids and prior outcome exposure as exploratory, not fresh independent validation. Run optional new diagnostics only if separately approved and feasible.
5. **Final model selection.** Freeze one selected method/configuration using permitted development evidence, with independent review. Generate a single compliant Final prediction output and validate the submission contract without selecting based on held-out final outcomes.
6. **Short paper, presentation and submission.** Co-write and review the paper and presentation, document reproducibility, prepare for individual questions, cross-check artifacts and submit. **Paper drafting can proceed in parallel** as soon as the protocol and verified method details are available; fill numerical claims only from actual verified outputs.

## 3. Handoffs and acceptance conditions

- **Protocol/baselines handoff (Xia → both):** compatibility matrix, source/protocol IDs, baseline commands and run receipts, validation outcomes, limitations, and an explicit list of unresolved questions.
- **Retrieval/reranking handoff (Xia → both):** pinned commit/configuration, eligible cohort and candidate definition, paired predictions/metrics in appropriately protected storage, coverage, invalid/fallback counts, runtime, and reproducible evaluation commands.
- **Robustness/paper evidence handoff (Chen → both):** qualified historical findings, real versus synthetic verification status, limitations, draft tables and claims requiring confirmation.
- **Shared Final exit gate:** agreed protocol; no future leakage; official format/scorer checks; independent inspection; results traceable to code; short paper and defense checked by both contributors.

## 4. Safeguards and open decisions

- Instructor requirements and the supplied Final package govern; this proposal does not supersede them.
- [PR #32](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/32) currently records **NO-GO** for new extension experiments until instructor feedback, team agreement, development exposure review, protocol freeze and applicable authorization. This scheduling document **does not lift those gates**.
- Do not overwrite or regenerate the sealed April300 experiment; keep label-bearing, user-level, private rankings, model artifacts and restricted data in authorized storage. GitHub documentation should contain only appropriately releasable summaries.
- Confirm whether the Final permits a purely conventional submission if LLM reranking fails to improve quality; retain official required LLM baseline comparisons in the report as applicable.
- No statement here asserts that Xia Yuqi has read or accepted this proposal.

**Next team action:** Ask Xia Yuqi to review and explicitly accept or revise this proposed ownership split on the PR. Then reconcile it with PR #32, obtain any necessary instructor clarification, and freeze the execution protocol before new runs.
