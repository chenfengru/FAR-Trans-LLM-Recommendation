# Accuracy and Robustness of Zero-Shot LLM Reranking for Financial Asset Recommendation

> **Proposed Final Project title — INITIAL DRAFT, pending instructor feedback and team confirmation.** Previously: *Lightweight Zero-Shot LLM-Based Financial Asset Reranking on FAR-Trans*. The original title and agreed Session 1 plan remain part of the historical record.

Two-person HSE LLM4Rec course project. The Homework 2 comparison holds the eligible users, ordered candidate lists, pre-cutoff features and labels fixed. It compares a deterministic history-and-popularity ranker with a frozen zero-shot LLM reranker, with deterministic fallback and purchase nDCG@10. The frozen Mac experiment and aggregate results are published in [docs/hw2-results/](docs/hw2-results/). [Xia Yuqi's independent Windows verification](docs/hw2-independent-verification.md) is complete: all six means and published paired statistics match exactly using the handed-off Mac inputs and Python 3.10.11.

## Project status

| Stage | Status | Evidence |
| --- | --- | --- |
| Session 1 — question and protocol | Documented | [Research plan](docs/research-plan.md) |
| Homework 2 — matched LLM vs. Control | Completed; independent saved-prediction scoring matched | [Results](docs/hw2-results/) · [Windows verification](docs/hw2-independent-verification.md) |
| Homework 3 — identifier-binding sensitivity | Local experiments completed; core code merged | [Design, results and limitations](#homework-3-april300-id-swap-reranking) |
| Final Project extension | Initial draft; no-go pending instructor feedback | [Proposed title and plan](docs/final-project-extension-draft.md) |
| Final short paper and presentation | Pending | Independent real-artifact verification and authorized result disclosure remain open |

- [Team working plan and agreed direction (10 November 2026)](docs/team-plan.md)
- [Research plan and four-session roadmap](docs/research-plan.md)
- [Reproducible dataset audit](docs/dataset-audit.md)
- [Team decision log template](docs/team-decisions.md)
- [Session 1 course instructions](session/s1/session1_research_question_instructions.md) and [project brief](session/project_FKN.md)

## Proposed Final Project extension — initial draft

**Why revise the title?** Session 3 extended the original matched LLM-versus-Control comparison with identifier-binding sensitivity, retrieval coverage, oracle diagnostics, feature ablations and constrained hybrids. The updated title reflects both accuracy and robustness without claiming that a new method has improved performance. The frozen Session 3 evidence and original research question remain intact.

| Proposed next work | Proposed lead | Status |
| --- | --- | --- |
| Candidate generation improvement and independent evaluation | Xia Yuqi | Proposed; confirm ownership and matched-size retrieval comparisons |
| Joint recency–frequency ranking | Chen Fengru | Recency and frequency already tested separately; joint rule to be checked and validated |
| LLM repeatability and additional ID permutations | Chen Fengru | A0/A1 diagnostic completed; additional runs not yet approved |
| Selective LLM intervention | Chen Fengru | Protected-prefix hybrids already explored; agreement gate synthetic-only; further work conditional |
| New data protocol, integration and final evaluation | Both | Pending instructor feedback and explicit team agreement |

**Execution gate (NO-GO):** This is a discussion draft, not an approved experiment plan. Receive the instructor's feedback, revise the proposal accordingly, confirm responsibilities with both team members, and freeze the authorized development/validation protocol **before implementing or running any new extension experiment**. Until then, finish Session 3 submission using existing evidence. Do not tune on official final outcomes or reuse observed April300 as independent validation.

Full rationale, proposed staged comparisons, responsibilities and mandatory gate: [Final Project extension draft](docs/final-project-extension-draft.md).

## Setup

Use Python 3.10 or later. The current audit uses the standard library.

```sh
git clone https://github.com/chenfengru/FAR-Trans-LLM-Recommendation.git
cd FAR-Trans-LLM-Recommendation
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python shared/data_processing/audit_far_trans.py --help
```

The repository already contains the released CSVs in `data/`. For exact audit reproduction, follow the commands in the audit to download the official ZIP outside Git and pass it to the script. Keep processed data, model weights, logs and bulky outputs local. Dataset attribution goes to Javier Sanz-Cruzado Puig, Nikolaos Droukas and Richard McCreadie, *FAR-Trans: An Investment Dataset for Financial Asset Recommendation*, University of Glasgow, 2024, DOI 10.5525/gla.researchdata.1658, CC BY 4.0. [Official deposit](https://researchdata.gla.ac.uk/1658/)

## Homework 2 team interfaces

- [Historical features and ranking](hw2/ranking/README.md): `python -B -m hw2.ranking.features --help`.
- [Independent saved-run evaluation](hw2/evaluation/README.md): `python -B -m hw2.evaluation.evaluate_runs --help`.
- [Module relationships, authorship and status](hw2/README.md).

Xia Yuqi authored the reusable feature/prompt interface and saved-run evaluator.
The team entry points delegate to the preserved implementations under
`individual/xiayuqi/hw2/`; Chen's frozen control and inference source pins remain
unchanged. Independent saved-prediction scoring is complete; raw-output replay,
bootstrap recomputation and personal arithmetic verification are not claimed.

## Homework 3: April300 ID-Swap reranking

**Research question.** Does a frozen zero-shot LLM reranker preserve its
original-asset recommendations when arbitrary candidate identifiers are
reassigned, with the candidate order, features, prompt structure and decoding
settings held fixed?

### Experimental design

| Component | Frozen setting |
| --- | --- |
| Historical evaluation cohort | 300 users; 763 eligible assets |
| Candidate scope | Same ordered Top50 per user |
| A0 | Identity assignment of candidate aliases |
| A1 | Fixed alias permutation (seed 3101) |
| Matched Control | Deterministic history, category affinity and popularity ranking |
| Model | Qwen2.5-7B-Instruct-4bit; temperature 0; generation seed 0 |
| Output policy | Decode valid Top10 lists into original asset IDs; use original Control for invalid or failed arms |
| Pairing | One reserved attempt per user per arm; no redraw of failed/sealed slots |

The historical feature cutoff is 2021-04-01. The historical purchase-outcome
window is `[2021-04-01, 2021-05-01)`. Official final and hidden evaluation data
are outside this experiment.

### Results available in the repository

The following label-free aggregates were already reported in the
[HW3 report draft](docs/april300-hw3-report-draft.md). They are from Chen's
locally audited saved predictions, not a completed independent replay by Yuqi.

| Measure | Result | Interpretation |
| --- | ---: | --- |
| Sealed attempts | 600/600 | All planned slots accounted for |
| A0 raw-valid outputs | 300/300 | No invalid A0 output |
| A1 raw-valid outputs | 299/300 | One operational failure, with Control fallback |
| Both-raw-valid pairs | 299/300 | Ranking sensitivity denominator |
| A1 minus A0 invalidity | +0.3333 percentage points | Includes the operational failure |
| Exact McNemar (two-sided) | p = 1 | One discordant pair; insufficient evidence of a binding effect on validity |
| Mean asset Overlap@10 | 0.323411 | Both-valid pairs; membership sensitivity |
| Top1 agreement | 127/299 | Both-valid pairs |
| Exact ordered Top10 agreement | 1/299 | Both-valid pairs |
| Mean same-position agreement | 9.73% | Both-valid pairs |

**Takeaway.** The selected identifier permutation is associated with substantial
decoded ranking changes in this frozen model/prompt/cohort. The one invalid
A1 slot was an operational interruption, not a demonstrated identifier-binding
or formatting error. The validity test does not establish equivalence, and
ranking disagreement does not by itself imply worse purchase relevance.
One permutation and one historical cohort do not establish generalization.

Recovery preserved the failed A1 slot and dispatched only the 140 previously
unreserved slots on same-run resume. The local audit verified the 1,825-entry
final manifest, 1,392-file pre-resume inventory and 1,201 Journal events.
No failed or sealed slot was regenerated.
[Prediction-stage record](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/24#issuecomment-7110403730)
and [label-free methodology](docs/april300-label-free-methodology.md).

### Purchase accuracy and exploratory extensions

| Analysis | Status | Result disclosure |
| --- | --- | --- |
| A0 vs. matched Control; A1 vs. A0 | Historical scoring completed locally under separate authorization | Purchase nDCG@10 values remain local |
| Four full-universe Starter baselines and four Top50 variants | Included in the 12-method historical evaluation | Scores remain local |
| Candidate coverage and Top50 oracle | Implemented and included in the historical evaluation | Values remain local |
| Six deterministic Control feature configurations | Post-hoc exploratory scoring completed locally | Scores remain local |
| Two protected-prefix hybrid families, k = 0, 3, 5, 10 | Post-hoc exploratory scoring completed locally using saved A0 | Scores remain local |
| Agreement-gated hybrid | Synthetic-only implementation | No historical threshold selection or evaluation claimed |

The research-primary endpoint is paired raw invalidity (two-sided exact
McNemar, alpha 0.05). The course outcome is mean fallback-inclusive purchase
nDCG@10 over all 300 users, with a separate common nonempty-truth subset and
full eligible-truth IDCG. Overlap and exact-order agreement are exploratory
ranking-sensitivity endpoints. The fixed feature ablations and hybrid grid
are post-hoc, not prospective evidence of improvement. No winning variant
or utility gain is asserted here.

### Implementation and evidence

| Module | Purpose | Merged PR |
| --- | --- | --- |
| [Protocol freeze](docs/april300-protocol-freeze.md) | Frozen experimental design and provenance | [#24](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/24) |
| [Label-free analysis](docs/april300-label-free-methodology.md) | Raw validity, ranking sensitivity and audit | [#26](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/26) |
| [Accuracy pipeline](docs/april300-accuracy-reproducibility.md) | Truth adapter, 12 methods, coverage and oracle | [#27](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/27) |
| [Historical scoring](docs/april300-authorized-historical-scoring.md) | Separately authorized, fail-closed scoring entry point | [#28](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/28) |
| [Exploratory extension](docs/april300-hybrid-extension.md) | Feature ablations and protected-prefix hybrids | [#29](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/29) |
| [Independent evaluator](hw3/evaluation/) | Scoring, paired statistics and saved-native audit | [#18](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/18) |
| [Inference](hw3/inference/), [handoff](hw3/handoff/), [ID swap](hw3/id_swap/) | Paired runner, Journal, normalized inputs and alias binding | Earlier HW3 implementation |

The local integration report records 190/190 tests on CPython 3.10.11 and
190/190 on 3.12.12 at `f360b9c3975a72c4a99d34255728288c5abe9bda`,
with no failures, errors or skips. PR #26 at `ccf7585` passed 21/21
label-free tests, including the three null-safe renderer regressions.
Yuqi's independent Windows source/synthetic review of earlier pinned
versions recorded 41 portable passes per interpreter (3.10.11 and 3.13.14)
and one expected failure reproducing the pre-fix renderer defect. The
POSIX-dependent integration suites were not run on Windows. The later Mac
fix and its tests do not substitute for independent real-artifact replay.

### Reproduce synthetically (no labels or model)

Run from the repository root in a compatible POSIX Python environment:

```sh
PYTHONHASHSEED=0 python3 -B -m unittest hw3.tests.test_april300_label_free
PYTHONHASHSEED=0 python3 -B -m unittest \
  hw3.tests.test_april300_accuracy_handoff \
  hw3.tests.test_april300_baselines \
  hw3.tests.test_april300_coverage \
  hw3.tests.test_april300_truth_adapter
PYTHONHASHSEED=0 python3 -B -m unittest \
  hw3.tests.test_april300_authorized_accuracy \
  hw3.tests.test_april300_extension \
  hw3.tests.test_april300_extension_integrity
```

These targeted synthetic commands do not perform real historical scoring
or represent the entire 190-test integrated suite. Real scoring needs the
exact private pinned evidence, source revisions and explicit authorization.

### Verification, access and next steps

| Milestone | Status |
| --- | --- |
| Frozen April300 predictions and local historical scoring | Completed locally |
| Core code, protocol and tests consolidated into main | Merged; merge commits preserve original ancestry |
| Independent source/synthetic review | Completed on earlier reviewed versions; real-artifact replay pending ([#30](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/30)) |
| Strict cross-platform raw-source parity | Not passed (exit 2; LF/CRLF differences) |
| Separate saved-payload comparison | Ordered pools and serialized features matched for all 400 March/April users |
| Recipient/access scope and independent evidence handoff | Pending; repository read access does not authorize label use |
| Independent real-result acceptance and final paper | Pending |

The frozen protocol JSON is
[`docs/april300-protocol-freeze.json`](docs/april300-protocol-freeze.json),
SHA-256 `e7fc91710a4fb889490847b9573927492a43ac274fa1b12f1b914a81f0bd132f`.
The [V2 authorization amendment (#25)](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/25)
remains in its isolated stacked checkout: the launcher requires the exact
protocol-to-amendment diff and refuses a merged-main checkout. Merging code
does not grant execution, data-transfer or scientific approval.
Historical purchase-outcome scores, user-level evidence, private rankings and
label-bearing artifacts remain outside Git; no new access scope is granted
by this README. The next research deliverables are independent evidence
verification, an authorized aggregate results summary and the final short
paper/presentation.

## Collaboration

- `main` contains merged implementation and documentation; a merge does not by itself establish independent scientific acceptance. Start from an up-to-date `main`. Use `feature/chenfengru-*` or `feature/xiayuqi-*` for independent work and `chore/*` for maintenance. For example, run `git switch main`, `git pull --ff-only`, and `git switch -c feature/chenfengru-candidate-generation`. Commit selected files, push with `git push -u origin HEAD`, then open a GitHub pull request into `main`. Ask the other member to review shared changes and coordinate before editing their files.
- Put independently authored notes and experiments under [`individual/chenfengru/`](individual/chenfengru/) or [`individual/xiayuqi/`](individual/xiayuqi/). This separates authorship logically. Anyone with repository access can read both directories.
- Put shared dataset utilities in `shared/` and Homework 2 team entry points in `hw2/`. Preserve individually authored implementations and records when exposing them through reusable team APIs. Use `docs/` for shared plans and genuine team decisions. Preserve the course materials under `session/`.
- Create `results/` and `final/report/`, `final/presentation/` and `final/predictions/` when needed. Through review, promote agreed team deliverables to `final/` with the code revision and configuration that produced them. Keep large or restricted artifacts outside Git.
- Write and submit each Session 1 report individually. Use the shared audit and research plan as references, verify claims and the source record personally, and describe your own position and actual team discussion. Keep the original tool-native AI session export separate for course submission.

## Four sessions

1. Confirm the question and personally verify the sources and record. Prepare the individual report and native session export. Record genuine team discussion.
2. Confirm the official protocol. Build conventional retrieval and ranking, and verify temporal features, candidate coverage and the scorer.
3. Freeze one LLM and prompt. Compare LLM reranking with the same conventional path with reranking disabled.
4. Score the frozen predictions, assess uncertainty and failures, and prepare reproducible code, the short paper and the presentation.
