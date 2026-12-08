# PR46 independent review and bounded CPU proposal

## Material Passport
- Origin Skill: academic-research-suite / experiment-agent
- Origin Mode: plan
- Origin Date: 2026-12-08
- Verification Status: source/environment/date checks completed; training and model feasibility UNVERIFIED
- Version Label: yuqi_temporal_cpu_proposal_v1

## Scope and review decision
Review of #46 at 8ac2f86920f669af630fc6aa16d6b3d63a412804. Yuqi accepts the bounded preparation role now: leakage-safe protocol, CPU feasibility, teacher comparison interface review, later independent acceptance/scoring. The completed #45 stays closed. A new fit/label build/model run is not claimed or started by this preparation; joint freeze of the accompanying JSON and exact execution scope is next. Chen retains paper and actual LLM execution.

The proposed March+May training / July development split is temporally admissible under the instructor permission as relayed by Chen. That relay is not the publicly released new final protocol. New user list, exclusions, reference identity and scoring/timing package remain required. Do not equate failure to beat a reference with automatic zero benchmark points.

## Source-review findings
1. Freeze training LABEL end <= validation cutoff, not just training cutoff. Exact60-day arithmetic checked: March ends Apr30 exclusive; May ends Jun30; July ends Aug30; September ends Oct31. June ends Jul31 and cannot train a July model; August ends Sep30 and cannot train a September model. Repeated users across snapshots are legitimate temporal personalization but are not independent samples.
2. First pass uses March+May only, all as-of warm users. Exclude optional April and Item-CF features to bound work. Any official user/training exclusions must be incorporated before execution; never infer them from old500.
3. All-zero training groups must be explicit, not a reason to drop users from evaluation. Retain them in the first-pass build, report their zero-gradient status and candidate recall. Binary candidate labels do not change the full eligible truth IDCG during evaluation.
4. LightGBM's internal group NDCG only sees candidate rows; it cannot serve as full-universe evaluation when targets are outside Top50. One fixed100-tree fit, no early stopping/search, external full-truth July score for selection.
5. Existing May Qwen outputs can support a new CPU hybrid only if original pool/prompts/mappings stay byte-compatible. May is now a training window and cannot be an independent validation of that learner. Do not retune existing H1/H2/H3 or revise completed negative results.
6. July200 sample is outcome-blind and sealed BEFORE labels/model results. CPU selection uses full July cohort; the July200 LLM comparison is exposed development and shares this selection, not an untouched holdout. Always identify which denominator/table is used.
7. Teacher comparison needs a lossless explicit-user interface and an input-only preparation boundary. Current teacher CLI cannot accept a users file; its prepare-only path calls load_data and constructs truth before exporting prompts. It is not safe to invoke that path as label-free inference preparation.
8. Teacher Encoder generates over the FULL eligible asset corpus, not200 users or Top50. Changing it to50 assets would change TF-IDF and method semantics. Teacher runtime is PyTorch CPU/CUDA, not native MLX/MPS; an MLX conversion or Qwen3-4B substitution must be labelled an adaptation, not exact teacher execution.

## Concrete CPU protocol
See final-temporal-cpu-protocol-proposal-2026-12-08.json for exact ten features, deterministic recency/frequency formula, LightGBM configuration, groups, split/selection and resource caps.

Features use only strict pre-snapshot inputs: days since last Buy and missing indicator, 7/30/90-day and lifetime counts, canonical Latest Buy rank, existing G1 category affinity, global distinct buyers and pool-relative popularity. No IDs as learned features, future category backfill, outcome-normalized counts, profit or post-cutoff price features. Same dedup/exclusions, eligible universe and deterministic Recent-Buy50 as existing G0/G1.

Fixed rule: has_prior_buy/(1+days_since_last_buy)+0.05*log1p(buy_count_30d). One learner: LightGBM4.6.0 LambdaRank, CPU4 threads,100 trees,15 leaves/depth4,learning_rate0.05,seed20261208; details in JSON. No extra feature/model search.

Estimated upper training rows923550 from historical18471 user-window groups; July530200 rows from historical10604 users. These are aggregate-derived estimates, not newly materialized counts. Dense float32 ten-feature matrices together require about58.2MB before labels, strings, learner bins and working copies; this is not a peak-memory estimate. Stream/release raw projected records; reserve4GiB peak RSS cap and report measured usage. Proposed caps: build15min,fit15min,validation5min; single fit, no retry. Exceeding a cap stops and records incomplete work; it does not invent a result or silently change the configuration.

CPU selection starts LatestBuy, then fixed RF then learnedCPU; replace only if full July all-user nDCG improves >1e-12. Predicted score ties use LatestBuy rank then original ISIN. Selected learned protected-H3 is a new system. Require actual LLM ranking changes and CPU-only ablation; a tiny/nonzero weight alone is not evidence of contribution. No automatic final submission.

## Environment checks
Windows64-bit Python3.13.14;16 logical CPUs;13.86GiB RAM,5.58GiB available at inspection. Installed metadata: NumPy2.5.3,SciPy1.18.1,scikit-learn1.9.0,torch2.14.0+cpu. LightGBM and transformers absent. Metadata/spec availability is not native import/runtime certification.

PyPI lists LightGBM4.6.0 Windows wheel lightgbm-4.6.0-py3-none-win_amd64.whl (1451509 bytes), SHA25637089ee95664b6550a7189d887dbf098e3eadab03537e411f52c63c121e3ba4b. Metadata only; not downloaded/installed/import-tested. It is a feasible CPU path subject to isolated dependency/native-load verification, not a completed fit. Avoid altering the current environment globally.

## Teacher exact-method feasibility
Pinned teacher repository revision97a6d453ef4de83f18ee2587e2e39b72f3663539, project/far-trans-llm. README/source inspected, no commands that read real data or load models executed.
- Model Qwen/Qwen3-1.7B revision70d244cc86ccca08cf5af4e1e306ecf908b1ad5e; greedy, thinking disabled,8192 context; Encoder max160/Ranker max512 new tokens.
- Measured teacher environment torch2.11.0+cu128/transformers4.57.6,NVIDIA5070Ti Laptop,bfloat16. CPU runs float32. Cached-only by default, downloads require explicit option. Current Yuqi environment lacks model runtime and GPU; Chen must assess her exact-model/backend feasibility or obtain teacher frozen outputs.
- Encoder uses per-asset metadata paraphrases plus separate original/generated TF-IDF views and full eligible-universe ranking. Original-text CBF is its matched control. Empty/over40-word output under explicit fallback uses original source text; preserve that accounting.
- Ranker uses CBF50, history/recent events, original ISIN output, its own extraction repairs and optional candidate-first10 fallback. Keep teacher protocol distinct from team strict aliases/Control behavior.
- Supplied source loader picks its own deterministic warm sample and has no explicit-user argument. Build a separately versioned lossless outcome-free adapter with frozen selected-user/pool/metadata/history pins; require synthetic equality to original teacher pure functions before any comparison. Evaluation must be separate, and all four supplied CPU baselines use the exact same selected cohort/cutoff/window.
- May Encoder calls <=764 eligible assets before cache deduplication (not200); exact source-description duplicate count not inspected. Ranker optional <=200 user calls. July Encoder requires its own full eligible corpus count A_July, not assumed equal764 or785; July Ranker optional200, team constrained200. These are proposed upper workload counts, NOT authorized calls or measured runtime estimates.
- Start with teacher-provided exact-cohort saved predictions if available. Otherwise Chen estimates actual pinned-model cost before proposing a tiny separately scoped backend feasibility pilot; pilot calls count within its phase budget, no automatic CPU fallback or retry. New teacher/July calls are not authorized here.

## Freeze questions for Chen
Please confirm: exact C1 comparator (Encoder versus Ranker), availability of exact-model/backend or teacher saved outputs, and agreement/revisions to the JSON CPU proposal/caps. Resolve new official package exclusions when released. Scope agreement is distinct from a concrete run instruction; no broad tuning or final refit in this first pass. Do not reopen #45 or add paper duties to Yuqi.

## Provenance and delivery
Environment/date receipts remain local under outputs/pr46-feasibility-20261208. No raw CSV, user IDs, labels, truth, weights, response records, scoring or training outputs were read/generated by this review. Pure source, dependency metadata, hardware capacity and date arithmetic only. Teacher source hashes accompany this proposal. Historical receipts remain unchanged; all documentation-only.

Sources: [teacher README](https://github.com/dryjins/RecSys-LLMs/blob/97a6d453ef4de83f18ee2587e2e39b72f3663539/project/far-trans-llm/README.md), [teacher adapter](https://github.com/dryjins/RecSys-LLMs/blob/97a6d453ef4de83f18ee2587e2e39b72f3663539/project/far-trans-llm/data_adapter.py), [LightGBM parameters](https://lightgbm.readthedocs.io/en/stable/Parameters.html), [LightGBM4.6.0 distribution](https://pypi.org/project/lightgbm/4.6.0/).

AI-assisted source review, protocol design and environment checks disclosed.
