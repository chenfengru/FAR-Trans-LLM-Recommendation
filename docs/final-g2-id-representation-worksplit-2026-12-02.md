# Final project: G0/G1 source handoff, G2 ranker, and ID-representation study

**Date:** 2 December 2026  
**Status:** PROPOSED TEAM TASK ALLOCATION — **awaiting Yuqi's explicit acceptance**, course-instructor feedback and applicable execution/data-access authorization. This document records a plan; it does not approve new data access, model inference or release of private artifacts.  
**Repository:** `chenfengru/FAR-Trans-LLM-Recommendation`  
**Repository cleanup (2 Dec 2026):** PR #38 (frozen A0 scored evidence) was squash-merged into `main` at `a785a691b0c87de04ff27879a7e91c1862b7ac95`; PR #37 (independent acceptance source) was squash-merged at `f81872eeb0ef89c5d3c2f4c7fd5e8ea84f3baa46`. The older PR #32 was **closed without merging as superseded**, not deleted; its NO-GO scientific/authorization cautions still apply until explicitly resolved. PRs #40/#41 remain Draft source handoffs. Yuqi has now independently inspected their code and passed 9 G0 + 8 G1 synthetic tests (PR #42), but **has not independently reproduced the private historical aggregate results or approved the merges**. No A0/G0/G1 frozen run has been modified.  
**Related:** [agreed hardware-aware division](final-team-workflow-proposal-2026-11-27.md), [historical extension proposal, closed unmerged](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/32), [official frozen A0 evaluation](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/38).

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

## 2. Proposed owner-by-workstream split

| Workstream | Proposed lead | Scope and handoff |
| --- | --- | --- |
| G0/G1 **source-only** publication and reproducibility handoff | **Chen, via local Codex** | Carefully inspect and selectively publish source, invented-only tests and shareable documentation from the two **local** branches as separate Draft PRs. Nothing private in Git. This plan PR does **not** contain their code. |
| G0/G1 independent source and protocol review | **Yuqi** | Verify candidate construction, point-in-time date gates, reference parity, tie policies and aggregates in an authorized local environment. No official test-label access. |
| **G2 CPU**: recency/frequency ranker and optional grouped LightGBM LambdaMART | **Yuqi, subject to acceptance** | Fixed Recent-Buy50 and ranking-only ablation; predeclared chronological training/validation; test deterministic recency first; only then optionally train learning-to-rank and compare with *same-pool* Latest Buy and three-feature Control. |
| **ID representation/position factorial** | **Chen** | Design/test 2×2 A0/A1/A2/A3 alias-binding versus input-row-order perturbations on development-only data; MLX inference only under applicable authorization, explicit compute budget and frozen policy; independently decode to original asset IDs. |
| ID/mapping validity and independent saved-prediction checks | **Yuqi** | Check bijective mapping, decoded asset parity, raw response validity, EOS/fallback and label-free overlap against predeclared protocol; do not infer causal position bias from uncontrolled results. |
| Paper, final model selection and defense | **Both** | Agree methodological claims and constraints. Prefer defensible non-LLM retrieval/ranker if score is stronger; retain negative A0 LLM study, its official comparator distinctions and interpretability/robustness evidence. |

**Hardware boundary:** Yuqi has stated her computer cannot support GPU-dependent experiments; her planned work must remain CPU-feasible. Chen owns all Qwen/MLX inference and model environment. Yuqi has not yet accepted the *specific* G2 request in this document.

## 3. Source-only G0/G1 handoff requirements

G0 and G1 **source-only** trees were safely published as Draft PRs [#40](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/40) and [#41](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/41) after removing unrelated private-path-containing history. Yuqi reviewed both source trees and all 17 synthetic tests ([PR #42](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/42)); neither the historical private aggregates nor their full run/source maps have been handed off. The following is a preserved **historical source-only publication gate**, now fulfilled, not a new push instruction.

For each local branch:

1. Verify `git rev-parse HEAD` against its reported local SHA and `git remote -v` against this repository; check `git status --porcelain`.
2. Audit `git diff --name-status origin/main...HEAD`, `git ls-files` and the full file list/patch for sensitive user/asset records, future/official labels, private paths, run receipts, raw predictions, environment/keys, model weights and other restricted artifacts. Ensure the diff to main contains **only** intended public-safe source, invented-only tests and documentation. Note that a previously committed file cannot be hidden by `.gitignore` alone.
3. Run synthetic tests again from the exact candidate head. Preserve test commands and results; cross-check advertised G0/G1 source and aggregate hashes against the author's local outputs.
4. Push the **existing exact local commits** to isolated namespaced branches *only after checks*, **without force**, and open two Draft PRs against main. If either branch contains unrelated history, private evidence, conflicting commits or inaccessible dependencies, stop that push and prepare a reviewed clean source-only branch instead. **Never push a private commit then try to delete it.**
5. Do **not** upload private `REPORT.md`, `aggregate.json` or `DECISION.md` wholesale without a line-by-line disclosure review. Source and authorized aggregate-only descriptions are sufficient.
6. Record actual new remote PR URLs, exact HEADs, tests, module entry points, dependencies, and provenance in a follow-up comment.


### Private G0/G1 historical-evidence handoff (pending bytes)

Independent source review is **not** independent historical-results verification. **Owner-local handoff completed on 2 Dec 2026:** [published private Release](https://github.com/chenfengru/FAR-Trans-April300-Independent-Verification/releases/tag/final-g0-g1-original-aggregates-20261202-private-v1), tag `final-g0-g1-original-aggregates-20261202-private-v1`. GitHub independently confirms the Release is published, repository private and attachments present (ZIP, `post-run-file-inventory.json`, `SHA256SUMS`). Owner-local Codex reports allowlisted original aggregates, exact pin matching and three uploaded-asset round-trip byte checks. The GitHub connector did **not** independently inspect the ZIP binary; do not misrepresent this as a second download verification. Neither original file was changed and none was inserted into Git commit history.

Expected original SHA-256 checks:
- G0 aggregate JSON: `003b76b696c89d51ac5b238b9174402e526deb8dae5a7634db24889f21b1c96b`.
- G1 aggregate JSON: `98b3fde0473efd7a4ce6ac6f68c4809b480daad742a4c045eab519f8ad094d0d`.
- G1 source implementation: `348cc8154f6480f9024f1c55ca1df676110246189a508d9b8d4ffbb765e56c85` (source pin, **not** an aggregate or archive checksum).

Archive reported SHA-256: `d1fd9026cebe1055c177ecf13f28f53351d52ff62d31ee9b6f28fe37bf2900b5`; post-run inventory reported SHA-256: `7a3e68608147de928a59a26a7eb144d8e1a7a71b8940bc721633a599079b6bfa`. File allowlist reported: `original/g0/aggregate.json`, `original/g1/aggregate.json`, `post-run/provenance.json`, `post-run/file-inventory.json`. If Yuqi observes any mismatch, stop without weakening pins or reconstructing originals. No new historical reruns, scoring, model training or inference is authorized by this handoff. **Release transfer alone is not a completed independent replay**.

## 4. G2 ranking experiment — proposed for Yuqi

**Primary purpose:** test whether recency/frequency ordering adds value *within a fixed 50-candidate pool*, followed by optional trainable ranking with a strict chronological protocol.

- **Freeze candidate pool:** Recent-Buy50, exactly 50 unique eligible assets per user at each historical cutoff. Explicitly preserve the popularity-fill source flag and counts.
- **G2-A deterministic ranking:** pool-restricted Latest Buy; three-feature Control; one *predeclared* recency/frequency rule with documented caps, decay, missing-history defaults and stable tie-breaks. Use identical pools, eligible universes and point-in-time data.
- **G2-B optional LightGBM LambdaMART:** grouped user-query training on earlier development windows only; carefully ensure no train/validation overlap in target outcome windows and no future data leakage. Normalize features at each historical cutoff; avoid fitting popularity or other statistics on future transactions. Ranker evaluation with full-eligible IDCG and zero-scored empty-truth users.
- **Metrics:** all-user and nonempty-user nDCG@10, candidate recall and oracle distinctly labeled; user-grouped uncertainties where feasible; rate of missing features, fallback, timing, CPU and memory, reproducibility hashes and source/test status.
- **Gates:** do not choose a model by revealed Sep–Oct official 500-user scores; July has already been observed and must be described as reused development validation. If no genuinely new validation interval is available, transparently report the selection/uncertainty limit instead of inventing an independent test.
- **Baseline:** July G1 `Recent-Buy50 + Latest Buy` **0.080627** (all users) is the key *development* ranker reference. Oracle **0.135362** is not an expected attainable improvement.
- Any model training or new label access needs team agreement and applicable instructor/experiment authorization, distinct from this documentation-only PR.

**Proposed branch:** `feature/xiayuqi-final-g2-recency-ltr`.

## 5. ID representation × input-position factorial — proposed for Chen

**Research question:** Does an LLM's decoded original-asset Top10 change when arbitrary aliases are reassigned, when presentation order changes, or both, while candidate membership and numerical rows are held fixed?

On a predeclared **historical development-only**, outcome-blind user set (e.g. 50 users; sample and seed selected *before* new outcome inspection), define a fixed 2×2 design:

| Condition | ID-to-asset alias assignment | Input row order |
| --- | --- | --- |
| I0 | original positional mapping | original order |
| I1 | seeded independent random **bijection** | original order |
| I2 | **same original ID-to-asset mapping**, no renumbering | seeded independent row permutation |
| I3 | seeded independent ID bijection | seeded independent row permutation |

**Essential isolation:** In I2, moving rows must *not* reassign the `C01..C50` aliases to new assets; otherwise alias and position are conflated. For each condition, separately seal mapping, presentation permutation and inverse mapping; recompute matching prompt hashes; freeze source/model/chat template, decoding, EOS, fallback and candidate/feature data. Test exact inverse mapping and per-asset feature equivalence on synthetic examples before any inference.

**Endpoints:** strict format/EOS/operational coverage; paired Top10 asset intersection, order consistency, rank displacement and stable shared-asset Kendall correlation; feature-selection gaps; matched development-only nDCG if authorized. Include repeated original-condition runs when feasible to quantify nondeterministic generation separately from induced alias/position changes. Compare all four conditions on exactly the same users. Do not describe observed position association as causal until an actual intervention is tested.

**Do not** reuse the prior April300's sealed 300 users or the official 500 held-out A0 to select mapping methods or prompt tweaks. The March/May/July history may overlap earlier exposure, and should be disclosed as development-only.

**Suggested branch:** `feature/chenfengru-final-id-factorial`. First deliver a synthetic-only protocol, mapping generator and test suite; **no MLX runs before agreed authority**.

## 6. Instructor feedback and decision gates

A preliminary report/feedback request is targeted for **2 Dec 2026, 17:00 MSK (user plan)**; this is NOT a team submission deadline. **Written course-source conflict (awaiting instructor clarification):** the instructor's `FKN_Final_Defence_Instructions.md` inside the 27 Nov 2026 Final ZIP says **team submission 1 Dec 2026 at 18:00 MSK**. The separate provided `LLM4Rec. Final Project Defence(1).pdf`, **slide 1**, explicitly says **team submission 14 Dec 2026 at 24:00 MSK** and **defense Tue 15 Dec 2026** (also slide 15). Both are authentic supplied files but no explicit supersession announcement was verified. Do not silently rewrite the original ZIP or claim the extension is confirmed; ask the instructor which written deadline governs. Note that `14 Dec, 24:00 MSK` is the boundary immediately after that day ends, equivalent to `15 Dec, 00:00 MSK`.

Before selecting a final extension:
- Ask the instructor whether a stronger purely conventional recommender may be the submitted final method when the LLM intervention underperforms, while reporting A0 fairly.
- Ask whether the proposed chronological development-only retrieval/recency/LambdaMART extension and ID-factorial are appropriate and permitted.
- Reconcile **the unresolved feedback/authorization gates in the superseded PR #32**, already executed G0/G1 development audits, and any new training/inference authorization with the team's actual decisions.
- Require explicit Yuqi acceptance for the new work assignment; a merged coordination document does not equal acceptance or approve execution.
- Only one frozen final method/configuration and compliant output should be submitted, with independently reviewed evidence. Never use officially revealed labels to tune on the final cohort.

## 7. Immediate handoff checklist

- [x] Chen safely pushed source-only G0 Draft PR #40, exact HEAD `fb73d3219462f6074e40c7853f66ac5f26e05765`.
- [x] Chen safely pushed stacked source-only G1 Draft PR #41, exact HEAD `8b196d23a448b2c83c575fe6cdd88b2e26330813`.
- [x] Yuqi independently reviewed both source trees and passed 17 invented-only synthetic tests; review report Draft PR #42.
- [x] Publish and hand off the **exact original G0/G1 aggregate JSONs and historical source-map provenance** via the [published private Release](https://github.com/chenfengru/FAR-Trans-April300-Independent-Verification/releases/tag/final-g0-g1-original-aggregates-20261202-private-v1), tag `final-g0-g1-original-aggregates-20261202-private-v1`; owner reports exact hash verification and uploaded-asset download round-trip checks, with handoff recorded in [PR #42 comment #7346363539](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/42#issuecomment-7346363539). This is **delivery, not Yuqi's independent historical replay**.
- [ ] Yuqi independently downloads the private Release, verifies ZIP/inventory and source pins, and reconciles the original March/May/July aggregate results; report success or any discrepancy without rerunning unauthorized experiments.
- [ ] Yuqi acknowledges/adjusts the proposed G2 lead/CPU scope.
- [ ] Chen builds **synthetic-only** ID-factorial harness; Yuqi reviews mapping/output contract.
- [ ] Both review teacher feedback and freeze subsequent execution/metric protocol.
- [ ] Both co-author the short paper, final selection and defense.

**Security:** Private data, original run zip, purchased-label truth, individual output text, per-user scores, private native receipts, confidential data paths and credentials remain outside Git commit history. Share only explicitly authorized aggregates and synthetic code. AI-assisted drafting disclosed.
