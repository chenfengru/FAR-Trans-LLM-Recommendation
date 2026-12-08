# Final FKN score-first follow-up: temporal learning-to-rank and teacher comparison

8 December 2026 | Chen Fengru and Xia Yuqi | Proposed new bounded development scope; review before execution.

## 1. Hard requirements and current evidence

Chen confirms two course requirements: the final ranking must strictly exceed the teacher's supplied LLM ranker to receive benchmark points, and the final method must contain a substantive LLM component. Treat both as hard planning constraints; obtain the current written instructor rule and exact threshold/tie semantics. The archived November rubric describes rank-based 50-point scoring; it does not establish this newer threshold. Do not equate beating Latest Buy with beating the Supplied Ranker.

The [frozen May200 report](final-may200-frozen-comparison-2026-12-08.md) is immutable: Latest Buy 0.128665279554, H3 0.128119595091, Constrained 0.100797193783, Free 0.076365577285. H3 is the best tested LLM hybrid but does not outperform Latest Buy; no evidence of a gain or equivalence. The [old September500 report](final-results/frozen-a0-20261202/REPORT.md) records instructor Supplied Ranker 0.035038484130343765 and Latest Buy 0.06422460274011026. Those values belong to the old official September cohort, not May/July or the new final cohort. No cross-window threshold comparison. Preserve #44 inference and #45 scoring artifacts; no reopening/tuning of the frozen run.

## 2. P0 — Confirm the official cutoff BEFORE fixing final training scope

Request the new FKN package/announcement from the instructor or LMS and record its version/link/checksum. The [instructor feedback](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/blob/instructor/fkn-project-feedback/FKN_PROJECT_FEEDBACK.md) explicitly requires the new cohort. At drafting, it is not present in the inspected repository; release elsewhere is unknown.

- Exact cutoff T (date, timezone/date interpretation), inclusive/exclusive boundaries, target horizon and endpoint, official user list/cohort size, eligibility, duplicate/negative-ID handling, repeat-purchase policy, allowed training data and exclusions.
- Whether September–October 2021 remains the target window with new users or the cutoff itself changes.
- Exact teacher Supplied Ranker version/model/revision, prompts, retrieval/candidate policy, decoding/fallback, reference predictions or official aggregate on the **new** cohort; all four teacher classical references; metric denominator, submission schema and official evaluator.
- Confirm strict beating criterion, LLM requirement, ranking/timing rules, number of submissions and deadline. Existing team deadline record: Dec 14 24:00 MSK, defense Dec 15; verify latest.
- Publish a data-free protocol record with source hashes, approved scope, dates, split membership digest and evaluation commands before training/evaluation. If new cutoff differs, revise temporal plan **before** execution. No use of official future labels to select features, fit, tune, or probe submissions.

Old official reference only: cutoff 2021-09-01, target [2021-09-01,2021-10-31), 500 users. Do not assume it governs the new cohort.

## 3. P0 — Proposed development time split (60-day labels, end exclusive)

| Snapshot cutoff | Target window | Role |
|---|---|---|
| 2021-03-01 | [2021-03-01,2021-04-30) | Training |
| 2021-04-01 | [2021-04-01,2021-05-31) | Optional training augmentation |
| 2021-05-01 | [2021-05-01,2021-06-30) | Training |
| 2021-06-01 | [2021-06-01,2021-07-31) | EXCLUDE from July validation fit (overlap); eligible only for permitted final refit |
| 2021-07-01 | [2021-07-01,2021-08-30) | Temporal development validation |
| 2021-09-01 | [2021-09-01,2021-10-31) | Old official reference ONLY; hypothetical new cutoff, not confirmed |

Use March + May full warm cohorts first, optionally April only under a predeclared rule. Historical G0/G1 aggregates imply 18,471 user-window training groups and up to 923,550 candidate rows at Top50; not independently built training rows. July historical 10,604 warm users/1,587 nonempty; use full CPU validation and a fixed outcome-blind July200 sample for matched LLM comparisons, if approved. Repeated users across snapshots are not independent; July and May are exposed development, not untouched holdouts. Optional overlapping training windows duplicate events across snapshots; disclose/track overlap and avoid counting rows as independent users. No label-informed sampling.

For every snapshot t, features, retrieval, eligible assets, popularity, CF, category metadata and profile must use strictly pre-t information. Binary labels are distinct eligible future Buy assets within the declared window. Full eligible truth remains the IDCG denominator, including out-of-pool targets. Retain all users/empty truths in evaluation; document any training treatment of all-zero groups. Train target end <= validation cutoff, not merely train cutoff < validation cutoff. No future-derived feature normalization, vocabulary, category backfill or leakage across joins. Verify dates and source bytes, group by (snapshot,user), log label coverage and candidate recall. Preserve exact dedup/exclusions. Raw truth and user-level outputs stay private.

After validation and method freeze, final refit may use all permitted completed pre-T snapshots (including June/July if their label windows end <= T), including historical data before March for features, only if official rules allow. No August 60-day snapshot if T=September 1. Refit protocol frozen in advance; no scoring/tuning on old September500 or new official labels. Unknown cutoff is a gate, not permission to assume September 1.

## 4. P0 — Teacher comparison is mandatory

Two comparisons have distinct purposes:
1. **Official-style system comparison:** reproduce teacher Supplied Ranker with its actual original model/prompt/candidate/fallback protocol on exactly the same development users, cutoff/horizon, eligible universe, labels and official nDCG definition as H3/new hybrid. Teacher and team retrieval may differ if allowed; disclose coverage, candidate policy and fallback. Prefer teacher-supplied predictions/metrics on the exact protocol when available. Run all four teacher CPU references (Popularity, CBF, Latest Buy, Latest Buy or Sell) under the same protocol; keep supplied and restricted Latest Buy distinct.
2. **Matched component ablation:** same ordered candidate pool/information, learned CPU ranker alone versus CPU + frozen Qwen3 constrained signal, plus existing Latest Buy/H3. Do not call a modified teacher prompt/candidate pipeline the official Supplied Ranker; any matched adaptation is a separate labelled control.

Prioritize teacher package feasibility and same-May200 comparison using existing immutable H3 outputs (no team LLM rerun). Then July200 with fixed cohort/order and teacher/selected hybrid predictions. Report exact absolute difference to teacher, paired 95% bootstrap where per-user teacher outputs are available, all-user and nonempty means/counts, service coverage, invalid/fallback outcomes, timing and actual LLM-induced changes. If teacher outputs or runtime are unavailable, explicitly block the matched claim; do not substitute historical 0.035038 or assume teacher performance from classical baselines. Do not run the old supplied adapter's truth-reading preparation path for inference; use reviewed outcome-free preparation / separated evaluator, preserve its actual model and ranking semantics. No scoring without applicable data access and explicit scope. A development win is evidence, not proof of final threshold.

## 5. P1 — CPU learning-to-rank and substantive LLM

Yuqi proposes a bounded CPU screen: existing restricted Latest Buy, one fixed recency-frequency rule, one small LightGBM LambdaRank configuration (CPU; verify package/environment), same Recent-Buy50 pool initially. Features: days since last Buy, Buy counts 7/30/90 days and lifetime, recency rank, category affinity, pre-cutoff popularity, optional existing co-purchase/Item-CF only if time-safe. Freeze feature definitions, missing value rules, group labels, hyperparameters, seed, tie policy, CPU budget and validation selection rule before fitting. No broad search or candidate-union expansion unless separately approved. July full CPU comparison: nDCG@10, nonempty, recall@50/oracle, timing; choose strongest admissible CPU reference by predeclared rule. Stop/retain H3 if learned CPU fails to justify complexity.

Chen retains the verified Qwen3-4B-MLX-4bit history-aware constrained module and actual positive rank signal. Candidate proposal: apply frozen H3 rule (protect CPU Top3; fill seven via B+0.5L, B=1/(10+CPU rank), L=1/(10+LLM rank) or 0 if absent; CPU rank then asset tie) to selected learned CPU ranker. This is a new development variant, not the already-scored H3. Verify actual top10 membership/order changes; CPU-only is a required ablation, not an eligible final submission. No decorative LLM. Reuse May200 LLM outputs only with unchanged ordered pool, prompts/features/mapping and model settings; May results are exposed/training-overlap diagnostics. New July200 constrained-only calls max200 proposed; teacher calls separately estimate after model/runtime review. No automatic budget grant. If pool or LLM information changes, fresh outputs are needed under separate scope. No Free rerun. Predeclare failure/serving policy consistent with course rules; no hidden fallback, retry or zero-weight model.

## 6. Tasks / acceptance gates

- [ ] **G3 / Yuqi + Chen:** obtain official instructions and cutoff, confirm teacher threshold and comparator availability. Return written source, exact dates, version, feasibility, cost; no assumptions.
- [ ] **G4 / Yuqi:** propose leakage-safe temporal CPU data build, fixed feature/config and July validation protocol; estimate runtime/memory. After approval, build and train, report CPU metrics/diagnostics.
- [ ] **G5 / Yuqi + Chen:** teacher exact-method feasibility, May200 same-protocol comparison with archived team outputs, teacher budget and label-free inference plan. If unavailable, report blocker.
- [ ] **G6 / Chen (LLM), Yuqi (scoring):** predeclare July200 cohort, teacher and selected protected hybrid, call budget, independent evidence check; run only after separate authorization. Report teacher delta, CPU-only ablation and LLM-induced changes. No selection using official outcomes.
- [ ] **G7 / joint:** confirm final protocol, freeze method/source/config/training cutoff, approved refit and prediction budget; validate one authorized official submission and compare its full-precision result to the corresponding teacher reference. No assumption of official win.
- [ ] **Paper / Chen:** preserve completed negative controlled A0, May200 reliability/quality results and exposure limitations; report new experiments only if executed and accepted. #44 source integration is separate from this proposal.

Prioritize G3 and G5 feasibility immediately in parallel with CPU protocol design; do not spend the remaining deadline on new infrastructure unless warranted. Yuqi's completed #45 scope remains closed; this is a requested new task plan, not an assertion that Yuqi has accepted workload. Ask for explicit acceptance, proposed exact cutoffs, feasibility and estimated budget in reply. No new raw-data access, labels, fitting, model calls, official scoring, merge or publication of private records authorized by this document. AI-assisted planning disclosed.
