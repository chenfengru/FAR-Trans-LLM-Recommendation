# HW3 ID-Swap — Team Ownership, Evaluation Contract, and Execution Gates

**Status:** working implementation plan for review; no new inference or course-benchmark score is claimed.  
**Date:** 20 November 2026  
**Related research proposal:** [ID-Swap proposal, PR #13](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/13) (not merged at the time this scaffold was created).  
**Course source:** \`homework3.md\`, *Homework 3: Test Your Project Idea* (student-provided instructions).  
**Authorship:** drafted with ChatGPT assistance at Chen's request. Yuqi's responsibilities below reflect her actual comment on PR #13, not a claim that she has completed any HW3 code.

## 1. Working research question

> Keeping candidates, historical signals, candidate row positions and the fixed LLM unchanged, does changing the **assignment** of a fixed set of anonymous candidate IDs affect raw output validity or the selected assets after inverse mapping?

The **course-required main recommendation outcome** remains mean **purchase nDCG@10**. For the ID-binding mechanism, preregister **paired raw invalid-output rate (A0 versus A1)** as the study's primary diagnostic endpoint; asset-level ranking consistency and fallback-inclusive utility are secondary. Do not claim the ID technique is new, or that invalid output was caused by tokenization.

## 2. Session 3 acceptance criteria from Homework 3

- [ ] **Actual model inference and results:** run the main treatment and control, with one focused ablation, plus documented failure/unchanged-case analysis.
- [ ] **All four supplied baselines:** Popularity, CBF, Latest Buy, Latest Buy or Sell; include a relevant saved LLM method and matched Control. Reuse frozen HW2 results only with clearly matching protocol/cohort; do not relabel old experiments as new ones.
- [ ] **Same protocol per comparison:** fixed evaluated users, cutoff, eligible assets, future labels, candidates and *original candidate order*; save settings and protocol hashes.
- [ ] **Metrics:** mean nDCG@10 over all users (zero for empty truth), plus mean over nonempty-truth users with the count; display means to four decimals. Include validity/repair/fallback counts and coverage.
- [ ] **Personal verification:** each author independently checks at least one important calculation, including a short hand-worked example.
- [ ] **Reproducibility:** executable code, exact revision/model/settings, runtime, hardware, preparation time separate from recommendation-generation timing, provenance of fallback, and missing-data limitations.
- [ ] **Individual submission:** PDF <= five pages excluding references, plus tool-native AI-session export (native JSONL accepted). A link to this repository does not replace submission. Sections: Title, Abstract, Introduction, Related Work, Method, Experiments, Discussion, AI Usage Disclosure, References; include team, repo, experiment commit, decisions, individual contribution, and any unresolved issues.
- [ ] **Official benchmark:** keep FAR-Trans as the required shared course benchmark; the final official evaluation set will be released later. Do not delay HW3 or use final test labels for method selection.

The HW2 teaching setup used **100 deterministic users**, cutoff **2021-06-01**, evaluation interval **[2021-06-01, 2021-07-01)**, repeat buys allowed. HW3 permits a larger development sample or separate development window if the selection rule is fixed *before* observing future buys or model scores. HW3 data are **development scores**, not final leaderboard results.

## 3. Responsibility agreement (based on PR #13 discussion)

| Work package | Lead / owner | Review and evidence |
| --- | --- | --- |
| Research hypothesis, split/seed freeze | **Both** | Confirm instructor constraints and record signed-off protocol; preserve rejected variants |
| Alias binding and unchanged-row prompt adapter | **Chen** | Yuqi independently checks mapping bijection, inverse mapping, non-ID parity, candidate membership |
| Qwen inference, raw validation, per-arm journal, safe fallback, model provenance | **Chen** | Yuqi audits output validity categories, one-attempt accounting and fallback equality |
| Development vs evaluation split and leakage audit | **Yuqi** | Chen signs off on frozen input and historical feature constraints |
| Independent saved-run evaluation, four baselines, nDCG, Overlap@10, ordered agreement, paired statistics | **Yuqi** | Chen manually verifies representative calculation and checks seal/provenance |
| Failure analysis and draft reporting | **Both** | Each submits individual PDF/AI export and accurately attributes work |

**Do not overwrite or copy Yuqi's implementation** under \`individual/xiayuqi/hw2/\`; she owns the new independent HW3 evaluation implementation. Chen owns the initial \`hw3/id_swap/aliases.py\` helper and integration proposal. Do not silently edit the sealed HW2 inference or evaluator.

## 4. Frozen arms and expected behavior

| Arm | Candidate labels | What is held fixed? | Status |
| --- | --- | --- | --- |
| Historical original-ID Qwen | Original opaque asset IDs | Frozen HW2 context/model | **Published HW2 observation; not a controlled relabeling arm** |
| A0 (anchor) | C01..C50 assigned in original row order | All rows, feature values and candidate positions | Proposed HW3 inference |
| A1 (primary ablation) | Exact same C01..C50 vocabulary permuted across the same rows | Same candidate assets, order, features, model and decoding | Proposed HW3 inference |
| A2 (optional) | Second predeclared permutation | Same as A0/A1 | Exploratory until preregistered |

Provisional permutation seeds: **3101** for A1 and **3102** for A2; **not frozen final choices**. Pin the Python runtime to reproduce \`random.Random(seed).shuffle\`. Do not choose seeds based on observed quality or validity. Make a small predeclared repeated-A0 **development-only** test to distinguish mapping effects from run variability.

All arms call the model once/user; preserve every raw attempt, including failure. Strict output is exactly ten unique presented aliases in JSON; a valid alias list is inverse-mapped to **original asset IDs** before evaluation. If raw output is invalid, substitute the already-frozen deterministic Control **asset-ID list** directly; **never inverse-map a fallback list**.

## 5. Required private handoff from Chen to Yuqi

Handoff records should be hash-bound, one per arm/user, and sufficient for independent replay of *saved predictions* without model weights or raw prompt disclosure:

| Field group | Content |
| --- | --- |
| Protocol | protocol SHA-256, cutoff, eligible universe, ordered 50 candidate assets, stable user routing |
| Mapping | A0/A1 identity, permutation seed, full private forward/inverse mapping and mapping SHA-256 |
| Inputs | exact three numeric features, non-ID row parity digest, prompt/template/model revision hashes |
| Attempt | status, raw parsed-valid flag, invalid category, generation token counts/elapsed times, stop reason |
| Ranking | raw-valid mapped asset Top-10 OR clearly tagged Control-fallback asset Top-10; 10 unique in-pool assets |
| Integrity | private raw-response spool path+SHA-256, frozen process/runtime/settings/source hashes, ordered event/accounting log |

Keep **raw customer IDs, asset IDs, feature rows, predictions, prompts, responses, per-user scores and model weights out of Git**. The repo's \`/outputs/\` ignore rule is the default private location. Aggregate-only documents and synthetic fixtures may be committed.

## 6. Proposed file structure / boundaries

**Created in this scaffold:** \`hw3/README.md\`, \`hw3/id_swap/aliases.py\`, \`hw3/tests/test_aliases.py\` and this workplan. The additional filenames below are **reserved interfaces, not implemented deliverables**.

\`\`\`text
docs/
  hw3-id-swap-workplan.md       # Chen: course checklist, ownership, gates
hw3/
  README.md                     # team structural contract
  id_swap/
    aliases.py                  # Chen: pure bijection/relabel/inverse-parse helpers [implemented]
    prompt_adapter.py           # Chen: proposed integration with existing feature prompt
    run_inference.py            # Chen: proposed new gated Qwen runner; no HW2 rewrites
    journal.py                  # Chen: proposed sealed per-arm handoff/accounting
  evaluation/
    independent_eval.py         # Yuqi: RESERVED; she chooses her implementation interface
    checks.py                   # Yuqi: RESERVED; independent parity/fallback checks
  tests/
    test_aliases.py             # Chen: synthetic pure-helper tests [implemented]
    test_independent_eval.py    # Yuqi: RESERVED; independently owned tests
\`\`\`

The \`hw3/evaluation/\` directory is intentionally **not** precreated: Yuqi can create it using the agreed handoff contract, avoiding duplicated or falsely attributed code. The inference filenames are suggested names only.

## 7. Execution gates

**Gate 0 — team decision:** Chen confirms ownership in PR #13; Yuqi reviews this structural PR; instructor confirms ID-binding as sufficiently narrow for Session 3. Distinguish unresolved protocol questions from already agreed responsibilities.

**Gate 1 — synthetic correctness:** new helper and independent tests pass. Verify inverse mapping, bijection, 50 candidate parity, strict JSON, all-zero/failure paths. No real data or model inference.

**Gate 2 — protocol freeze:** fix development cohort and cutoff **before outcome inspection**, seeding, prompt config, evaluator population, and primary/secondary endpoints. Do not tune on HW2 observed scores. Predefine A0 repeatability sample.

**Gate 3 — development model check:** controlled model calls only on approved development sample; verify input parity and true raw-output provenance. Stop on corrupted mapping or manifest mismatch.

**Gate 4 — main experiment and evaluation:** A0/A1 same eligible users, same candidates/order/features and run contract; record every failure; Yuqi independently computes nDCG and diagnostics; both hand-verify at least one case. No claim of final benchmark improvement.

**Gate 5 — course report:** two **individual** <=5-page PDFs and native AI-session exports, evidence-backed failure analysis and explicit AI use. Do not claim paper-level novelty or untested results.

## 8. Current unresolved items

1. Instructor permission for the research question and exact independent development/evaluation split.
2. Final A0/A1 seeds, sample size, model call budget, and repeated-A0 sample.
3. Whether to preregister A2 as a third arm; default **exploratory / optional**.
4. Final saved-run handoff schema agreed with Yuqi; no unilateral changes to her evaluator.
5. Whether final reporting distinguishes causal effects from experimental association appropriately.

**No runtime/inference has been authorized or performed by this scaffold.** This document is an implementation coordination aid, not a completed HW3 submission.
