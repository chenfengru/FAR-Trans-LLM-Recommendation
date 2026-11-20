# Research Proposal (for team review): ID-Swap — Referential Robustness in Zero-Shot Financial Asset Re-ranking

> **Current narrow topic (working title, subject to revision):**  
> **ID-Swap: Identifier-Binding Sensitivity in Zero-Shot Financial Asset Re-ranking.**
>
> **Current narrow research question:** With the same candidates, row positions, historical features, alias vocabulary (`C01`–`C50`), model and decoding settings, does changing **only the alias-to-asset assignment** affect raw output validity and decoded asset-level Top-10 decisions?
>
> **Scope for now:** A0 (identity alias assignment) vs A1 (pre-specified permutation) on FAR-Trans. Preserve the four course baselines and nDCG@10 evaluation. This is a **provisional research direction**, not an instructor-approved or frozen protocol. The wording and design may be refined later through a reviewed PR and decision log **before** final experiment settings and outcomes are examined; any post-freeze changes must be documented as exploratory.


**Status:** DRAFT FOR REVIEW — not a jointly approved change of research question, not a completed experiment, and not a final paper claim.  
**Date:** 18 November 2026  
**Project:** HSE LLM4Rec / FAR-Trans (FKN)  
**Prepared for:** Chen Fengru and Xia Yuqi, instructor feedback pending  
**Proposed study type:** controlled counterfactual evaluation / Session 3 ablation  
**Documentation provenance:** AI-assisted proposal prepared on Chen's request from the repository's existing research plan, frozen HW2 results, Xia's independent verification, and the cited literature. Team members must verify the details, agree on the design, and describe their actual individual contributions.

> **Primary research question (one narrow question):**  
> When candidates, historical features, and their presentation positions are fixed, do semantics-preserving permutations of **anonymous candidate-ID assignments** change a frozen zero-shot LLM reranker's output validity and asset-level Top-10 decisions?

**Short answer we seek:** whether a model ranks based on candidate evidence or depends, in a measurable way, on arbitrary reference labels. The experiment must not claim to discover an unprecedented ID encoding method.

## 1. Why this question now?

The initial Session 1 plan asked whether a zero-shot LLM beats a conventional deterministic ranker on the same FAR-Trans candidate pool. This is useful infrastructure but closely follows the instructor's general ranker-comparison recipe. We retain that experiment as an established baseline, rather than treating it as the new research contribution.

**Measured Session 2 evidence (not new results):**

| Frozen experiment fact | Actual observation |
| --- | --- |
| Users / input | 100 users; 50 ordered CBF candidates and the same three pre-cutoff features per user |
| Model | Qwen2.5-7B-Instruct (frozen 4-bit MLX conversion); one generation per user |
| Raw strict validation | 77 valid, 23 invalid |
| Recorded invalid-output categories | 22 included an out-of-pool ID; 1 included a duplicate ID |
| Failed-output policy | No repair or retry; explicit deterministic Control Top-10 fallback |
| Mean purchase nDCG@10, 100 users | Qwen+Fallback 0.0157777367; Control 0.0264810633 |
| Paired mean difference / 95% CI | -0.0107033265; [-0.0289278926, 0.0012119420] |
| Relevance coverage | 11/100 users have nonempty truth; 6/18 relevant user–asset pairs were in the fixed candidate pools |
| Independent verification | Xia reproduced the six aggregate scores and paired differences from the saved, unchanged runs on Windows / Python 3.10.11 |

Sources: [Frozen HW2 publication](hw2-results/README.md), [failures](hw2-results/failures.md), [paired analysis](hw2-results/paired-analysis.md), [candidate coverage](hw2-results/error-analysis.md), [Xia's independent verification](hw2-independent-verification.md).

**Interpretation boundary.** The 22 out-of-pool outputs motivate an ID-reference study. They do *not* prove that long IDs, tokenization, or a particular hallucination mechanism caused the failures. More importantly, a lower invalid rate need not imply higher nDCG: replacing fallback outputs with valid but weak LLM rankings could worsen end-to-end utility.

## 2. Research hypothesis, estimand, and scope

**H1 (primary, falsifiable):** Keeping the input rows, candidate positions, feature values and candidate-ID vocabulary fixed, permuting which anonymous ID refers to which asset will change at least some raw-output validity decisions or decoded asset-level Top-10 rankings. Evidence of a nonzero, repeatable change would indicate sensitivity to the ID-to-asset binding.

**H0 / ideal reference behavior:** Relabeling anonymous candidate identifiers, while correctly relabeling all references, leaves the selected *assets and their order* invariant after inverse mapping. This is an ideal invariance property, not an assumption that today's LLM satisfies it.

**Secondary question (diagnostic, not a second primary hypothesis):** If an ID treatment changes raw validity, does the complete valid-output-plus-Control-fallback system improve or degrade purchase nDCG@10?

**What this is *not*:** a new tokenization algorithm, training method, proof of LLM understanding, candidate-order perturbation study, attempt to optimize the official hidden benchmark, or a claim about investment suitability.

The main object of study is the **same frozen listwise ranker**, not the difference between LLM and Control. The Control remains an output safety fallback and a quality reference.

## 3. One-variable intervention: permute ID bindings, not candidate rows

For each user u, start from the frozen ordered 50-row candidate list and three serialized features:

- prior_asset_buys (uncapped in the feature table; only the deterministic Control caps at 3);
- category_affinity;
- normalized_popularity.

Use a zero-padded anonymous identifier vocabulary C01 through C50. Create a bijection from each candidate asset to exactly one alias. Each experimental arm retains **exactly the same set** of 50 aliases, the same row positions, the same features, the same instruction wording and the same list length. The **only intentional change in the primary comparison** is the assignment of aliases to rows.

| Arm | Alias-to-asset mapping | Purpose / interpretation |
| --- | --- | --- |
| Original-ID reference | The frozen Session 2 raw asset-ID prompt and saved inference | Historical benchmark only; raw-ID versus alias comparison changes the representation family, so it is **not** the clean permutation ablation |
| Identity alias (A0) | C01 for frozen row 1, ..., C50 for row 50 | Pre-specified anchor in the anonymous-ID representation family |
| Permutation A1 | One fixed seeded permutation of the *same* C01..C50 vocabulary over unchanged rows | Primary counterfactual ID-binding perturbation |
| Permutation A2 | Second independent pre-specified permutation over unchanged rows | Robustness check; label exploratory if not included in the frozen primary contrast |

**Illustration only:** If asset X appears at row 1 with (prior buys=3, affinity=0.4, popularity=0.2), its row and values stay in place; its printed label may change from C01 to C37. The inverse mapping must restore model output labels to the original opaque asset IDs *before* comparing recommendations. Neither asset identities nor future-purchase truth enter the prompt.

To avoid hidden confounders:
1. Preserve candidate row order and all non-ID row fields byte-for-byte wherever possible; verify structural parity field by field.
2. Keep the same alias vocabulary across A0/A1/A2, ensuring every alias appears once. Explicitly record rendered prompt token counts: identical visible character width is **not** proof of identical tokenizer length.
3. Keep exact model snapshot, tokenizer, chat template, decoding, max token budget, one-attempt policy, parsing and fallback algorithm frozen across arms.
4. Generate permutations with declared fixed seeds and save mapping hashes before model inference; do not optimize assignments based on nDCG, output failures or held-out labels.
5. Keep raw user, asset and mapping data private and ignored; publish aggregate statistics, input hashes and synthetic examples only.

A change under this intervention supports **identifier-binding sensitivity**, not automatically a conclusion about tokenizer causality. A no-change result also has value but is not proof of universal invariance.

## 4. Data and evaluation split

**Mandatory project benchmark:** FAR-Trans remains the common HSE task, with the instructor's eligible user universe, cutoff, asset exclusions and nDCG@10 protocol. The [course project brief](../session/project_FKN.md) explicitly says every team uses FAR-Trans.

**Important evaluation hygiene:** The existing HW2 100-user cohort and its outcomes have already been examined. We should NOT use its outcome labels to tune alias policies, choose permutation seeds, revise prompts or select the best model. Treat it as *historical evidence*, not a fresh untouched final holdout.

Proposed two-stage sequence, contingent on the instructor's allowed windows and subsets:

1. **Synthetic preflight:** 3–5 fabricated users/pools, all alias maps invertible; test strict parsing, bad IDs, duplicate IDs, one-to-one mapping, stable row order, and fallback.
2. **Separate development window:** a bounded, non-overlapping historical window or eligible users excluded from the final evaluation; 20–30 users for engineering checks where allowed. No claims of nDCG improvement from tiny pilot counts.
3. **Frozen evaluation:** choose and freeze A0/A1 (and optional A2), code/config/manifest/model, seeds, metric definitions, and failure handling; only then evaluate on an instructor-approved independent cohort or untouched later window.
4. **Official final task:** keep official FAR-Trans output and scorer unchanged; do not silently substitute a different dataset or evaluation split. Additional consumer-domain datasets are an optional *paper-extension* only after instructor and team agreement.

If a suitable independent holdout is unavailable, report validity/consistency as a **descriptive case study** on the known cohort, without treating chosen variants as a blind performance improvement.

## 5. Outputs, metrics, and inference accounting

Each model call must emit a complete JSON list containing exactly 10 distinct **presented alias strings** from that user's fixed 50-label set. Reject commentary, code fences, missing or extra IDs, duplicates, wrong types and incomplete generations. Remap valid labels back to the original candidate assets through that call's frozen inverse mapping. For invalid calls, log the original failure and apply the unchanged deterministic Control Top-10 (already in original asset-ID space).

**Pre-register one primary endpoint:**

- **Raw invalid-output rate** (per user, per arm), with separate out-of-pool / duplicate / malformed / truncated / other categories and paired validity transitions A0→A1.

**Secondary diagnostics:**

- **Asset-level Overlap@10**, defined as the intersection size of two remapped Top-10 asset sets divided by 10, **only among users with both raw outputs valid**; also report the proportion of users eligible for this consistency calculation.
- **Exact ordered Top-10 agreement** after inverse ID mapping, and optionally relative-order agreement on shared selected assets. Do not interpret equal nDCG as equal predictions.
- **Fallback-inclusive mean purchase nDCG@10**, using the same complete eligible user population and the official scoring logic; separately show the nonempty-truth subset and candidate-recall/oracle ceiling.
- **Efficiency:** prompt and completion tokens, generation time, wall time, per-user failures. Distinguish model-generation timing from complete pipeline timing.
- **Validity/utility transition matrix:** valid→valid, invalid→valid, valid→invalid, invalid→invalid, with nDCG changes from each group where allowed. Retain all failed users in the main denominator.

**Statistical unit:** the user, not an individual generated candidate or a token. For A0 versus A1 validity, report the paired 2×2 contingency table and McNemar's exact test or its confidence interval when informative; do not treat dependent permutations as independent users. For paired nDCG or consistency, use user-cluster bootstrap intervals; disclose number of effective nonempty-truth users and sparse nonzero differences. With multiple exploratory contrasts, label them exploratory and avoid uncorrected claims of significance.

Interpret results cautiously: output validity, recommendation relevance, and identifier-binding robustness are distinct outcomes.

## 6. Lightweight implementation plan and ownership proposal

No code or new model inference is included in this proposal. The following are **proposed responsibilities**, to be confirmed by both team members rather than attributed as already agreed.

| Stage | Proposed Chen scope | Proposed Yuqi scope | Evidence / exit gate |
| --- | --- | --- | --- |
| Design review | Freeze question, ID mapping, prompt parity and inference budget | Audit metric definitions and split integrity | Both approve protocol and seeds |
| Synthetic engineering | Build reversible alias renderer and strict validator tests in a new module | Independent mapping and prompt-parity tests | No original HW2 files modified |
| Development pilot | Run measured inference on approved disjoint development slice | Independently validate masks, candidate sets and failure accounting | All mappings invert; both arms use equal information |
| Final comparison | Execute pre-registered A0/A1/A2 calls and seal raw results | Re-score saved sealed outputs with existing independent evaluator | Paired users, raw validity, nDCG, token/time tables |
| Report / paper draft | Method, ID-binding interpretation, limitations | Results, statistics, counterexamples | Honest negative/null reporting and evidence links |

**Estimated compute:** A0+A1 across 100 users would require 200 new LLM generations; A2 adds 100. The Session 2 result is not a substitute for an anonymous-ID arm. Based only on the recorded ~6.19 s/user inference statistic, the *rough* generation workload would be on the order of 21–31 minutes for 200–300 calls, excluding startup, prompts, retries and workload differences. This is an estimate, not a benchmark promise.

**Protect frozen work:** add new scripts and output directories; do not edit the original Session 2 predictions, hashes, scorer, team agreements or Yuqi's individual code without explicit review. Keep genuine output artifacts private and excluded from Git. Source, model and protocol pins must accompany published aggregates.

## 7. Related work and novelty boundary

This proposal claims a **focused empirical robustness study**, not that arbitrary labels, item-ID tokenization or ranker position bias were previously unstudied.

1. **Hua et al., How to Index Item IDs for Recommendation Foundation Models (SIGIR-AP 2023).** Studies representation/indexing of item IDs for generative recommendation and invalid-item challenges. Different from a permutation of an unchanged alias vocabulary and fixed listwise financial candidate rows. https://arxiv.org/abs/2305.06569
2. **Hou et al., Large Language Models are Zero-Shot Rankers for Recommender Systems (ECIR 2024).** Establishes listwise LLM recommendation and warns about history/position effects. This study keeps candidate positions fixed rather than shuffling rows. https://arxiv.org/abs/2305.08845
3. **Reddy et al., FIRST: Faster Improved Listwise Reranking with Single Token Decoding (EMNLP 2024).** Explores efficient identifier-based listwise decoding. Distinct from the proposed counterfactual binding audit; relevant as a possible follow-up efficiency baseline. https://aclanthology.org/2024.emnlp-main.491/
4. **FAR-Trans: An Investment Dataset for Financial Asset Recommendation (2024).** Dataset and task background; the HSE project's actual official evaluation protocol takes precedence over any different paper split. https://arxiv.org/abs/2407.08692

**Tentative contribution if experiments support it:** (i) a carefully controlled alias-binding counterfactual protocol; (ii) disaggregated raw validity, item-level stability and fallback-inclusive utility; (iii) an openly specified diagnostic that generalizes conceptually beyond finance. The literature audit is *not exhaustive*, so avoid "first", "novel algorithm" or publication promises without a deeper review and multi-setting replication.

**Possible short-paper path:** replicate on at least one genuinely independent recommendation dataset and a second open-weight model; confirm the result persists across aliases/tokenization families without contaminating test selection. This extension is conditional on actual findings and course permission.

## 8. Risks, stopping rules, and falsifiable outcomes

- **Failure mode 1 — no relabeling effect:** valid and remapped rankings remain stable. Report the null result; no novelty claim by force.
- **Failure mode 2 — apparent effect due to tokenization or prompt changes:** report rendered-token counts and isolate accidental template differences; if parity fails, do not call it a clean ID-binding test.
- **Failure mode 3 — validity improves but utility drops:** explicitly decompose fallback transitions and preserve user-level pairing.
- **Failure mode 4 — ranking conclusions are weak:** with only 11 nonempty-truth users in HW2, nDCG differences may remain inconclusive regardless of extra generations.
- **Failure mode 5 — evaluation leakage:** if development variants were selected using official held-out outcomes, mark the analysis exploratory and do not submit it as confirmatory evidence.
- **Failure mode 6 — narrowness/novelty rejected by instructor:** retain original baseline and switch to an instructor-approved, single-feature question; do not retrofit hypotheses to outcomes.

**Success criterion for Session 3:** a pre-registered A0/A1 experiment, reversible mappings, independently checked paired output validity/consistency, honest nDCG analysis, and one documented failure-analysis section. Success does not require a positive performance gain.

## 9. Questions for Yuqi and the instructor

**For Yuqi's review (no consensus claimed yet):**
1. Is the primary question narrow enough: arbitrary ID-to-asset *binding*, not short-vs-long ID and not input-row order?
2. Which permitted development window or user split can be reserved without touching the final benchmark labels?
3. Can Yuqi independently verify alias mapping, paired validity transitions, bootstrap code and evaluation accounting using saved *valid* mapped outputs?
4. Is the A0 vs A1 primary comparison sufficient, with A2 explicitly exploratory?
5. What changes to the proposed ownership and Session 3 execution sequence would improve feasibility?

**For Professor Jin's confirmation:** May we treat this as the Session 3 single intervention/ablation while retaining FAR-Trans and the official Top-10 nDCG task? Which independent historical development/holdout protocol is permitted? Is auxiliary external-dataset replication allowed for a later short-paper extension?

## 10. Decision log and disclosure

- **Existing team agreement (2026-11-10):** baseline zero-shot LLM vs deterministic ranker and division of the then-current HW2 work. Evidence: [team decisions](team-decisions.md).
- **Proposed new question (2026-11-18):** ID-binding permutation / referential robustness. **Not yet endorsed by Yuqi or the instructor.**
- **This commit:** proposal documentation only; no experiment, no updated official prediction, no claim of new statistical evidence.
- **AI usage:** ChatGPT assisted drafting, literature triage and experimental design. Authors must independently verify citations, analyses, implementations and report their real contributions in individual homework and final defense.

---
**Review requested:** Please discuss this proposal in the pull request before merging or beginning real new-cohort inference.
