# Team decisions and discussion evidence

This file records actual GitHub exchanges, not reconstructed or invented meetings. It distinguishes **shared agreement** from **suggestions awaiting confirmation**. Each team member must still write an independent Session 1 discussion and individual position.

| Date | Evidence / discussion | Shared position or proposed decision | Remaining questions / owner |
| --- | --- | --- | --- |
| 2026-11-09 | [Chen introduced the project and asked for review in PR #1](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/1#issuecomment-6749061819) | Suggested a lightweight zero-shot LLM reranker versus deterministic conventional ranking, with course compliance and four-session feasibility first. **Proposal only** at that time. | Await teammate's response. |
| 2026-11-10 | [Xia replied to PR #1](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/1#issuecomment-6762582489) | Supported the two-person repository structure and the **single primary LLM-versus-deterministic-ranker direction**. Proposed freezing the baseline rule, coverage/time checks and a sparse-user subgroup. | Instructor protocol, exact baseline parameters and subgroup definition pending. |
| 2026-11-10 | [Xia reviewed Chen's personal research proposal, PR #2](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/2#issuecomment-6762613691) | Reaffirmed the shared direction; recommended paired evaluation, secondary traditional baseline if feasible, provisional 1–5-history analysis, validation/fallback monitoring, and a suggested division of work. Confirmed earlier transaction-summary idea should be an **optional extension**. | OpenCode-assisted 2,019-user count at the illustrative 2022-01-01 cutoff requires independent verification; owners and official rules not final. |
| 2026-11-10 | [Xia independently submitted PR #3](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/3) and [Chen responded there](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/3) | Chen accepted the proposed single primary question and supported low-cost subgroup/coverage checks and conventional fallback, and expressed willingness to lead candidate generation and the deterministic ranker. | Xia explicitly confirmed the proposed allocation in her later [PR #3 reply](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/3#issuecomment-6763012932). |

| 2026-11-10 | [Xia explicitly confirmed the responsibilities in PR #3](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/3#issuecomment-6763012932) | **Confirmed work split:** Chen leads candidate-generation design and deterministic baseline; Xia leads sparse-user definition, pre-cutoff/candidate-coverage checks and nDCG@10 validation; both jointly select the LLM, prompt, output checking and fallback. Keep transaction-summary experiments outside the main comparison unless the core pipeline is complete. | Xia will independently reproduce the provisional 2,019-user figure. Official cohort, scoring rules, model choice and subgroup cutoff still require confirmation. |

## Working conclusion (not a claim that every detail is finalized)

Both members **support** the primary research direction: a frozen zero-shot LLM reranker versus a deterministic history-and-popularity ranker on identical pre-cutoff candidate feature tables, evaluated with Top-10 future-purchase nDCG@10. See the [concise working team plan](team-plan.md) and [detailed research design](research-plan.md).

The lightweight sparse-history subgroup is a **secondary diagnostic** rather than another primary question. The summary-versus-structured-history idea and matched wrong-user controls are reserved for future work. **Task ownership is now agreed**, while conventional baseline weights, selected LLM/prompt, sparse-subgroup threshold, official cohort and final scoring rules still require verification or decisions.

## Future discussion entry template

| Actual date | Participants and channel/PR | Options and supporting evidence | Agreement or unresolved difference | Contribution and next action |
| --- | --- | --- | --- | --- |
| | | | | |
