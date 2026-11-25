# Identifier-binding sensitivity in zero-shot financial asset reranking

Chen Fengru · HSE LLM4Rec · Session 3 individual report draft

## Abstract

I study identifier binding in a zero-shot reranker on a historical FAR-Trans split. April300 pairs an identity alias assignment with a fixed permutation for 300 users, preserving the original candidate rows, features and decoding settings. The independently audited run sealed 600 slots. Among 299 pairs with two valid model outputs, mean asset Overlap@10 was 0.323411, Top1 agreed for 127 pairs and the full Top10 order agreed for one. A single interruption in A1 used the frozen Control fallback. The completed evidence supports ranking sensitivity in this setting. Purchase accuracy, candidate coverage and comparison with classical controls are pending separate authorization.

## Introduction and research question

An LLM reranker must identify the items it selects as well as rank them. If the identifiers carry no intended information, reassigning them should preserve the asset ranking after each arm's inverse mapping. I ask whether that property holds for frozen April300 inputs and, after outcome access is authorized, whether the reranker improves purchase nDCG@10 over a matched deterministic control. The second question also compares the two alias bindings, with the user as the paired unit.

## Related work

FAR-Trans provides public pricing and retail transaction data for comparative research on financial asset recommendation. Its benchmark motivates time-based purchase evaluation with classical reference methods. [Sanz-Cruzado et al. (2024)](https://arxiv.org/abs/2407.08692)

Hou et al. study LLMs as zero-shot conditional rankers and observe prompt-position and popularity sensitivity. My ablation changes the alias-to-asset binding at fixed positions, with a fixed alias vocabulary and numerical inputs. [Hou et al. (2024)](https://arxiv.org/abs/2305.08845)

## Method

**Cohort and prompts.** The frozen historical split contains 300 users, 763 eligible assets and a fixed ordered Top50 per user. Features use data strictly before 2021-04-01. Each prompt provides prior asset buys, category affinity and normalized popularity. A0 uses the identity assignment for `C01`–`C50`. A1 applies a fixed permutation with seed 3101. Both arms preserve positions, values, prompt structure, model and decoding settings. This is the single identifier-binding ablation.

**Matched controls.** Deterministic Control ranks the same inputs by capped buys divided by three, plus category affinity and normalized popularity. The buy cap is three, and the frozen candidate index breaks ties. The candidate-order control takes the first ten assets of the original Top50. Each LLM arm inverse-maps a strict valid completion with its own mapping. Every invalid or failed arm uses the original asset-ID Control list.

**Sealed run.** The run used Qwen2.5-7B-Instruct-4bit snapshot `c26a38f6a37d0a51b4e9a1eb3026530fa35d9fed` with CPython 3.12.12 and MLX 0.32.4 on an Apple M4 Pro. Decoding used temperature 0, generation seed 0, a 512-token cap, batch size 1 and a fresh unquantized KV cache. The pinned runner reserved one slot per arm per user. After a power-related interruption, same-run recovery sealed the uncertain A1 slot as an error and dispatched only the 140 unreserved slots. The active wall time across the two segments was 38 min 59 s, including checks and model loads and excluding the pause. No per-method baseline runtime has been measured.

**Outcome definition.** After separate authorization, truth will retain distinct eligible Buy pairs in `[2021-04-01, 2021-05-01)` using Starter ISO calendar days, exact full-row deduplication and exclusion of negative reconstructed transaction IDs. Repeat purchases remain eligible. Truth keeps empty users and eligible assets outside the Top50. Binary nDCG@10 uses the full eligible truth for IDCG, assigns zero to empty truth and reports a separate mean over the common nonempty subset. All 300 pairs, including the A1 fallback, contribute to the primary course outcome.

## Experiments

For LLM on versus off, compare A0 with deterministic Control on the same users and candidates. Report A1 minus A0 for the ablation and compare both LLM arms with the candidate-order control. For each paired difference report the mean and counts of positive, negative and zero differences. For A1 minus A0, the planned exploratory 95% percentile interval resamples paired users 10,000 times with seed 20261121. The eight classical arms use the original Starter score, tie and recency rules. Top50 variants constrain each user's eligible candidate scope before ranking.

| Method | Ranking scope | nDCG@10, all 300 | nDCG@10, common nonempty subset |
| --- | --- | --- | --- |
| Deterministic Control | Frozen Top50 | PENDING | PENDING |
| LLM A0, identity | Frozen Top50 | PENDING | PENDING |
| LLM A1, permutation | Frozen Top50 | PENDING | PENDING |
| Original candidate-order Top10 | Frozen Top50 | PENDING | PENDING |
| Starter Popularity | Full eligible universe | PENDING | PENDING |
| Starter CBF | Full eligible universe | PENDING | PENDING |
| Starter Latest Buy | Full eligible universe | PENDING | PENDING |
| Starter Latest Buy or Sell | Full eligible universe | PENDING | PENDING |
| Starter Popularity, Top50 | Frozen Top50 | PENDING | PENDING |
| Starter CBF, Top50 | Frozen Top50 | PENDING | PENDING |
| Starter Latest Buy, Top50 | Frozen Top50 | PENDING | PENDING |
| Starter Latest Buy or Sell, Top50 | Frozen Top50 | PENDING | PENDING |

The common nonempty count and all accuracy values are pending. The final table will display four decimal places while private JSON retains unrounded values.

**Verified label-free results.** Raw validity was 300/300 for A0 and 299/300 for A1. The paired table in the order both valid, valid-to-invalid, invalid-to-valid, both invalid is (299, 1, 0, 0). The A1 minus A0 invalidity difference was +0.3333 percentage points, and two-sided exact McNemar gave `p = 1` with one discordant user. A0 and A1 had 300 and 299 native-complete slots, respectively. A1 had one operational error and one Control fallback. Among the 299 both-valid pairs, mean asset Overlap@10 was 0.323411, exact ordered Top10 agreement was 1/299, Top1 agreement was 127/299, and mean same-position agreement was 9.73%. [Label-free analysis and reproducibility](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/26)

## Discussion and failure analysis

The asset-level overlaps and order differences show sensitivity to the selected alias permutation for this model, prompt and cohort. One operational discordance gives little information about a binding effect on strict validity. The interrupted slot supplies evidence about recovery and fallback behavior. Purchase accuracy, investment suitability and generalization to other permutations remain unevaluated.

**Pending retrieval and ranking analysis.** Macro Top50 coverage averages covered truth fractions among users with positive truth. Micro coverage divides the count of covered relevant user–asset pairs by all eligible relevant pairs. The Top50 oracle ranks relevant in-pool assets first up to rank ten and uses the same full-truth IDCG. Its upper bound applies to rankers confined to the pool. Report it for all users and for nonempty truth, together with empty truth and zero in-pool positive counts. Then separate retrieval limits, ranking shortfall, invalid output, operational failure and Control fallback. Use the first case in frozen order for each category when available, including unchanged ranking, changed ranking with unchanged nDCG, improved nDCG, decreased nDCG and out-of-pool positives. Retain examples privately.

**Leakage and reproducibility.** March development and April evaluation use disjoint cohorts and outcome windows. April features can use March as past history. Earlier HW2 June histories may contain April activity, and project-wide prior exposure is uncertain. Official final data and hidden outcomes are outside this evaluation. Strict Windows source-provenance comparison was refused because seven raw file hashes differ across line endings. The separate saved-run check found matching ordered pools and serialized feature rows for all 400 March and April users. The inference and evaluation sources are pinned to `b268b8fa` and `b8482ab`, respectively. [Frozen protocol and hash inventory](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/24)

**Personal check to perform.** For one invented user, suppose eligible truth contains two assets, only one in Top50. If that asset appears at rank two, calculate DCG as `1/log2(3)` and IDCG as `1 + 1/log2(3)`. The expected nDCG is 0.3869. Moving the asset to rank one gives the constrained oracle 0.6131, with the same IDCG. Check the arithmetic independently and compare with the synthetic scorer output. Personal verification status and observation are pending the student's own check.

## Team decisions and individual contribution

The frozen decisions include the cohort and candidate scope, single alias permutation, matched Control, and pairing and fallback policy. Chen's track focuses on the reranking experiment, native run and recovery evidence, and the April analysis adapters. Yuqi's independent evaluator, saved-attempt auditor and statistical implementation are used with their source pins. The student should confirm the individual contribution statement and add the outcome of the personal check before submission.

## AI Usage Disclosure

Codex assisted with source review, adapter scaffolding, synthetic tests, reproducibility documentation and drafting. The final submission should include the actual available AI-session export and record which claims the student personally checked. This text is a working draft. The separate `homework3.md` was unavailable in the local checkout during preparation; the draft follows the supplied Session 3 requirements and the [course project brief](../session/project_FKN.md) and is sized for the five-page body limit excluding references.

## References

1. Sanz-Cruzado, J., Droukas, N., and McCreadie, R. (2024). *FAR-Trans: An Investment Dataset for Financial Asset Recommendation*. IJCAI Workshop on Recommender Systems in Finance. [arXiv:2407.08692](https://arxiv.org/abs/2407.08692)
2. Hou, Y., Zhang, J., Lin, Z., Lu, H., Xie, R., McAuley, J., and Zhao, W. X. (2024). *Large Language Models are Zero-Shot Rankers for Recommender Systems*. ECIR 2024. [arXiv:2305.08845](https://arxiv.org/abs/2305.08845)
