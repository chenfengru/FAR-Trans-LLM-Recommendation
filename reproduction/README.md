## Portable v1 closeout (13 December 2026)

Start with [the two-mode quickstart](QUICKSTART.md), then review the
[instructor-only material scope](INSTRUCTOR_HANDOFF.md). New separately versioned
interfaces: `reproduction.cpu` (input-only prepare, fixed optional train,
checkpoint predict), `reproduction.llm` (model-free command plan and explicitly
authorized dispatch to the unchanged native adapter), `reproduction.bundle`
(saved-list validation) and `reproduction.materials` (byte-only inventory).
Prediction and evaluation are separate. New source does not authorize actual
experiments, native execution or private delivery. Historical notes below remain
as originally recorded. Current verification and limitations are in
[the closeout report](CLOSEOUT.md).

---

# Instructor quickstart and reproducibility guide

This is a convenience layer over the preserved research implementation. It does not replace the exact execution sources or the archived evidence. The final method and published Official433 score remain frozen.

## 1. Run immediately (no model, private data, or network)

From the repository root, using Python 3.10+:

```sh
python -B -m reproduction.run demo
python -B -m unittest reproduction.test_run -v
```

The demo uses invented users/assets, a stand-in saved LLM ranking, and the actual original H3 fusion function, **not real LLM inference**. Expected 1 user, 10 rows, 0 model/evaluator calls; demo CSV SHA-256 `c350a071d48bb05b57d29bace0766da30af1d62ca082ce82acc7b05cfc600b6c`. Optional: create an ignored output directory first, then pass `--output outputs/demo.csv` (must not already exist). The nine invented-input tests passed on Linux CPython 3.13.5 using a local source copy with the exact frozen fusion SHA and the uploaded wrapper/test Git blobs. This is not a full integrated-repository test run.

## 2. Reuse rank fusion with your own accepted rankings

The public function is `reproduction.run.assemble`. The CLI accepts a JSON bundle with five keys:
- `users`: ordered, distinct string IDs.
- `eligible`: all eligible distinct asset IDs (at least 50).
- `pools`: records in the same user order, each with `user_id` and 50 distinct `ordered_candidates`.
- `cpu`: records in the same user order, each with `user_id` and `ranking` containing all 50 pool assets, sorted by CPU rank.
- `llm`: records in the same user order, each with `user_id`, `pool_sha256` and `ranking` containing 10 distinct original asset IDs already accepted by the LLM-output validator.

Compute the pool digest using `sha(canonical(pool))` from the wrapper (sorted-key compact ASCII JSON followed by one LF). Supply a trusted external bundle SHA-256. A digest only binds bytes; input provenance, temporal cutoff and native-output acceptance must be established separately by the caller.

```sh
python -B -m reproduction.run assemble --bundle /private/accepted-bundle.json \
  --sha256 TRUSTED_BUNDLE_SHA256 --variant H3 --output /private/new-predictions.csv
```

H1 uses B+0.25L; H2 uses B+0.5L; H3 protects the first three CPU items and uses H2 for the other seven. B=1/(10+CPU rank), L=1/(10+LLM rank), with L=0 outside the accepted LLM Top10. CPU ranks break ties before original asset IDs. No training, inference, truth access, official scoring, retries or fallback occurs in this convenience layer. New outputs use a reusable method name, not the official submission name.

## 3. Verify or reassemble the exact Official433 prediction file

Verify the already-delivered file without scoring:

```sh
python -B -m reproduction.run verify --predictions /private/predictions.csv
```

Expected 268918 bytes and SHA-256 `847c202a71e7270baa0fd2fb8b30cd78b38cdf73f3c55eb507f49686b2bd6eac`.

With the approved, exact saved inputs:

```sh
python -B -m reproduction.run replay --cpu-dir /private/official433-cpu-run \
  --llm-rankings /private/accepted-native/rankings.json \
  --output /private/reassembled-predictions.csv
```

The CPU directory needs original `INPUT-INVENTORY.json`, `users.txt`, `eligible.json`, `inputs.json`, and `rankings.full50.jsonl`. The LLM file must be the previously accepted original-asset ranking array from the native-evidence handoff. The wrapper checks the external frozen hashes in [official433.json](official433.json), file sizes, roster/order, exact candidate pools, H3 protected prefix, frozen fusion source and final CSV SHA before exclusively creating the output. No actual Official433 replay was executed during development of this wrapper; it was tested with invented files and pins. The published score 0.5075583081 is an archived result, not a result recomputed by this command.

[Yuqi's saved-ranking replay](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/65#issuecomment-7680247751) reproduced the frozen Official433 CSV byte-for-byte from saved inputs. This does not establish a fresh end-to-end run.

## 4. Recorded environments and full fresh inference (separate from replay)

See [experiment_settings.json](experiment_settings.json) for the recorded data hashes, complete CPU feature definitions/learner settings, Qwen3 model revision, decoder settings and fusion rules. [requirements-cpu.txt](requirements-cpu.txt) and [requirements-mlx.txt](requirements-mlx.txt) list the recorded primary package versions, not a fully locked transitive environment. Availability and installation on a new machine have not been independently verified. Do not mix the Windows CPU environment with the Apple Silicon MLX environment.

Example environment setup (use the corresponding supported interpreter/platform, and a private model cache):
```sh
python -m venv .venv
# macOS/Linux: source .venv/bin/activate
# Windows PowerShell: .venv/Scripts/Activate.ps1
python -m pip install -r reproduction/requirements-cpu.txt
# In a separate Apple Silicon macOS environment for the LLM:
python -m pip install -r reproduction/requirements-mlx.txt
```

The original LLM adapter expects the exact model snapshot under the default Hugging Face cache: `~/.cache/huggingface/hub/models--Qwen--Qwen3-4B-MLX-4bit/snapshots/52a5ab34fa604bc8af6d3ce0cac0cab10b7eb495`. With appropriate access, obtain that revision using Hugging Face snapshot_download before offline inference; verify all recorded model/tokenizer/source/runtime pins. The old adapter has this cache convention hard-coded. It is not a generic CUDA or Linux adapter.

For exact historical execution use the separately pinned Git checkouts and [full reproduction handoff](../docs/final-reproduction-handoff-2026-12-12.md), not a newly invented permit or edited historical path:
- CPU training and full50 inference: [temporal_ltr.py](../individual/xiayuqi/cpu_track_a/temporal_ltr.py), [executed protocol](../docs/final-temporal-cpu-executed-protocol-2026-12-08.json), and [archived official CPU runner](../docs/scoring-provenance/official433-20261211/source/prepare_and_evaluate.py). The archived runner includes an evaluator call and is not a general prediction-only CLI. It must not be executed directly from tracked docs.
- LLM: [Official433 adapter runbook](../individual/chenfengru/final_official433_production_v1/README.md). Historical adapter uses strict archive/profile/source/permit gates and fixed cohort; its actual executable commands are documented there. A fresh authorized generation requires a new scoped permit and fresh private output directory; do not reuse historical permits or bypass guards.
- Official evaluator: teacher-supplied FKN package with exact protocol, raw LF source files, and frozen predictions. Recorded command: `python -B /private/official-package/fkn_final_evaluate.py --data-dir /private/raw-data --predictions /private/predictions.csv`. This is a separate evaluation command, not part of the quickstart. Do not rerun for receipt checks or select configurations using official results.

## 5. Material checklist for the instructor

| Material | Status |
|---|---|
| Source, original commits, historical protocols, aggregate evidence | Integrated into main |
| Portable H1/H2/H3 rank assembly and synthetic example | Included here; invented-input tests pass |
| Original final predictions CSV | Privately delivered to Chen; instructor delivery separate |
| Four raw FAR-Trans CSVs and teacher FKN package/roster/evaluator | Instructor supplies or obtains authorized exact bytes |
| Original LightGBM Booster, CPU input inventory and Full50 | With Yuqi; controlled private handoff needed |
| Accepted native LLM Top10 ranking array and evidence | Owner-held private evidence; controlled instructor handoff needed |
| Exact MLX model snapshot, interpreter/package environment | Model/cache and version prerequisites; fresh environment unverified |
| Full cold-start raw-data to new native LLM predictions | Not yet a portable one-command workflow; no cold-start claim |

Do not publish actual rankings, feature matrices, truth, raw responses or private keys in Git. Provide authorized instructor-only material separately, with hashes. Preserve all original frozen source branches and use a new versioned interface for future portable raw-to-prediction execution. No new official scores or new native inference are authorized by this guide.

AI assistance: convenience-layer implementation, invented-input testing, documentation and source/hash reconciliation.
