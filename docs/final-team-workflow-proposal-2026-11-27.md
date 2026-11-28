# FKN Final — proposed team ownership and execution order

**Prepared:** 2026-11-27  
**Proposed by:** Chen Fengru (AI-assisted draft; reviewed in chat)  
**Status:** TEAM WORKSTREAM SPLIT AGREED IN PRINCIPLE — Yuqi's conditional confirmation in PR #33 (2026-11-27) and Chen's acceptance of the hardware boundary (2026-11-28). The scientific extension and any new execution remain pending instructor feedback where required, a frozen protocol, and explicit data-access/experiment authorization. **Merging this coordination document does not approve any experiment.**

This is a proposed update **for the FKN Final only**, not a retrospective revision of [the confirmed 10 November Session 1 plan](team-plan.md) or the sealed April300 protocol. It complements the draft Final research extension in [PR #32](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/32).

## 1. Proposed ownership

| Workstream | Primary lead | Collaboration / review |
| --- | --- | --- |
| Official Final package and protocol audit | **Xia Yuqi** | Chen reviews findings and applicable access/authorization constraints |
| Dataset, cutoff, asset/user eligibility and evaluator alignment | **Xia Yuqi** | Chen independently checks protocol fidelity and leakage risks |
| Reproduce all four official classical baselines | **Xia Yuqi** | Chen checks interpretation and comparability |
| Candidate generation / retrieval | **Xia Yuqi** | Jointly agree comparisons, candidate budgets and validity checks |
| Candidate/feature preparation, reranking input/output interfaces, matched-comparison setup and independent evaluation of saved predictions | **Xia Yuqi** | Freeze contract and candidate list with Chen before inference |
| LLM model environment, inference-side implementation and GPU-dependent runs (including supplied Ranker baseline, if authorized) | **Chen Fengru** | Yuqi independently validates saved predictions, parser validity and fallback |
| April300 A0/A1 ID-swap and robustness synthesis | **Chen Fengru** | Xia independently reviews evidence and stated limitations |
| Model stability, ranking behavior and failure-case analysis | **Chen Fengru** | Xia checks implementation-derived explanations |
| Experiment design and ablations | **Both** | Agree on an admissible development set, comparisons and fixed protocol |
| Final model selection and validation | **Both** | Select only using permitted development evidence; do not tune on final outcomes |
| Short paper | **Both** | Joint authorship, fact-checking, edit and review |
| Presentation and defense | **Both** | Joint preparation and shared ability to explain implementation and conclusions |
| Final reproducibility check and submission | **Both** | Independent cross-check before submission |

The hardware-aware responsibility split incorporates Yuqi's conditional acceptance in [PR #33](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/33#issuecomment-7220120870) and Chen's acceptance. This agreement concerns coordination only, not permission to execute a model or access outcomes.

## 2. Execution order (not a day-by-day calendar)

1. **Protocol and dataset verification.** Read the instructor's Final package; reconcile users, assets, cutoff, labeling window, scorer, required methods, output schema, source hashes and allowed development/evaluation usage. Record deviations from historical April300. Confirm team agreement and required permissions before running new experiments.
2. **Baseline reproduction.** Verify the four official classical baselines on the permitted setup; preserve exact commands, environment, seed(s), results and sanity checks. No unverified benchmark claims.
3. **Retrieval and reranking integration / experiments.** Yuqi prepares candidates, features, frozen inputs, reranking interfaces and matched-evaluation scripts. Chen checks the input contract, manages the model environment and executes any approved GPU-dependent LLM inference. Yuqi independently scores the saved predictions and checks validity/fallback/runtime evidence. Reuse approved components; match candidate pools and point-in-time information. Do not reuse saved April300 A0 scores for changed candidate lists.
4. **Ablation and robustness analysis.** Synthesize historical April300 A0/A1 evidence and limits separately from the Final evaluation. Treat historical post-hoc hybrids and prior outcome exposure as exploratory, not fresh independent validation. Run optional new diagnostics only if separately approved and feasible.
5. **Final model selection.** Freeze one selected method/configuration using permitted development evidence, with independent review. Generate a single compliant Final prediction output and validate the submission contract without selecting based on held-out final outcomes.
6. **Short paper, presentation and submission.** Co-write and review the paper and presentation, document reproducibility, prepare for individual questions, cross-check artifacts and submit. **Paper drafting can proceed in parallel** as soon as the protocol and verified method details are available; fill numerical claims only from actual verified outputs.

## 3. Handoffs and acceptance conditions

- **Protocol/baselines handoff (Xia → both):** compatibility matrix, source/protocol IDs, baseline commands and run receipts, validation outcomes, limitations, and an explicit list of unresolved questions.
- **Input/interface handoff (Yuqi → Chen):** eligible cohort, ordered candidate lists, allowed feature rows, exact schema, reranking interface, pinned commit/configuration and reproducible evaluator commands.
- **Inference handoff (Chen → Yuqi):** predictions in permitted storage, model/tokenizer/configuration pins, exact commit and runtime, raw-output validity and deterministic fallback records. Yuqi independently verifies saved predictions and returns matched metrics and failure cases.
- **Robustness/paper evidence handoff (Chen → both):** qualified historical findings, real versus synthetic verification status, limitations, draft tables and claims requiring confirmation.
- **Shared Final exit gate:** agreed protocol; no future leakage; official format/scorer checks; independent inspection; results traceable to code; short paper and defense checked by both contributors.

## 4. Safeguards and open decisions

- Instructor requirements and the supplied Final package govern; this proposal does not supersede them.
- [PR #32](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/32) currently records **NO-GO** for new extension experiments until instructor feedback, team agreement, development exposure review, protocol freeze and applicable authorization. This scheduling document **does not lift those gates**.
- Do not overwrite or regenerate the sealed April300 experiment; keep label-bearing, user-level, private rankings, model artifacts and restricted data in authorized storage. GitHub documentation should contain only appropriately releasable summaries.
- Confirm whether the Final permits a purely conventional submission if LLM reranking fails to improve quality; retain official required LLM baseline comparisons in the report as applicable.
- No statement here asserts that Xia Yuqi has read or accepted this proposal.

**Next team action:** Yuqi reviews the official Final package and publishes a compatibility checklist / gap list; both agree the frozen candidate-and-prediction interface. Reconcile this coordination record with the still-draft scientific extension in PR #32. Obtain required instructor clarification and authorization before new runs.
