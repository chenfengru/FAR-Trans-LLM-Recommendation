## Material Passport

- Origin Skill / Mode: academic-research-suite experiment-agent / run, inline execution and receipt interpretation
- Origin Date: 2026-12-10 (Europe/Moscow)
- Verification Status: ANALYZED; executed once, artifact hashes and arithmetic audited, no training or score rerun
- Version Label: four_window_cpu_result_v1

## Decision

**Keep the original March+May model.** The one predeclared February/March/April/May model did not satisfy the agreed advancement rule. Do not start a final February–July refit or another search from this result.

Protocol was confirmed in [Chen's #47 reply](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/47#issuecomment-7592831254), then explicitly authorized by Yuqi in the current chat. Exact protocol SHA-256: `54e7dbc91e98675e0d4bcd6ea0c139f1a3abcd3be5cdc638ddfc04b4046d9262`. All ten features,100-tree LightGBM4.6.0 configuration, snapshot-specific Recent-Buy50 policy, deterministic ties and unit weights remained unchanged.

## Fixed July comparison

All10604 users,774 eligible assets and original ordered candidate pools/features/truth were reused unchanged. The9017 empty-truth users count as zero. Primary contrast is four-window minus original March+May; July200 is a descriptive same-pass slice only.

| Method | All10604 nDCG@10 | Nonempty1587 nDCG@10 |
|---|---:|---:|
| Original March+May LightGBM | 0.08242856696367941 | 0.5507703365361415 |
| New February–May four-window LightGBM | 0.08140675007737552 | 0.5439427711534279 |
| Restricted Latest Buy | 0.0806266213369384 | 0.5387301150957119 |

Paired mean difference: **-0.0010218168863038914**, approximately-1.23964% relative to the old model. The10000 paired-user bootstrap interval is **[-0.001604467463747963, -0.0004578185712479215]**, Python `random.Random.randrange`, seed20261209, linearly interpolated percentile endpoints. All empty users remain in resamples. Difference-of-aggregate-means can differ from mean-of-paired-differences at floating-point rounding only.

Both the positive-mean and positive-lower-endpoint requirements fail. This interval is conditional exposed-development evidence, not fresh confirmatory or selection-adjusted inference. No new official cohort or LLM quality claim follows.

| Same-pass fixed July200 slice | All200 nDCG@10 | Nonempty38 nDCG@10 |
|---|---:|---:|
| Original March+May | 0.08354799588045124 | 0.4397262941076381 |
| Four-window | 0.08333814218796227 | 0.4386218009892751 |
| Restricted Latest Buy | 0.07854076807482631 | 0.4133724635517174 |

The authenticated original outcome-blind200-user sample was matched exactly. These metrics are sliced from the same10604 score vectors, without another prediction/score/fit/hybrid pass, and do not determine model selection.

## Training data and measured cost

| Cutoff | Target interval, end exclusive | Groups | Rows | All-zero groups | Preparation |
|---|---|---:|---:|---:|---|
| February1 | [February1, April2) | 8154 | 407700 | 6088 | newly built historical inputs |
| March1 | [March1, April30) | 8293 | 414650 | 5988 | authenticated original cache |
| April1 | [April1, May31) | 9986 | 499300 | 7705 | newly built historical inputs |
| May1 | [May1, June30) | 10178 | 508900 | 8206 | authenticated original cache |

Total36611 groups/1830550 rows; all27987 all-zero groups retained. New feature matrices, user membership and pools were sealed before their target labels were projected. All training target windows finish before July1. Adjacent60-day targets overlap and alter temporal weighting; this is not a pure causal estimate of sample-size expansion. Snapshot eligibility/categories/history remain strictly pre-cutoff.

| Cost | Measured value |
|---|---:|
| Snapshot build and July input preparation | 21.859584199999517s |
| New fit including concatenation | 4.791713200000231s |
| Prediction, freeze, full score and slice | 0.9055130000015197s |
|10000 paired bootstrap draws | 56.207437500001106s |
| Supervised worker total | 89.16280630000256s |
| Process peak RSS | 791408640 bytes, about0.7371GiB |

Old measured fit was2.213368699998682s; new fit is about2.165× that descriptive cost. Build/peak comparisons are not controlled benchmarks because original March/May matrices were reused. Four threads,4GiB and900/900/300/300s phase caps all passed. Exactly one new fit/prediction/score/bootstrap, zero retries; supervisor exited0 and confirmed termination. Its last observed phase was bootstrap because it polled once per second; the worker's final checkpoint is complete.

## Verification and provenance

15/15 synthetic tests passed (0.146s), covering original date gates, full-universe target denominator, sampling/ties, exact four-window contract, drift refusal and conservative decision boundaries. The test setup initially referenced a document not present locally; that reference was corrected before this passing run and before the worker started. No learner was fitted in tests.

All original24 artifact hashes and original source pins still match; old Booster remains byte-identical. New model has100 trees and the same saved feature names/order.10604 exact teacher-formula crosschecks occurred inside the sole score pass. Post-run audit verified saved score arithmetic, original score reuse,200-user slicing, freeze/model/source pins, artifact inventory and resource receipts, without another fit/prediction/ranking-score/bootstrap pass.

One nonfatal stderr warning reports that NumPy input lacks sklearn feature-name metadata. The frozen10-column order, feature bytes and saved model names were checked; no source adjustment or rerun was used to remove it.

| SHA-256 binding | Value |
|---|---|
| Executed worker source | `5515878cb74e605bfe3186557c14dbecf48f357bd562f2e43d284d766d831061` |
| New four-window model | `9806126281a3eaa3840cbc5ddb12163da3b91dc33aebf7b21efbc38da339a01e` |
| Preserved original model | `2d211d778b6da1d8209825a1e00d76156b79f9250e8f5a13027fbaeff9875d7e` |
| Result | `4de869db52fa116f4c0ef6ea7424e9aedfeda77b772db9cabd8b2392f3b65ce2` |
| Run inventory | `2dfc0aac5d61cfb2a6e50bff08b068cb7958f8c6b2898a46205e8330f00530b6` |
| Post-run audit | `368711de69e6111464b30f97765817b9e06fafba2fe8311f1c75bf7f57e243c1` |

Exact command: `python -B outputs/four-window-cpu-20261210-v1/supervise.py`; it launches `python -B -m individual.xiayuqi.cpu_track_a.temporal_expansion` with Python hash seed0, OMP threads4 and bytecode disabled. Existing isolated LightGBM4.6.0/NumPy2.5.3 dependencies were reused; no dependencies installed or global environment changed. Exact data-free source/aggregate receipts are under `docs/scoring-provenance/four-window-20261210/`. Private model/data/label/truth/prediction/per-user artifacts stay in Git-ignored `outputs/four-window-cpu-20261210-v1/` and the preserved original run.

## Interpretation checks

11/11 methodological fallacy checks reviewed inline: (1) full/nonempty and200-user directions agree, unmeasured strata not assessed; (2) no individual benefit inferred from means; (3) fixed historical warm cohort limits generalization; (4) no causal adjustment/collider claim; (5) all9017 empty users retained; (6) earlier July winner selection prevents fresh-test interpretation; (7) no successful/nonempty-only filtering; (8) one new primary contrast, no post-result search; (9) frozen recipe and unchanged null result retained, historical adaptive development disclosed; (10) overlapping windows change weighting and data volume, no pure sample-size causal claim; (11) feature/target chronology enforced, no reverse-causality claim. User-level bootstrap describes this exposed July cohort, not temporal-shift uncertainty or a new-official-cohort guarantee.

Stopped under the agreed rule. No LLM calls, September scoring, final refit, new official-label access, user records in Git or PR merge. AI-assisted implementation, monitoring and receipt checks disclosed.
