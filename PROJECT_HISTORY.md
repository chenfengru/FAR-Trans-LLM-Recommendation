# Project history and development records

[Final study and reproduction guide](README.md)

This archive preserves earlier course work and experiment-specific checks. Status notes refer to their respective experiments. Use the main README for the final Official433 results.

## Homework 2 overview

Two-person HSE LLM4Rec course project. The Homework 2 comparison holds the eligible users, ordered candidate lists, pre-cutoff features and labels fixed. It compares a deterministic history-and-popularity ranker with a frozen zero-shot LLM reranker, with deterministic fallback and purchase nDCG@10. The frozen Mac experiment and aggregate results are published in [docs/hw2-results/](docs/hw2-results/). [Xia Yuqi's independent Windows verification](docs/hw2-independent-verification.md) is complete: all six means and published paired statistics match exactly using the handed-off Mac inputs and Python 3.10.11.

- [Team working plan and agreed direction (10 November 2026)](docs/team-plan.md)
- [Research plan and four-session roadmap](docs/research-plan.md)
- [Reproducible dataset audit](docs/dataset-audit.md)
- [Team decision log template](docs/team-decisions.md)
- [Session 1 course instructions](session/s1/session1_research_question_instructions.md) and [project brief](session/project_FKN.md)

## Reference scores

The following are reported as same-433 package-supplied reference aggregates in the pinned team handoff, not independently rerun methods. Identical candidate pools are not assumed. Their cohort provenance is based on the recorded team verification, not a new inspection of the original private instructor package in this documentation update.

| Method | Supplied nDCG@10 |
|---|---:|
| Latest Buy | 0.5017324973 |
| Latest Buy or Sell | 0.4875304836 |
| Encoder | 0.3536965659 |
| Original-text CBF | 0.3498684653 |
| Popularity | 0.2163808949 |
| CBF | 0.1918915645 |

### Historical development and diagnostic experiments

April300, May200, May50 G2, July200 and September500 are distinct historical cohorts or diagnostic designs, not Official433 results. Their metrics must be reported separately with cohort, window and denominator; do not combine them into an official performance leaderboard or use them to imply a final-cohort gain. The PR index below identifies the corresponding evidence.

#### July200 weak-fusion sensitivity analysis (historical only)

Fixed July 2021 development cohort: 200 users, 38 nonempty truth and 162 empty-truth zeros; target [2021-07-01, 2021-08-30). Reused frozen CPU and accepted constrained LLM rankings; no new model calls or training.

| Protected CPU prefix K | LLM weight | All-user nDCG@10 | Nonempty nDCG@10 |
|---|---:|---:|---:|
| CPU only | 0 | 0.083548 | 0.439726 |
| Original H3 (3) | 0.50 | 0.083383 | 0.438857 |
| 3 | 0.10 | 0.084985 | 0.447288 |
| 3 | 0.25 | 0.084434 | 0.444390 |
| 5 | 0.25 | 0.084524 | 0.444865 |
| 5 | 0.50 | 0.085207 | 0.448459 |
| 7 | 0.25 | 0.084397 | 0.444194 |
| 7 | 0.50 | 0.083576 | 0.439874 |

All six observed means exceed the cached CPU mean. Only K=3, weight 0.10 has a pointwise 95% CPU contrast interval excluding zero (+0.001437; [0.000169, 0.003224]); all other CPU and all H3 intervals include zero. These are exploratory, unadjusted intervals on exposed development data, not a significance or final-method selection claim. H3 cached per-user provenance is limited. All protected prefixes verified, zero fallbacks; independent saved-list audit passed, without independent interval reconstruction.

[Complete July200 results, intervals and limitations](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/blob/10f280f40e6877f45062f2061a1ad4f4ddf06999/docs/final-july200-weak-fusion-results-2026-12-12.md).

### Research and pull request index

| PR | Scope | Current status |
|---|---|---|
| [#47](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/47) | Frozen temporal CPU ranker | Merged into main, parent of #53 |
| [#53](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/53) | Official433 final H3 scoring and delivery | Score complete; CSV privately delivered; recipient verified the exact bytes |
| [#54](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/54) | Official433 constrained LLM adapter | Full evidence accepted; frozen source; integrated into main |
| [#51](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/51) | G2 constrained factorial diagnostic | 210/210 legal/EOS; 50 complete quartets; 10/10 identical repeat pairs |
| [#50](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/50) | G2 free-form factorial diagnostic | 210 calls, 110 valid; independent evidence accepted |
| [#44](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/44) | Shared LLM and May200 executor | Historical execution/scoring complete; integrated into main |
| [#49](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/49) | July200 constrained production | Completed and closed; frozen branch retained |
| [#46](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/46) | September500 CPU benchmark | Closed without merge; historical, superseded by Official433 |
| [#52](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/52) | Deferred research | Closed without merge; proposal retained for future research, not part of final scoring |
| [#55](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/55) | July200 weak-fusion exploratory diagnostic | All six historical configurations completed and saved-list audit passed; integrated into main |
| [#63](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/63) | Final integration including #64 | Merged into main |
| [#65](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/65) | CPU and MLX prerequisite checks, macOS CPU profile | Merged at `d063f57` |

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

**Research question.** With the eligible users, ordered Top50 candidates,
pre-cutoff numeric features, prompt structure and frozen zero-shot model held
fixed, does reassigning the anonymous candidate IDs (A0 identity versus A1
permutation seed 3101) change raw output validity or the decoded
original-asset ranking?

**Current status.** The core analysis code is merged. April300 was a completed
historical exploratory experiment over 300 users, 763 eligible assets and 600
planned A0/A1 slots. The independently audited run sealed 600/600 slots:
599 raw-valid and native-complete outputs, plus one preserved A1 operational
error scored with the original asset-ID Control fallback after a low-battery
interruption. The same-run resume dispatched only the 140 previously
unreserved slots. Historical purchase-outcome metrics and all user-level
evidence remain in owner-only local storage. This repository documents
aggregate counts and the reproducible synthetic pipeline only.

**Implementation map.**

- `hw3/analysis/april300_label_free.py` and `hw3/analysis/label_free_metrics.py`:
  label-free raw-validity and ranking-sensitivity analysis.
- `hw3/analysis/april300_accuracy_handoff.py`,
  `april300_truth_adapter.py`, `april300_baselines.py` and
  `april300_coverage.py`: frozen-protocol accuracy, baselines, coverage and
  oracle pipeline.
- `hw3/analysis/april300_authorized_accuracy.py`: separate fail-closed
  historical-scoring entry point. Its synthetic mode needs no real data; real
  scoring requires the private pinned packet and an explicit authorization
  record.
- `hw3/analysis/april300_extension_*`: post-hoc exploratory Control feature
  ablations and saved-A0 hybrids.
- `hw3/evaluation/`: independent evaluator, statistics and saved-native audit.
- `hw3/inference/`, `hw3/handoff/` and `hw3/id_swap/`: paired runner, attempt
  Journal, normalized-input handoff and alias binding.

**Primary and exploratory endpoints.** The research-primary endpoint is paired
raw invalidity for A0 versus A1 (two-sided exact McNemar, alpha 0.05). The
course outcome is mean fallback-inclusive purchase nDCG@10 over all 300 users,
with a separately reported nonempty-truth subset. Ranking sensitivity
(Overlap@10 and exact-order agreement) is exploratory evidence of binding
sensitivity. The fixed feature ablations and hybrids are post-hoc exploratory
work and remain labelled as such; they do not establish generalization.

**Reproduce synthetically (no labels or model).**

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

The integrated suite reports 190 tests passing on CPython 3.10.11 and
3.12.12. These commands do not perform real historical scoring.

**Authorizations and limitations.** The frozen April protocol is
`docs/april300-protocol-freeze.json`, SHA-256
`e7fc91710a4fb889490847b9573927492a43ac274fa1b12f1b914a81f0bd132f`.
The V2 authorization amendment is retained in its isolated stacked checkout
because its launcher deliberately requires the exact protocol-to-amendment
diff and refuses a merged-main checkout. It carries no pre-authorized
execution. Independent real-artifact replay and any label-bearing handoff
remain pending. The strict Windows raw-source comparison was refused with
exit 2; a separate saved-payload comparison matched ordered pools and
serialized features for all 400 users. Official final and hidden evaluation
data were not used in this historical Homework 3 experiment.

## Collaboration

- `main` contains reviewed work. Start from an up-to-date `main`. Use `feature/chenfengru-*` or `feature/xiayuqi-*` for independent work and `chore/*` for maintenance. For example, run `git switch main`, `git pull --ff-only`, and `git switch -c feature/chenfengru-candidate-generation`. Commit selected files, push with `git push -u origin HEAD`, then open a GitHub pull request into `main`. Ask the other member to review shared changes and coordinate before editing their files.
- Put independently authored notes and experiments under [`individual/chenfengru/`](individual/chenfengru/) or [`individual/xiayuqi/`](individual/xiayuqi/). This separates authorship logically. Anyone with repository access can read both directories.
- Put shared dataset utilities in `shared/` and Homework 2 team entry points in `hw2/`. Preserve individually authored implementations and records when exposing them through reusable team APIs. Use `docs/` for shared plans and genuine team decisions. Preserve the course materials under `session/`.
- Create `results/` and `final/report/`, `final/presentation/` and `final/predictions/` when needed. Through review, promote agreed team deliverables to `final/` with the code revision and configuration that produced them. Keep large or restricted artifacts outside Git.
- Write and submit each Session 1 report individually. Use the shared audit and research plan as references, verify claims and the source record personally, and describe your own position and actual team discussion. Keep the original tool-native AI session export separate for course submission.

## Four sessions

1. Confirm the question and personally verify the sources and record. Prepare the individual report and native session export. Record genuine team discussion.
2. Confirm the official protocol. Build conventional retrieval and ranking, and verify temporal features, candidate coverage and the scorer.
3. Freeze one LLM and prompt. Compare LLM reranking with the same conventional path with reranking disabled.
4. Score the frozen predictions, assess uncertainty and failures, and prepare reproducible code, the short paper and the presentation.
