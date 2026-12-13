# Official433 frozen CPU result and team-final handoff

## Decision requested from Chen

The original March+May CPU model produced **0.5218147153259222** on the new official433 cohort in one frozen evaluation. The4330-row prediction file, source snapshots, format acceptance and hash receipts are ready. **The actual CSV, model and user-level inputs remain local and have not been transferred or submitted.** This PR publishes code snapshots and data-free evidence only.

Please confirm:

1. The team's final method/configuration and output method name, using the existing development evidence and latest written FKN rules. Current frozen file uses `frozen_lgbm`; no team-final choice is asserted by this result.
2. The exact model/source/configuration artifact to preserve for final reproducibility. The retained model is the original March+May Booster below; the four-window model was not promoted. Do not select or tune variants using official433 scores.
3. Whether the established private verification workspace/Release is the agreed channel for the exact CSV and frozen model/provenance handoff. This PR itself does not deliver those private files or authorize additional official scoring.

Chen retains paper and LLM execution duties. This handoff concerns Yuqi's CPU input/prediction/verification/scoring contribution; it does not request another model run merely to inspect the result.

## Result and comparisons

| Method | Mean nDCG@10, all433 | CPU minus reference |
|---|---:|---:|
| Frozen original March+May LightGBM | **0.5218147153259222** | — |
| Supplied Latest Buy |0.5017324973355878 |+0.020082217990334383 |
| Supplied Latest Buy or Sell |0.4875304836369749 |+0.034284231688947286 |
| Supplied Qwen3-1.7B Encoder |0.3536965659266998 |+0.16811814939922237 |
| Supplied original-text TF-IDF CBF |0.34986846531765775 |+0.1719462500082644 |
| Supplied Popularity |0.21638089490466908 |+0.3054338204212531 |
| Supplied CBF |0.19189156453440592 |+0.32992315079151624 |

Official evaluator confirms433 users,433 nonempty and0 empty; both means therefore coincide. Reference aggregates are supplied by the same433 package, not independent teacher inference or reference-score reruns. Observed differences do not establish paired significance, a confidence interval, causal LLM effects or generalization.

All six reference recommendation methods were structurally validated (25980 rows); no target purchases were inspected by the audit. Teacher Latest Buy Top10 equals our own initial Recent-Buy50 Top10 for **all433 users**, so the supplied score is an exact unchanged-order output control for this run. This does not claim that the teacher internally used the same full50 candidate pool. No verified433 Ranker result is provided or substituted from old500 data.

## New package and frozen scope

User-provided `FAR_Trans_GSB_FKN_Final_433_v2.zip`, SHA256 `fbe7be43a5046d0364bbfbeb97356055fb71d0b1b797fe9f573aa5e79e9f06b8`, contains19 payloads. Internal protocol/users/reference-prediction pins and all four local raw LF dataset hashes passed. Evaluator, starter, Encoder, Ranker and runtime are byte-identical to the old supplied package. This is internal package validation, not a separately authenticated teacher-channel signature.

Official roster is433, only20 IDs overlap the old500. Use all supplied433 IDs, not the old file or the intersection. Cutoff2021-09-01, window[2021-09-01,2021-10-31),785 eligible assets, exact-row deduplication/negative-ID exclusions and repeat targets remain unchanged. The roster is buyer-conditioned using at least3 distinct evaluation-period buys; that is the teacher's fixed selection, not permission for us to inspect purchases to tune variants. The June–August selection-history rule does not restrict historical features/training to three months.

Latest written FKN instructions give **14 December2026,23:59 MSK** as the final team deadline; defence15 December,10 minutes including questions. They permit custom candidate generation, require identical candidates/initial order for reranking-only comparisons, and state that using a supplied model as final or beating a reference is not required underC1. Do not keep treating the older “must beat Encoder” message as a hard currentC1 pass condition. This does not invent a blanket waiver of every prior course/team LLM research requirement; reconcile the research evidence and final method with Chen. Existing negative/inconclusive LLM results remain reportable. The common benchmark timing details and final hand-in channel are not specified in the ZIP.

The frozen CPU candidate uses the original development-selected March+May100-tree model, unchanged ten numeric features, historical Recent-Buy50 and deterministic score/canonical-rank/ISIN ties. Four-window and #52 retrieval variants were not used. No new training, LLM generation, hybrid rescore, official-score-driven selection, retry or final refit occurred. The official433 file is not automatically the team's final method or submission.

## Input and prediction acceptance

Before the sole official score call: authenticated all19 package payloads, original model/source pins and exact433 users/order; constructed785-asset universe and433×50 historical-only candidates with21650 aligned10-feature rows; sealed input inventory; generated one full50 ranking and one Top10 CSV; independently checked exact header,4330 rows, one method, ranks1–10 and ten distinct eligible original ISINs/user; then froze predictions/model/input hashes.

Raw source bytes are hashed/decoded to apply date gates, but no future event is projected into the input bundle. **Target labels are used only inside the official evaluator after freeze.** It exited0 with empty stderr. Post-run audit checks saved files, score receipts and reference recommendations, without another fit/prediction/evaluator call or reading per-user truth/scores. Existing tested feature-source parity was verified; no claim of a new15-test execution is made for this433 run.

## Essential SHA-256 bindings

| Artifact | SHA-256 |
|---|---|
| Original March+May model | `2d211d778b6da1d8209825a1e00d76156b79f9250e8f5a13027fbaeff9875d7e` |
| Official protocol | `6bd2b7ef52c4e213f82537c73247e8d920ffcaa8430bff7153015ec23ea764a9` |
| Official users | `eaf915bb84a1c9753164745544a62c3e555fbf45f992a9d002f6b4e84a8a000a` |
| Private predictions CSV | `4145ffe4dfe9e2e57f11ba524af541ee3c2dfa7b0a8401655fbb2400810c1d0a` |
| Input-only inventory | `a970cfabb483e0b80731139e925f8bfaf0f03461deec2ec6b421fef386f26b3c` |
| Official evaluator | `f1d0db35c230da6630ed66a3005d1c8efd47f5bc0c5c2a2b41cbace205f76e1e` |
| Executed runner | `a37f52546e769a58b193a0818d59eb5b3cd5763c7426a3d9a7f300368b6cdbd7` |
| Post-run acceptance/audit receipt | `8141b981b3399dafba078fdd92df9731ace820921552c3f40d7f2b0c43dd3901` |
| Result | `abf36403d18ae3d016d14edd6e491c9bb361696c6f8b322e785c3ccb9dd8191e` |
| Private run inventory | `976d7cdc4d98aab33824c18b3cdee0d7d5f05a8d2da72af6ce2bba3799142436` |

Current CSV label is `frozen_lgbm`. Any agreed method-name-only change creates a different byte artifact/hash and should be recorded separately while preserving the original; no new model choice or performance score is implied by renaming.

## Source snapshots and reproduction prerequisites

This PR is stacked on frozen #47 head `aeb271c06dd6e79992c3590682937ccb977d7b98` so its checkout contains the required temporal helpers. #47 is not modified or merged here. The new433 code was executed locally before publication; exact source-byte snapshots are now under `docs/scoring-provenance/official433-20261211/source/`. File hashes, not a claim that the earlier #47 commit contained this runner, identify what actually ran.

**These are archival source snapshots. Do not execute them from the tracked docs directory**: they place output next to their source file. They must be staged, byte-preserving, in an ignored private output directory before a separately permitted reproduction. Existing frozen output must never be overwritten or rerun merely for review.

For source/receipt inspection, no model, tokenizer or score run is needed. Full reproduction requires a separate complete checkout of this PR, Python3.13.14/NumPy2.5.3/LightGBM4.6.0 CPU environment, original raw LF dataset files at their frozen hashes, the exact new433 package, and private original model/provenance context. No credentials or private artifacts are embedded in Git. Use a byte-preserving/LF-preserving checkout for pinned helper code and preserve archive/dataset bytes; never bypass a raw-hash mismatch by editing expected pins. The provenance directory has scoped `-text` handling so its exact receipt/source bytes are not converted by checkout line-ending settings.

Required private layout, relative to repository root:

```text
data/final-official-lf-20261128/                  # four raw hash-matching CSVs
outputs/final-official433-intake-20261211/
  FAR_Trans_GSB_FKN_Final_433_v2/                # unchanged19 package payloads
  PACKAGE-INVENTORY.json                       # supplied data-free inventory
outputs/temporal-cpu-20261208-v1/run/
  lightgbm-model.txt                           # hash above
  INVENTORY.json                              # original hash065c723b…3746
  SOURCE-PINS.json                             # original frozen helper hashes
outputs/official433-frozen-cpu-20261211/        # fresh ignored staging directory
  prepare_and_evaluate.py
  supervise.py
  audit.py
```

Use the provided `PACKAGE-INVENTORY.json` byte-for-byte, and obtain the actual original model/context privately; do not manufacture a replacement inventory/model. The worker verifies raw/model/protocol/user/source hashes. It first seals inputs/predictions, then makes one evaluator call. The actual command executed was:

```text
python -B outputs/official433-frozen-cpu-20261211/supervise.py
```

`supervise.py` is the **actual Windows-specific supervisor** (`ctypes.windll`), not claimed tested on Chen's Mac. It launches the exact worker with four CPU threads/hash-seed0/bytecode disabled, enforces stage deadlines and monitors preparation-worker memory. A Mac port/supervisor needs separate review and receipts; it cannot be claimed as the original verified Windows run. The scoring worker's direct command is `python -B outputs/official433-frozen-cpu-20261211/prepare_and_evaluate.py`, but independent execution supervision and explicit official-evaluation scope remain necessary. Do not run that command in the docs archive or treat this handoff as authorization for additional scores/variants.

The saved aggregate/acceptance receipts suffice to review the existing score. Once the actual CSV is privately delivered, its raw SHA256 can be checked without parsing labels or rerunning the evaluator.

## Timing and limitations

Historical preparation6.819685099995695s; model load/prediction/CSV validation0.07888509999611415s; evaluator3.8353028999990784s (not generation latency). Internal worker-function elapsed10.765616299991962s; process-supervised wall18.040122099992004s includes imports/startup/monitoring. Preparation-worker peak785879040bytes (<4GiB); evaluator subprocess memory was not independently sampled. No retry, new dependency install or global environment change. Training time belongs to the preserved original run, not this prediction-only invocation.

This is local timing with source/data hashing and private artifact writes, not the yet-to-be-announced cross-team common timing/tie-break measurement. Teacher reference inference/cost was not reproduced.

The copied receipts are immutable historical execution records: fields such as `uploads:0` describe the scoring run before this later data-free PR publication. All raw user/asset inputs, actual predictions, weights, truth and per-user records remain private. No gold per-user scores or purchases were exported. Official scores were not used to select variants. No PR merge, private-file transfer or teacher submission is performed by this handoff. AI-assisted implementation, monitoring, receipt verification and PR preparation disclosed.
