# Final Project — Proposed Team Task Assignment and Execution Order

**Proposed on:** 2026-11-27  
**Status:** PROPOSED — pending Yuqi's explicit confirmation, instructor feedback where required, and the existing protocol / permission gates. This file is a coordination proposal, not approval to access data, run new experiments, or merge the Final plan.

Related: PR #32 and `docs/final-project-extension-draft.md`. This updated ownership proposal supersedes the *proposed responsibility split only* in that draft, subject to team confirmation. It does **not** replace the preserved April300 protocol or authorize any extension.

## Division of work

| Workstream | Primary responsibility | Collaboration / review |
| --- | --- | --- |
| Official Final package review, protocol, data and evaluator audit | Xia Yuqi | Chen reviews findings and confirms data-access scope |
| Reproduce all four official classical baselines | Xia Yuqi | Chen reviews methods and results |
| Candidate generation / retrieval | Xia Yuqi | Chen joins comparison design and interprets coverage |
| Reranking implementation and matched experiments | Xia Yuqi | Chen joins analysis, controls and verification |
| April300 / ID-swap / robustness evidence consolidation | Chen Fengru | Yuqi assists independent verification |
| Model behavior, stability and failure-case interpretation | Chen Fengru | Yuqi checks implementation-level explanations |
| Experimental design and ablations | **Joint** | Agree comparisons and permitted development data before execution |
| Final model selection and validation | **Joint** | Use permitted development evidence; do not select by final outcomes |
| Short paper writing and review | **Joint** | Coauthor and cross-check claims against results |
| Presentation and defense | **Joint** | Both explain methods, experiments and findings |
| Reproducibility checks and final submission | **Joint** | Cross-check artifacts and submission requirements |

Primary ownership does not imply exclusive responsibility, and neither person's consent to the proposal is assumed.

## Dependency-ordered workflow (not day-by-day deadlines)

1. **Official protocol and dataset verification.** Yuqi inventories the provided Final package, checks frozen user IDs, eligible assets, cutoff dates, input data hashes, evaluator, leakage restrictions, submission contract, and any conflicts with the earlier project draft. Chen reviews scientific comparability and authorizations. Record discrepancies before experiments.
2. **Classical baseline reproduction.** Yuqi runs or prepares independently verifiable reproduction of all four baseline implementations and the official evaluator. Capture exact code commit, environment, commands, seed/config, metrics, and sanity checks. No unverified scores in the paper.
3. **Retrieval and reranking experiments.** Yuqi owns implementation and reproducible matched comparisons; Chen helps define controls and evaluation. Compare same candidate sets and allowed information when attributing a change to reranking. Track fallback, invalid outputs and runtime. Reuse prior verified methods where compatible; do not silently reuse April300 predictions for changed candidate lists.
4. **Ablations and robustness analysis.** Chen consolidates the historical April300 findings and limitations; both agree any additional valid ablations. Separate already observed historical evidence from new independent validation; distinguish ID-swap sensitivity from repeat-run stochasticity.
5. **Final model selection.** Both independently inspect results and agree a frozen submission candidate on permitted development evidence, with a robust conventional fallback if the optional LLM method does not justify itself. Freeze code/configuration and confirm official output format without tuning on final outcomes.
6. **Short paper, presentation and submission.** Both write/review the paper and prepare/deliver the defense; work on background/method sections may run in parallel with experiments. Cross-check all claims, artifacts, predictions, and final permissions before submission.

## Requested Yuqi confirmation and first handoff

Please review the official `FAR_Trans_FKN_Final (1).zip` and post on PR #32:
- Which files and protocol versions are authoritative, and whether the official evaluator and dataset contract match the repository code;
- The exact gaps or blockers (missing data, hashes, candidate rules, dates, output schema, package dependencies and any authorization issues);
- Whether you accept the primary ownership of Final protocol/baselines/retrieval/reranking and the **joint** ownership of experimental design, model selection, paper, presentation and submission;
- A short proposed list of reproducible outputs/PRs for the first handoff.

**Gates:** No new Final-data access, tuning, inference, scoring or extension execution just because this document is pushed. First check the official instructions, instructor feedback if applicable, both members' consent, permissible development/evaluation splits, and a separately frozen authorized protocol. Keep private/user-level outcomes and restricted assets out of GitHub. Preserve all earlier April300 sealed evidence and its original scope.

**Submission priority:** Finish a correct, auditable official Final submission before optional additional ID-swap repeats or new model architectures.
