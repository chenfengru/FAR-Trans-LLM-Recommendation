# Chen Fengru — Individual Research Proposal (Session 1)

**Status:** Personal proposal for teammate review; **not** a final team decision  
**Course:** HSE LLM4Rec — FAR-Trans final project  
**Date:** 9 November 2026  
**Author:** Chen Fengru  
**Shared project plan:** [Research plan](../../docs/research-plan.md)  
**Course requirements:** [Session 1 instructions](../../session/s1/session1_research_question_instructions.md)

> These notes record my current research preference and the questions I want to discuss with my teammate. They are not a team-meeting record or an independently verified coursework submission. AI assistance was used to help develop and edit this draft; I will verify the technical claims and references personally before incorporating them into my individual report.

## 1. My priorities

I want a project that is **complete, reproducible and clearly aligned with the instructor's requirements** before attempting an ambitious research contribution.

I would prioritize:

1. **Course compliance:** one well-defined research question and primary comparison, FAR-Trans-based future-purchase Top-10 recommendation, nDCG@10, legitimate literature, a reproducible baseline, an ablation, and honest individual reporting.
2. **Feasibility:** a working end-to-end system within four project sessions, with modest compute and a fallback if the LLM does not outperform the baseline.
3. **Research value:** an interpretable experiment or small extension of prior work. I would rather provide a careful negative or mixed result than introduce a complex method that we cannot evaluate properly.

## 2. My preferred direction

**Working title:** Lightweight Zero-Shot LLM-Based Financial Asset Reranking on FAR-Trans

**Proposed primary research question:**

> For investors eligible under the course's FAR-Trans protocol, does replacing a deterministic history-and-popularity ranker with a frozen zero-shot LLM reranker improve mean future-purchase nDCG@10, when both rank the same candidates using the same pre-cutoff features?

**One main comparison:**

- **Control:** deterministic history-and-popularity ranker.
- **Intervention:** frozen zero-shot LLM listwise reranker, with a documented output-validation and fallback policy.
- **Held fixed:** evaluated users, eligible asset universe, ordered candidate lists, pre-cutoff feature values, prediction horizon, relevance labels and nDCG@10 scorer.
- **Outcome:** paired difference in mean nDCG@10 between the two complete ranking pipelines.
- **Output:** a valid ordered Top-10 asset list for each eligible user, following the instructor's final eligibility and submission rules.

I prefer this direction because it allows us to implement the conventional path first and test whether a single additional LLM ranking stage provides useful incremental value. We would not need to fine-tune an LLM, build a graph model from scratch or run a large matching study.

This is **a proposal, not an assertion that LLMs will perform better**.

## 3. Alternatives I considered and why I would not start with them

| Direction | Potential value | Why I would not choose it as the initial primary experiment |
| --- | --- | --- |
| **A. Zero-shot LLM vs deterministic conventional ranker** (**my preference**) | Direct course benchmark, simple causal contrast between ranking rules, complete conventional fallback | Research novelty is limited; a weak baseline could make any LLM gain unconvincing |
| **B. Two history representations for the same LLM** | Tests whether formatting or recency emphasis affects the use of transaction histories | Requires two inference conditions, careful equal-information checks and additional prompt controls; one-event histories may offer little representation difference |
| **C. Matched wrong-user history swap** | Tests whether the LLM uses investor-specific signals rather than coarse category/activity patterns | Requires donor matching, temporal checks, eligibility filtering and a more complex interpretation; the matched-control idea is not entirely new |
| **D. Combined LLM encoder and ranker** | More architectural flexibility | Too much engineering and evaluation work for the initial four-session course scope |

I would keep B as a possible **small follow-up** after the baseline pipeline works, and C as **future research**, not as additional primary hypotheses in our first report.

## 4. Planned minimal implementation

**Shared pipeline:** FAR-Trans records available before cutoff (T) → candidate generation → identical per-candidate feature table → conventional ranker or zero-shot LLM reranker → Top-10 lists → shared nDCG@10 evaluation.

- **Candidates:** start with a reproducible pre-cutoff popularity-based retrieval rule; verify candidate coverage and do not inject future positive assets into candidates.
- **Features:** use only fields demonstrably available before the prediction time. The current shared plan proposes prior asset purchases, historical category affinity and normalized purchase popularity. Both ranking arms must receive the **same** values.
- **Control score:** a fixed, clearly specified deterministic function of the same features; report tie-breaking rules.
- **LLM:** one selected and pinned instruction model, one frozen zero-shot prompt, bounded parsing/retry behavior, unique valid asset codes only, and logging of fallback rate and inference cost.
- **Baseline check:** if feasible, include an established non-LLM recommendation method as a *reference* comparison, without creating another primary research question.
- **Ablation:** the core LLM-off condition restores the deterministic ranker. If the instructor expects a distinct component ablation, a low-cost popularity-only control could test the value of historical features in the conventional system; it would **not** prove what the LLM internally learned.

The official split, horizon, candidate and user eligibility rules, repeated-purchase policy and full-cohort submission requirements must be confirmed **before** final evaluation. Any provisional development split must be clearly labeled as such.

## 5. Why I think this can make a modest research contribution

Prior work such as **LLMRank** studies zero-shot LLM ranking in consumer domains. **FLARKO** studies language-model-based financial recommendations on FAR-Trans with a more heavily adapted graph-based system. The question I would like to test is narrower: **does a frozen, untrained LLM ranking step improve future-purchase ordering over a transparent rule when the candidate list and point-in-time feature table are identical?**

A positive result would justify further examination of the value-versus-cost tradeoff for this specific setup. A negative result could show that a lightweight rule is sufficient under these limited inputs. Neither outcome establishes investment suitability, profitability or general superiority of LLMs.

**Reading anchors to verify personally before submission:**

- Sanz-Cruzado, Droukas & McCreadie (2024), [FAR-Trans](https://arxiv.org/abs/2407.08692).
- Hou et al. (2024), [Large Language Models are Zero-Shot Rankers for Recommender Systems](https://arxiv.org/abs/2305.08845).
- Jiang et al. (2025), [Beyond Utility: Evaluating LLM as Recommender](https://arxiv.org/abs/2411.00331).
- Spadea & Seneviratne (2025), [FLARKO](https://arxiv.org/abs/2510.15993).
- Wang et al. (2026), [Conv-FinRe](https://arxiv.org/abs/2602.16990).

The initial literature map is shared in [docs/research-plan.md](../../docs/research-plan.md). I have **not yet completed my independent source-by-source verification** for the individual report, and I am not claiming this ranker comparison is a new algorithm.

## 6. Risks and practical safeguards

| Risk | What I would check or do |
| --- | --- |
| The conventional control is too weak | Keep its exact formula visible; where feasible compare with an established traditional baseline as secondary context |
| Candidate lists miss future purchases | Report candidate recall and an oracle Top-10 ceiling on an approved evaluation slice |
| LLM costs or latency exceed our budget | Test a small permitted development sample, estimate full costs, freeze one model/prompt, and retain conventional Top-10 fallback |
| Output is malformed or assets are invented | Restrict outputs to fixed candidate IDs, validate and repair consistently, report invalid-output/fallback rates |
| Future data leak into ranking features | Build features strictly before cutoff; independently inspect date fields, snapshots and eligibility |
| Rules are not yet announced | Do not claim official benchmark scores or invent splits, relevance labels, sample eligibility or submission conventions |
| A positive improvement is overstated | Report paired differences and uncertainty; distinguish prediction of purchases from investment benefit |

## 7. Four-session plan I would support

1. **Session 1:** review the research question and literature, personally validate one real FAR-Trans record, discuss the proposal with my teammate, and submit my own report and native AI session export.
2. **Session 2:** agree on the official protocol, implement and validate deterministic candidate generation/ranking/scoring, test no-leakage checks and candidate coverage.
3. **Session 3:** freeze one model and prompt, run zero-shot reranking on the approved evaluation cohort, retain the baseline output, and record errors, runtime and costs.
4. **Session 4:** evaluate paired Top-10 results, analyze uncertainty/failure cases, and deliver the team code, report, presentation and required predictions.

## 8. Questions I would like my teammate to challenge

1. Do you agree that this simpler ranker comparison best balances **course marks, completion risk and research value**, or do you see a stronger feasible alternative?
2. Is the deterministic history-and-popularity ranker a fair and sufficiently informative main control? Which traditional method would provide the most useful extra reference?
3. What is the smallest genuinely interesting extension we might try **only after** the primary comparison runs reliably?
4. Which work should each of us own independently, and which components should live under `shared/`?
5. Do you see any overlooked leakage, candidate-generation, LLM availability or official-protocol risk?

## 9. Open items and provenance

- **Personal verification pending:** official transaction record, exact bibliographic claims and their applicability to our planned setting.
- **Instructor protocol pending:** split, eligible users/assets, purchase window, output conventions and whether a reduced LLM evaluation sample is allowed.
- **Team discussion not yet recorded:** this file represents **my proposed position**. We should record actual teammate feedback, agreements and remaining disagreements in [docs/team-decisions.md](../../docs/team-decisions.md) only after our discussion.
- **No model experiment claimed:** dataset-audit results and prospective methodology are documented separately; no LLM inference, nDCG outcome or benchmark improvement is asserted here.
