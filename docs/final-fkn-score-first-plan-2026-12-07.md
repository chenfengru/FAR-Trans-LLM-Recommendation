> **8 December 2026 closeout — accepted bounded scope.** Yuqi accepted Performance Lead in comment 7498252509: existing restricted Latest Buy, Item-CF and three-feature Control on identical sealed pools, fixed H1/H2/H3 using the same accepted LLM outputs, independent acceptance/metrics and final FKN readiness. No additional recency/frequency baseline, candidate-union search, LightGBM, broad tuning or extra model calls is committed. Chen leads paper/defence and actual Mac LLM execution. Optional work below is historical/proposed, not an accepted obligation. H1/H2/H3 and real execution still require their recorded protocol/data gates. The acceptance supersedes pending-Yuqi wording below; prior text is retained for provenance.

# FKN final evaluation — score-first plan with a substantive LLM component

7 December 2026 | Chen Fengru and Xia Yuqi | **Proposed team plan for review; documentation only, no execution authorization.**

## 1. Why the priority changes

Instructor feedback: [FKN_PROJECT_FEEDBACK.md](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/blob/instructor/fkn-project-feedback/FKN_PROJECT_FEEDBACK.md) (blob 642d765df064911026422c0e5bfdb8eec85fd43b).

The paper should lead with the completed controlled negative comparison: feature-only Qwen3-4B A0 nDCG@10 0.026427406589756088 versus matched deterministic Control 0.04009407540839295. April alias sensitivity is separate, not evidence of position bias or the cause of the negative result. Show the actual repeated alias, parser decision and served fallback from the historical completed run. Credit completed artifacts for each member. Do not make the paper depend on a new positive result.

**The remaining performance objective is to maximize the final official ranking score with a substantive LLM component.** The team understands the performance portion to be 50% of the final-project assessment; verify the exact current rubric, metric, normalization, submission constraints and permitted model-selection protocol when the instructor releases the new FKN cohort. The instructor explicitly requires that new cohort for final evaluation. May/July development cannot substitute for it. Preserve all earlier evidence; no tuning on previously exposed official September–October outcomes or on new final labels.

## 2. Two distinct tracks

- Paper: completed controlled comparison is the main result; alias finding, concrete served-output failure, bounded constrained-decoding reliability results and limitations support it. Optional factorial robustness experiments are deprioritized. Any new final comparison is reported honestly, including negative results.
- Score: improve candidate coverage and ranking, then integrate the frozen history-aware Qwen3 as an actual decision-making signal. A CPU-only winner is a comparator, never silently the submitted LLM system. No decorative LLM explanation, zero-weight LLM, or unused LLM feature qualifies as the required component.

## 3. P0: CPU screening (Yuqi)

First reuse the authorized historical retrieval and scorer infrastructure (#40/#41/#43); distinguish reported historical aggregates from independently rerun evidence. July Recent-Buy50 + Latest Buy 0.080627 is development-only, not comparable numerically with A0 across cohorts.

Once applicable data access and development scoring permissions are agreed, screen a small declared set:
1. Restricted Latest Buy, existing three-feature Control and Item-CF on the same sealed Recent-Buy50 pool.
2. Recency/frequency blend using strictly as-of Buy history. Candidate scores use per-user rank normalization or deterministic rank fusion; fix tie-breaking by original asset identifier. Compare simple predeclared settings, not unconstrained search.
3. Separately test a small candidate-retrieval union (recent buys, co-purchase/Item-CF, as-of popularity fill) against Recent-Buy50, with the same eligible universe and fixed pool size. Report Recall@50/oracle nDCG@10 as retrieval diagnostics and actual CPU nDCG@10; recall is not ranking gain.

Optional P1: one small LightGBM ranker only if leakage-safe temporal training snapshots, sufficient positive groups, environment and time already exist. Fit only on strictly earlier authorized labels; features/popularity/CF statistics computed as of each snapshot, no future or final labels. Use fixed small model/budget, compare against CPU simple baseline, skip if it delays final readiness. No broad hyperparameter search.

Keep primary controlled comparison on original pool unchanged. Different candidate pools constitute a separate retrieval/system comparison and cannot reuse LLM rankings from another pool as if matched.

## 4. P0: actual LLM ranking signal and low-cost fusion (Chen)

Finish the published bounded two-call invented-only MLX smoke (#44 fd93e47) after independent review and separate owner authorization. No additional method tuning or synthetic suite. Frozen Qwen3-4B-MLX-4bit V1, independent alias/display mapping, last20 candidate-only Buy events, strict Top10 and stateful constrained decoding remain unchanged.

On the existing proposed fixed May development sample (200 outcome-blind users, seed20261208; first20 nested pilot; 400 maximum Free/Constrained calls including pilot40), after separately approved execution and scoring, reuse the **same sealed constrained Top10 outputs** to evaluate hybrid rankings without any additional LLM calls. Do not modify the existing matched experimental protocol or its primary contrast. Treat hybrid screening as a separately declared development-only selection analysis; freeze variants before label access.

Let B be the strongest declared eligible CPU ranker on the same candidate pool, with complete rank over 50 assets. Let L be the strict decoded LLM Top10. For candidate i define B(i)=1/(10+rank_B(i)); L(i)=1/(10+rank_L(i)) for ranked candidates, otherwise 0. Proposed fixed fusion variants:
- H1: score = B(i) + 0.25 L(i).
- H2: score = B(i) + 0.50 L(i).
- H3: protect the first three B items in order; fill remaining seven slots using H2 over the remaining candidate pool.

All variants use original asset IDs, deterministic tie-breaking (CPU rank, then original asset ID), unique eligible Top10 and a positive LLM contribution. These are proposals for joint pre-registration, not measured improvements. No pure CPU route is a selectable final LLM model. Track unserved LLM slots explicitly; for the controlled no-fallback primary comparison retain agreed zero system utility. For a separate deployment hybrid, any CPU fallback on invalid/unserved LLM output must be explicitly permitted and prespecified, reported as fallback with coverage, and scored as the actual served list; otherwise retain zero utility. Do not mix the two estimands or silently replace failed attempts.

Report CPU-only, constrained-only and each hybrid's matched all-user nDCG-based score; paired difference vs CPU; coverage; proportion of users with LLM-induced Top10 membership/order changes; valid-ranking rate, latency and call counts. Include common-valid only as secondary. A positive fusion weight is necessary but not sufficient: verify actual changes attributable to LLM and disclose where none occur. Reject decorative/no-effect configurations. If no hybrid improves CPU, report that result and select the best eligible substantive LLM system under course rules; do not pretend pure CPU is LLM.

## 5. Selection, budgets and final FKN run (joint)

- Lock development dataset/window, permissions, pool definitions, CPU candidates, fusion variants, metrics and tie-breaks before scoring; May [2021-05-01,2021-06-30) is exposed development. Use CPU-only pre-cutoff screening to narrow candidate pools first; no extra May model calls beyond approved 400 budget. If a changed pool requires fresh LLM outputs, propose a separate explicit budget/authorization or defer that experiment. Never reuse rankings across changed pools.
- Primary selection objective is matched all-user development score with disclosed invalid/unserved conventions; use paired uncertainty and service/latency as diagnostics. In a near tie prefer the simpler lower-cost eligible model using a predeclared tie rule. Select only on authorized development evidence. No final-cohort leaderboard probing, label-guided revisions, or post-hoc method changes based on final outcomes.
- Once new FKN instructions arrive, confirm cutoff, available data, eligible assets/users, metric, LLM requirement, file format, deadlines and allowed number of submissions. Freeze final method/config, exact source revision and data/selection pins before final execution; do not assume the new cohort has 200 users or a 400-call limit. Set a separate official run budget appropriate to actual rules and resources. Use the best admissible LLM-containing pipeline, not necessarily the experimental primary arm.
- Preserve exact command, settings, commit, predictions and evaluator output via approved artifact access; no user-level records/labels/predictions in Git history. Prediction sealing and independently accepted evidence precede separate label/scoring permission where applicable. Include the same-information CPU ablation in the paper if permitted.

## 6. Work split and immediate schedule

| Priority | Chen | Yuqi |
| --- | --- | --- |
| Now (parallel) | Smoke source/review and exact two-call authorization readiness; prepare fixed fusion formulas/model-free test plan | Targeted V1.1 + smoke review; confirm data-owner Route A/B and actual FKN score rules; plan bounded CPU screening |
| After authorized data prep | Verify trusted pool/profile seals and run approved pilot | Reconstruct/validate as-of input and independent trust pins; CPU reference and screening |
| After pilot review | Complete authorized matched LLM runs once; reuse sealed rankings for fusion | Independent prediction acceptance, authorized development scoring, matched CPU/hybrid comparison |
| Before new FKN run | Freeze selected substantive LLM system; estimate official run budget | Verify selection evidence, new FKN rules, cohort and final scoring protocol |
| Final | Execute authorized final pipeline, document model contribution | Independently validate final served rankings and authorized evaluator output |

Deadline recorded in #39: 14 December 2026, 24:00 MSK; defence 15 December. Aim to finish targeted review/permissions and CPU development screening promptly, reserve time for the new FKN release and paper/demo. Do not wait for final results to write the existing negative-result story.

**Decision request to Yuqi:** accept or revise this score-first plan, especially the small CPU candidate set, three fixed hybrid variants, shared pool/score protocol and FKN release readiness. Route A only with explicit applicable owner permission for full-file hashing/CSV decoding; otherwise authenticated pre-cutoff exports under Route B. No actual data access, inference, training, scoring, merge or new final submissions authorized by this document. Keep #43/#44 Draft. AI-assisted planning disclosed.
