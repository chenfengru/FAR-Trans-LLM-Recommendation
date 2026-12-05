# Final project: LLM value, strong baselines, and robustness (revised two-track plan)

**Updated:** 5 December 2026 (supersedes earlier *proposed* G2-first strategy within this Draft PR)  
**Status:** **Team proposal, not an authorization to run experiments.** General instructor feedback received 5 December; the specific new experimental protocol and Yuqi's revised task acceptance are still pending.  
**Confirmed constraints from course/team:** the Final system **must include a substantive LLM component**. Team submission is **14 December 2026, 24:00 MSK**, with defense **15 December 2026**; do not ask again about these confirmed matters. Fine-tuning is optional, and **no future test-period data may be used for fine-tuning**.  
**Repo:** `chenfengru/FAR-Trans-LLM-Recommendation`. This PR changes **documentation only**, not private artifacts or prior experiments.

## 1. Why split the work?

The completed **official frozen A0** zero-shot Qwen3-4B feature-only reranker scored **nDCG@10 = 0.026427406589756088** over 500 official users, compared with its same-candidate/same-three-feature frozen Control **0.04009407540839295**. This is independently saved-output verified and exactly agrees with the unchanged official evaluator; the instructor-supplied LLM ranker **0.035038484130343765** is a reference using different information and model settings, not a matched ablation. The official A0 run, receipts and archived files are immutable. No repeated official-test tuning or retrospective source repair.

A separate label-free A0 diagnosis reported a **5.6613/10** mean Top10 set intersection among **499 model-accepted** users, and A0 choices had a mean original candidate position **19.9970**, compared with Control **11.9030**. Such associations do *not* establish causal position bias.

Recent local **development-only** candidate and ranking audits (G0/G1, *owner-reported historical aggregate results; source logic and 17 invented-only synthetic tests independently reviewed in PR #42, historical metrics not independently replayed*) motivate improving retrieval and recency-aware ranking rather than assuming ID remapping improves nDCG:

- **G0 local branch** `codex/final-g0-retrieval-audit`, reported commit `0e4a46d9f66eb33e0124de4da56af788bc9c6ec7`; nine synthetic tests; local aggregate SHA-256 `003b76b696c89d51ac5b238b9174402e526deb8dae5a7634db24889f21b1c96b`.
- **G1 local branch** `codex/final-g1-matched-ablation`, reported commit `2a6db06bd1b1e7a073f13a42def8699733d7ac28`; 17 synthetic tests and 116,300 matched-pool checks; local aggregate SHA-256 `98b3fde0473efd7a4ce6ac6f68c4809b480daad742a4c045eab519f8ad094d0d`; reported G1 implementation SHA-256 `348cc8154f6480f9024f1c55ca1df676110246189a508d9b8d4ffbb765e56c85`.
- **G1 July development validation**: 10,604 warm users, 1,587 with nonempty truth. Recent-Buy50 recall among nonempty users **88.46%**; Popularity50 **83.33%**; CBF50 **51.07%**; Union50 **82.44%**. All-user nDCG@10 using Recent-Buy50 and three-feature scoring **0.071220**, with pool-restricted Latest Buy **0.080627**. The corresponding unrestricted Latest Buy reference **0.080627**. Oracle all-user nDCG@10 of Recent-Buy50 **0.135362** is a *theoretical ceiling*, not a validated model score.
- **G1 source-composition caveat:** of the 530,200 July Recent-Buy50 candidate slots, **39,027** were historical-prefix slots and **491,173** were popularity-filled slots. Do not attribute recall gain solely to recency.
- **G0/G1 arithmetic distinction:** G0's original token-CBF ranking gave identical Top10 for CBF50 and Union50 on all three development populations; G1 uses a distinct *three-feature* scorer, for which this identity does not hold. G0 and G1 numeric values must never be conflated.
- **Validation limits:** March/May/July cohorts overlap; July results have been observed and are reused *development* evidence, not an untouched independent test. No September–October official labels are permitted for extension model selection.

## 2. Instructor-feedback response: one paper, two complementary tracks

**Teacher's general guidance:** Explore more than one LLM application, consider non-CBF classical methods (collaborative filtering, association rules, matrix factorization, two-tower and PageRank are examples, **not a checklist to implement everything**), then fairly test **one falsifiable claim**. Think as consultants to an investment firm: *where does the LLM add value, which users benefit, and what are the latency/compute costs?* Negative outcomes of a single zero-shot method do not establish that LLMs are universally unhelpful.

### Proposed ownership

| Workstream | Lead (pending acceptance) | Deliverable |
| --- | --- | --- |
| **Track A — Strong non-LLM recommendation and score screening** | **Yuqi**, CPU only | Independently reconcile G0/G1 historical aggregates. Compare the four frozen classical references and **one or two** feasible alternative CPU methods beyond CBF (e.g., item-based collaborative filtering or buy co-occurrence/association). Recency/frequency G2 remains **tentative**, LightGBM optional. Produce one as-of, source-pinned strong **same-information** pool/ranker reference for matched LLM testing. |
| **Track B — LLM's incremental value and robustness** | **Chen**, Mac MLX if separately approved | Inspect encoder/ranker literature and the instructor's examples. Screen at most **two** meaningfully distinct LLM integrations on approved historical development inputs: an asset-text encoder using LLM-derived views **or** a sequential/history-aware LLM ranker with richer pre-cutoff information. Compare to a baseline receiving the *same facts and candidates*. Preserve the 2x2 ID-binding × row-order study as an **explanatory robustness diagnostic**, not a replacement for evaluating recommendation benefit. |
| **Integration, method selection, short paper, defense** | **Both** | Freeze **one** primary intervention/comparator/cohort/metric before an authorized confirmatory comparison; report overall and outcome-blind predeclared user segments, nDCG@10, coverage, invalidity, latency and costs. Attribute negative results narrowly and clearly. |

**Why this division?** Track A ensures the LLM is not compared against an artificially weak CBF reference; Track B tests a meaningful LLM contribution. The final submission must contain an LLM component that **actually contributes a testable feature, retrieval signal or ranking decision**. A purely traditional recommender is not an eligible final method, even when it performs better. Neither G2 nor ID-factorial automatically becomes the final claim.

### Verified instructor examples

The instructor's [FAR-Trans LLM examples](https://github.com/dryjins/RecSys-LLMs/tree/main/project/far-trans-llm) include an **LLM paraphrased-asset-text / TF-IDF encoder** and a **purchase-history/recency LLM ranker**. These are teaching *adaptations*, not guaranteed superior methods or direct official-500-user comparisons. The instructor also mentioned encoder RAG using news: **locate the exact dataset/code and verify source timestamps before claiming it is available or time-valid**. The inspected `encoder.py` paraphrase implementation is **not RAG**.

Keep breadth small and deliberate: first inspect examples and literature; then compare a few inexpensive baselines; then choose one controlled claim. Do **not** spend the submission window implementing full two-tower, MF, PageRank and LambdaMART pipelines simultaneously.

## 3. Evidence status: original experiments are frozen, independent audit is bounded

- **Official Final A0:** feature-only zero-shot Qwen3-4B on the frozen 500-user official cohort: all-user nDCG@10 **0.026427406589756088** vs matched same-candidate/same-three-feature Control **0.04009407540839295**. This establishes a narrow negative result **for this model/prompt/data configuration**, *not* "LLMs do not help recommendation". Official Latest Buy **0.06422460274011026** is a different-candidate classical benchmark, not a matched LLM ablation. [Independent frozen report — merged PR #38](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/38).
- **April300:** historical **Qwen2.5-7B** single ID-alias permutation study, distinct from Final Qwen3 A0. Decoded asset Top10 Overlap@10 reported **0.323411**; identical ordered Top10 in **1/299** both-valid pairs. This is an *alias-sensitivity observation* with one permutation, not evidence of causal position bias, accuracy improvement, or proof of the mechanism behind Final A0's score.
- **G0/G1:** source-only Draft [G0 #40](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/40) and stacked [G1 #41](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/41) safely pushed; Yuqi independently inspected sources and passed **9+8 invented-only tests** in [Draft PR #42](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/42). Original aggregate and provenance bytes were transferred via [approved private Release](https://github.com/chenfengru/FAR-Trans-April300-Independent-Verification/releases/tag/final-g0-g1-original-aggregates-20261202-private-v1) with owner-reported round-trip verification. **Yuqi's independent historical-aggregate download/reconciliation is still pending.** No merge approval or new study permission follows from source review.
- **July G1:** Recent-Buy50 + restricted Latest Buy was reported as **0.080627** on *exposed development users*, **not official Final**; ~92.64% of its candidate slots were popularity fill. Comparisons need to account for pool-relative normalization/tie order. July results do not select the final LLM method.
- **Immutability:** original frozen A0, April300, G0/G1 receipts and historical code/source pins stay intact. No old commits with private paths, private aggregate JSON, per-user scores, prompts, labels or model weights enter Git history. The closed-unmerged PR #32's scientific/exposure gates are **not automatically waived**.

## 4. Track A detailed proposal — CPU baselines and candidate/ranking reference

**Question:** Which strong, low-cost recommender is the appropriate non-LLM comparator, given only permissible information before each prediction date?

1. Retain **Popularity, CBF, Latest Buy and Latest Buy-or-Sell** under the identical development protocol, plus the existing G1 fixed-pool three-feature Control and within-pool Latest Buy. Do not confuse unrestricted and restricted candidate universes.
2. Consider **one** additional CPU candidate, preferably *item-based CF* or *co-purchase/association ranking*. A second method (simple MF/graph ranking) is optional only if data density and time support it. Other algorithms mentioned by the instructor are research possibilities, not mandatory implementations.
3. Freeze cohort, cutoff, eligible items, candidate budget, full-universe IDCG, empty-truth handling, repeat-buy policy and normalizations. Distinguish *retrieval* from *reranking* by matching candidate sets/ranking inputs whenever claiming an isolated effect. Log popularity-fill composition and source/feature pins.
4. Produce all-user and nonempty-user nDCG@10, recall, oracle upper bound **separately**, stability, CPU runtime and methodology/limitations. No tuned selection based on official September–October results.
5. **G2 recency/frequency remains provisional.** A deterministic rule with predeclared weights/ties may be a cheap option. LightGBM grouped LambdaMART requires an independently reviewed chronological training/validation design and separate permission, not a default task.
6. Once permitted, provide Chen a **sealed strong matched baseline**, candidate universe/ordered pool and as-of inputs for Track B. Historical raw data and individual output arrays stay only in the approved private workflow.

**Current execution status:** these extra baseline comparisons and G2 are **not yet run or authorized by this document**. Yuqi must accept or adjust this revised scope.

## 5. Track B detailed proposal — test one LLM benefit, diagnose robustness

### B1. Small LLM-role screen, then one controlled claim

The existing **feature-only Qwen3-4B** is our negative reference for *one* intervention. Before ruling out LLM usefulness, inspect two distinct ways of using one:

- **Encoder option:** generate compact, fact-preserving asset descriptions from **pre-cutoff metadata** and incorporate them into the representation/retrieval pipeline. Matched reference: same original metadata/text without LLM-generated rewriting, with identical eligible universe and historical user context. The teacher's LLM paraphrase+TF-IDF code is a reference *implementation*, not RAG or a full paper reproduction. News-based RAG is **optional only after** verifying the exact teacher example and as-of article availability.
- **Reranker option:** include permitted **chronological purchases/recency and asset metadata** in a zero-shot LLM ranking prompt. Compare on **exactly the same users, candidate pool and supplied features** with a conventional history/recency scorer that has access to the same information. Do not compare a history-rich LLM only with a weaker three-feature Control and call the difference an LLM effect.
- Choose **one** feasible primary claim *before* the planned scored comparison, e.g.: "Given identical candidate sets and pre-cutoff history, a sequential-context LLM changes nDCG@10 versus a time-aware conventional ranker, and the incremental performance/cost differs across predeclared history-activity strata." This can fail; **do not assume improvement**.
- Measure **overall nDCG@10**, nonempty-truth count/subset, original-candidate recall, strict output validity, confirmed EOS, fallback/unserved rates, per-user inference calls/tokens/latency and a defensible cost proxy. History strata are defined from **past data only**, fixed before outcomes are inspected. Include LLM generation amortization (per asset for encoder vs per user for reranker) when relevant.
- Avoid a sham LLM step. The submitted system must genuinely use LLM-derived signals or decisions, and its contribution should be isolated by an ablation. If a bounded attempt does not improve ranking, say so without a universal negative generalization.
- Optional fine-tuning is **not required**. Do not train/fine-tune on future September–October test-period data or select new variants from observed official labels.

### B2. Supporting 2×2 ID-binding × row-order diagnostic (still proposed)

For a predeclared, outcome-blind historical development cohort and **one exact frozen prompt/MLX configuration**, use:
- **I0:** original alias-to-asset mapping M0, original row order P0;
- **I1:** shuffled alias labels M1, original P0;
- **I2:** **M0 unchanged**, shuffled row order P1 (moving a row must never renumber its alias);
- **I3:** **same M1**, **same P1**.

Preserve the canonical 50 assets and per-asset numeric values; seal bijection/inverse, independent alias/presentation/prompt/token hashes, EOS/status/fallback and asset-space Control Top10. HW3 prompt format and official Final A0 prompt format are **not byte-identical**: select one versioned new format for this experiment; **I0 is not an official A0 replay**. Invented-only invariance tests precede any authorized private cohort selection. Report paired decoded Top10 overlap/order/rank movement plus a prespecified factorial effect, clear incomplete/fallback denominators and limited repeat-run noise. ID stability is a reliability question, **not automatically a relevance gain**.

The earlier 50×4+10-repeat budget (210 calls maximum) is a **proposal, not an approved run**; postpone if the main LLM value comparison needs the limited compute budget. The prior April300 300 users and official 500 must not be reused for adaptive prompt/seed tuning.

## 6. Authorization, evidence, and short-paper scope

**Teacher's 5 Dec message is instructor-wide guidance, not a specific execution authorization.** Before new private-data access, label scoring, training, or model calls, both owners must review the proposal and obtain applicable approval under the still-unresolved scientific/exposure gates recorded in the closed-unmerged #32 and Draft #39. Source/documentation editing does not itself grant permission.

- **No official holdout reuse:** the September–October official cohort has already been scored, so those disclosed outcomes cannot guide LLM prompt choice, new methods, hyperparameters, or selective subgroup claims. March/May/July are overlapping, previously inspected development windows, not pristine validation. If no authorized independent split is available, report this limitation rather than claiming unseen generalization.
- **Fair comparison:** predeclare a *small* exploration screen, then the **single primary claim**, cohorts, same-information classical comparator, pool size, evaluation and stop rules; separate exploration from confirmation. Always distinguish official Final 500 scores from historical July development scores.
- **Scientific narrative:** financial-firm motivation → brief literature/teacher examples → a few grounded CPU/LLM method alternatives → one carefully matched LLM intervention → subgroup/cost analysis → ID robustness as limitation/mechanism → bounded deployment recommendation.
- **Time:** user-confirmed submission **14 December 2026, 24:00 MSK**; defense **15 December**. The earlier ambiguity and the 2 Dec preliminary feedback checkpoint are historical, resolved for team planning; do not ask the teacher to choose the final method for us.
- **Instructor feedback questions (if needed):** is *LLM incremental value + controlled robustness* the right short-paper scope, and what one separately permitted, predeclared experiment is realistic before submission? No need to ask again whether LLM is mandatory or what the deadline is.
- **Fallback if no approval in time:** publish only already completed authorized findings, describe unfinished experiments as proposed, and do not manufacture a fresh "official" benchmark score.

**Not claimed:** no additional CF/MF/graph experiment, G2 ranking optimization, new LLM encoder/ranker inference, ID-position factorial run or teacher-specific approval has happened as a result of this doc revision.

## 7. Immediate action list (pending = not authorized/completed)

- [x] Original A0 saved-output acceptance/scoring archived on `main` via PRs #37/#38.
- [x] G0/G1 source-only PRs #40/#41 pushed; Yuqi's independent source/synthetic review 9+8 PASS in Draft #42.
- [x] Original G0/G1 aggregate/provenance evidence handed off in a private Release, owner download-byte verified.
- [ ] Yuqi independently downloads, verifies original private G0/G1 aggregates and source maps, reconciles historical result claims; no pin relaxation or fabricated replacement.
- [ ] Yuqi **explicitly accepts or revises** Track A's CPU non-CBF screening and independent review of LLM/ID contracts; Chen agrees Track B's LLM role screen and scope.
- [ ] Both inspect 2–4 representative research papers and the instructor's **actual** encoder/ranker examples; check whether there is a separate properly timestamped news/RAG example before proposing it.
- [ ] Under appropriate data/execution approval, predeclare and freeze one tiny historical development comparison matrix and the eventual single paper claim; new experiments remain NO-GO until then.
- [ ] If approved, complete **one** robust matched LLM-vs-strong-baseline contrast, not five uncontrolled alternatives; defer costly LightGBM and the 210-call ID factorial if necessary.
- [ ] Independent result validation, paper, presentation and final checklist for **14 Dec, 24:00 MSK** and defense on **15 Dec**.

**Privacy:** Never publish official labels, per-user scores/outputs, real user/asset records, private absolute paths, native receipts, weights or credentials in Git commit history. AI-assisted planning disclosed.
