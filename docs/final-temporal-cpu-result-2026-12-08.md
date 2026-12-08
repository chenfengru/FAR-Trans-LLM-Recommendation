# Executed bounded temporal CPU model - 2026-12-08

## Material Passport
- Origin Skill: academic-research-suite / experiment-agent
- Origin Mode: run / post-run verification
- Verification Status: VERIFIED for this fixed CPU run and saved-output checks; LLM/teacher comparison pending
- Version Label: temporal_cpu_20261208_v1

## Outcome and authority
Yuqi explicitly instructed direct execution under the previous CPU/LLM division. This superseded proposal-only execution gates in the earlier #47 preparation; Chen also accepted the fixed protocol in #46 comment7527220020. Exactly one CPU fit completed. No LLM model loaded/called, no September-or-later outcome labels projected, no new final refit, no parameter search. This is exposed July development, not new official FKN evaluation. #45 May200 frozen results remain unchanged.

The selected CPU is LightGBM. This is a CPU baseline/component result, not a completed eligible LLM final system or a claim of beating Supplied Encoder. No teacher same-cohort predictions have been obtained.

## Fixed temporal build
| Snapshot | Role | Users | Eligible assets | Candidate rows | Nonempty truth users | All-zero candidate groups |
|---|---|---:|---:|---:|---:|---:|
|2021-03-01|train|8293|757|414650|2361|5988|
|2021-05-01|train|10178|764|508900|2043|8206|
|2021-07-01|development validation|10604|774|530200|1587|9104|

March target[2021-03-01,2021-04-30); May[2021-05-01,2021-06-30); July[2021-07-01,2021-08-30). Strict pre-snapshot inputs only, binary eligible Buy targets, exact duplicate and negative-ID exclusions, repeats allowed. March+May18471 groups/923550 rows. All groups, including14194 all-zero candidate groups, retained in fit; all validation users retained. No April/June/August training. Populations/universes match original G0 hashes. Full July truth3875 user-asset targets includes626 outside Top50; IDCG uses the full eligible truth.

Ten features and the one recency-frequency rule/config remain as proposed in final-temporal-cpu-protocol-proposal-2026-12-08.json. LightGBM4.6.0 CPU LambdaRank,100 trees,4 threads,15 leaves/depth4,learning_rate0.05,seed20261208. No early stopping and no use of candidate-only built-in NDCG for selection. CPU ties use canonical Latest Buy full50 order then ISIN.

## July full cohort - primary CPU selection
| Method | All10604 nDCG10 | Nonempty1587 mean |
|---|---:|---:|
|lightgbm|0.082428566964|0.550770336536|
|recency_frequency|0.080712301436|0.539302611487|
|restricted_latest_buy|0.080626621337|0.538730115096|

LightGBM minus Latest Buy=+0.001801945627, relative observed change=2.2349%. Fixed incumbent selection chooses LightGBM. Recency-frequency has only a small observed difference; do not broaden its search.

## Fixed outcome-blind July200
Sample was sealed before July labels using Chen V1 outcome-blind hash schema,seed20261208. Same774 eligible universe and Recent-Buy50.38 nonempty truth users;162 empty users.

| Method | All200 nDCG10 | Nonempty38 mean |
|---|---:|---:|
|lightgbm|0.083547995880|0.439726294108|
|recency_frequency|0.078540768075|0.413372463552|
|restricted_latest_buy|0.078540768075|0.413372463552|

## Paired uncertainty
10000 paired-user bootstrap draws,seed20261209,NumPy default_rng PCG64,shared user draws per contrast.95% percentile intervals. No selection/multiplicity correction.

| Cohort / method minus Latest Buy | Mean difference | 95% interval |
|---|---:|---|
|full_july / lightgbm|+0.001801945627|[+0.000822362791,+0.002778137621]|
|full_july / recency_frequency|+0.000085680099|[-0.000070552813,+0.000271898876]|
|july200 / lightgbm|+0.005007227806|[-0.004149533308,+0.014867360210]|
|july200 / recency_frequency|+0.000000000000|[+0.000000000000,+0.000000000000]|

The full-July interval for the observed LightGBM difference is above zero, but July is exposed and used for selection: not a fresh holdout or proof of final-cohort gain. July200 interval spans zero. RF and Latest Buy have equal scores on this sample; this does not assert identical rankings.

## Execution and verification
Build39.567465s; single fit2.213369s; validation1.033359s; supervised command48.069571s. Peak RSS0.8162GiB, below4GiB cap. Exit0, no timeout/retry. Dependency installation/import setup is separate, not included in command runtime.
Pinned Windows wheel installed only into private outputs target, global environment unchanged. Python3.13.14,NumPy2.5.3,SciPy1.18.1,scikit-learn1.9.0. Native import verified.8/8 invented-only boundary/poisoned-future/full-truth/count/tie tests pass(0.047s).
31812 user/method nDCG values equal supplied teacher pure formula exactly; no official evaluator calls. All24 original run payload hashes/sizes verified. Saved Booster reloaded without fitting and all10604 full50 rankings matched original saved rankings. July200 record/pool/feature/sequence/manifest hashes and strict history bounds checked. One sklearn feature-name warning arose from prediction using a positional NumPy matrix with explicit fitted names; the exact feature order was frozen and saved-model ranking equality checked. It did not alter predictions; no claim of an independent second fit.

## Reproduce / provenance
Module: individual.xiayuqi.cpu_track_a.temporal_ltr. CLI arguments are --protocol, --protocol-sha256, --data-dir, --output-dir and optional --package-dir for the isolated LightGBM target. Normal invocation is python -B -m individual.xiayuqi.cpu_track_a.temporal_ltr. Output directory must be new; no automatic retry.
Requires complete project package hierarchy, unchanged input_bridge/cpu_references/matched_scoring/teacher starter, pinned four CSVs, original private G0 aggregate and May input-only configuration source pins in their recorded outputs locations. These are not installed by cloning the PR. Exact private command/FROZEN-PROTOCOL/SOURCE-PINS/environment/supervision receipts are preserved; never substitute a new source hash or live config for the executed one. Runtime configuration is a copy of the proposed JSON with user execution authority attached; code/feature/hyperparameter definitions unchanged.

- Executed implementation SHA256: 94fab46658a268c1117185e74ad56155789f8618d70b55b7f7be784f3fdef3c2
- Frozen protocol SHA256: 6bb5b47e515a05d46bac860d76768585244b05003718b9531f1a5fce1b0ba65b
- Model SHA256: 2d211d778b6da1d8209825a1e00d76156b79f9250e8f5a13027fbaeff9875d7e
- Original run inventory SHA256: 065c723bc1bbba04da6865affc92e79897a600f1470af8f94ef128a40a3a3746
- RESULT.json SHA256: df89cddc12d078a3fac84aec75776bac358dcc43ffdc0267af67567c0790a37a
- Post-run audit SHA256: 6f775b43b9da0d42f1f9d33eb60c41b3da677cfd5c22e550809dc338ad44b554

## Chen handoff / next dependency
Outcome-free July200 original-asset bridge prepared with200 users,10000 aligned historical candidate feature rows,774 eligible assets. Manifest b2dd5345947296885d6b1db1c6ceaab4928d38ef5e31a70c1553bc65adcdfb14. No learned CPU rankings or evaluation truth/scores in the input package. It retains existing historical reference_only Latest Buy values for bridge verification; these MUST NOT be included in LLM messages. No aliases assigned here.
The existing Chen production adapter is May-specific. Chen must implement/review a versioned July context and input/source/model/prompt/token/alias bindings; do not edit constants or bypass May guards. Then propose the bounded200 constrained calls and native return contract under the original division of work. Full50 CPU orders/model/per-user scores/truth remain local for later protected-H3 assembly and independent scoring. Teacher Encoder exact-model/cached-view or saved-output feasibility remains Chen-side; no teacher reference comparison or LLM hybrid quality score is claimed now.
Prepared private package final-july200-input-only-20261208-v1.zip, 228552bytes,5 members, SHA25671df10bcb267ba614708c9ca1b08d5b206fa0ac579d8165e7917285caeadecfa; internal inventory SHA256bf2609becdbe45e17d687c8dc83de7cf24a3855919edf15f5083064b6a134b53. Delivery receipt/link is recorded separately after upload.

Only source/tests and this aggregate report belong in Git. Models, arrays, user IDs, source data, label files, learned rankings, raw private receipt paths and per-user results remain local/private. AI-assisted implementation, execution, evidence checks and scoring disclosed.

Private delivery completed: https://github.com/chenfengru/FAR-Trans-April300-Independent-Verification/releases/tag/final-july200-input-only-20261208-v1 . All four uploaded assets downloaded byte-identically; repository rechecked private. Original run files/models/labels and old May evidence preserved.
