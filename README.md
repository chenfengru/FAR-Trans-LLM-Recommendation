# Lightweight Zero-Shot LLM-Based Financial Asset Reranking on FAR-Trans

Two-person HSE LLM4Rec course project. The planned comparison holds the eligible users, ordered candidate lists, pre-cutoff features and labels fixed. It compares a deterministic history-and-popularity ranker with a frozen zero-shot LLM reranker. Both emit Top-10 asset lists for purchase nDCG@10. The conventional ranker is the fallback. The instructor's split, eligibility and future-purchase window are pending.

- [Team working plan and agreed direction (10 November 2026)](docs/team-plan.md)
- [Research plan and four-session roadmap](docs/research-plan.md)
- [Reproducible dataset audit](docs/dataset-audit.md)
- [Team decision log template](docs/team-decisions.md)
- [Session 1 course instructions](session/s1/session1_research_question_instructions.md) and [project brief](FAR-Trans%20Project.pdf)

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

## Collaboration

- `main` contains reviewed work. Start from an up-to-date `main`. Use `feature/chenfengru-*` or `feature/xiayuqi-*` for independent work and `chore/*` for maintenance. For example, run `git switch main`, `git pull --ff-only`, and `git switch -c feature/chenfengru-candidate-generation`. Commit selected files, push with `git push -u origin HEAD`, then open a GitHub pull request into `main`. Ask the other member to review shared changes and coordinate before editing their files.
- Put independently authored notes and experiments under [`individual/chenfengru/`](individual/chenfengru/) or [`individual/xiayuqi/`](individual/xiayuqi/). This separates authorship logically. Anyone with repository access can read both directories.
- Put reusable code in `shared/`. Add candidate generation, baselines, reranking, evaluation and tests when the corresponding implementation exists. Use `docs/` for shared plans and genuine team decisions. Preserve the course materials under `session/`.
- Create `results/` and `final/report/`, `final/presentation/` and `final/predictions/` when needed. Through review, promote agreed team deliverables to `final/` with the code revision and configuration that produced them. Keep large or restricted artifacts outside Git.
- Write and submit each Session 1 report individually. Use the shared audit and research plan as references, verify claims and the source record personally, and describe your own position and actual team discussion. Keep the original tool-native AI session export separate for course submission.

## Four sessions

1. Confirm the question and personally verify the sources and record. Prepare the individual report and native session export. Record genuine team discussion.
2. Confirm the official protocol. Build conventional retrieval and ranking, and verify temporal features, candidate coverage and the scorer.
3. Freeze one LLM and prompt. Compare LLM reranking with the same conventional path with reranking disabled.
4. Score the frozen predictions, assess uncertainty and failures, and prepare reproducible code, the short paper and the presentation.
