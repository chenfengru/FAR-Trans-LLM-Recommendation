# Frozen-feature LLM reranking: implementation plan

Status: proposed, environment/model metadata inspected on 14 November 2026.
No packages installed, model weights downloaded, model loaded, or inference run.
Work starts from deterministic-control commit 80f81170376fb7e588baa2cac569b005a465eff7.
Initial scorer remains attributed to the student's earlier ChatGPT-assisted work.

## Fixed inputs and environment

- New branch: feature/chenfengru-hw2-llm-reranking. No commit/push until separate review.
- Baseline: outputs/hw2/chen_baseline_seed0_a.
- Control: outputs/hw2/chen_control_seed0_pr9.
- Shared manifest: outputs/hw2/chen_manifest_seed0_pr9/manifest.json.
- Protocol SHA-256: 50efd4aeb415ba6f0c66dd0793a7c2033cdc32a42b86b58eebbca3e81eaf3417.
- Manifest SHA-256: fa5649afdf938ebb3a68447cc7e9fe4027c11df3ee1c3fb9b41cca25b7901be6.
- Contexts SHA-256: dec2d41c4ff52072b4f548102c102f0aacc743466204ccdf627f58f90e75427d.
- Inspected parity: all 100 ordered pools / 5,000 feature rows validated.
- Hardware observed: Apple M4 Pro, Mac16,8, 24 GiB memory; arm64;
  macOS 26.6.2. About 13 GiB free disk at inspection.
- Baseline/evaluation interpreter: existing Python 3.10.11, PYTHONHASHSEED=0.
- Available inference interpreter: Python 3.12.12. MLX-LM absent.
- Ollama 0.33.3 is installed, with qwen3.5:9b and gpt-oss:20b available.
  This plan uses a separately pinned MLX snapshot and environment.

## Model and runtime recommendation

Use mlx-community/Qwen2.5-7B-Instruct-4bit at exact repository revision:

c26a38f6a37d0a51b4e9a1eb3026530fa35d9fed

model.safetensors: 4,284,346,255 bytes.
Expected SHA-256:
86110f368236b53cf4c2336f991a85703b17bcc60bb75f292b4002ec0219f071

The pinned model card identifies an MLX conversion of Qwen/Qwen2.5-7B-Instruct,
made with mlx-lm 0.18.1, Apache-2.0. Config: 4-bit, group size 64; native
max_position_embeddings 32768. Do not confuse conversion-tool version with
the proposed inference runtime below. No exact original upstream revision is
asserted by this conversion metadata; pin the complete conversion snapshot.

This is a practical memory estimate, not a measured performance claim:
4-bit weights around 4 GiB should leave room in 24 GiB for a short context,
KV cache and runtime. Measure peak memory and latency before the full run.
Disk headroom is limited: use a single local snapshot, avoid redundant model
copies, and check free space before download. Do not delete existing models.

Proposed isolated runtime:

- Python 3.12.12, dedicated ignored .venv-llm (already matched by venv ignore?
  check and add an explicit ignore before creating if necessary).
- mlx-lm==0.32.2; mlx==0.32.4; matching mlx-metal==0.32.4 on macOS.
- Resolve all transitive dependencies into a version/hash lock before inference.
  Dependency resolution/install compatibility has NOT been tested yet.
- Download with snapshot_download(repo_id=..., revision=<exact SHA>), then load
  the local snapshot only. Verify every file hash, especially the weights,
  tokenizer, config and chat template. Disable network for actual generation
  with local-files-only loading/offline environment settings. No remote-code trust.
- Record exact lock, wheel hashes, Python/OS/hardware, source hashes and model
  snapshot inventory. Preserve the baseline Python environment unchanged.
- Temperature 0 (greedy), MLX random seed 0, Python hash seed 0, max_new_tokens
  512, batch size 1, no adapters, no quantized KV cache, no sampling filters
  or repetition penalty, fresh per-user KV cache. Set these explicitly using
  the pinned runtime API; do not rely on mutable defaults.
- Reject input that would exceed an 8192-token working budget, including
  completion allowance; never truncate or drop any of the 50 candidates.
  Observed feature prompts are 2064–2533 characters; actual token counts remain
  to be measured with the pinned tokenizer.
- One model load, serial users, synchronize Metal work for timing, separate
  load, generation, parsing and whole-run timings. Greedy output is not a
  guarantee of bitwise reproducibility across hardware/library versions.

Sources:
- https://huggingface.co/mlx-community/Qwen2.5-7B-Instruct-4bit/tree/c26a38f6a37d0a51b4e9a1eb3026530fa35d9fed
- https://huggingface.co/Qwen/Qwen2.5-7B-Instruct
- https://pypi.org/project/mlx-lm/0.32.2/
- https://github.com/ml-explore/mlx-lm

## Frozen zero-shot prompt and input isolation

Yuqi's PR #9 remains open/draft at 71c4a59b371293918a2119f50231166eb7bf5ebc.
Consume the existing local feature_prompt.py snapshot; do not modify her source,
claim its authorship, silently merge it, or relabel proposed policy as agreed.
Its SHA-256 is pinned by prepare_local_manifest.py.

Use build_feature_prompt(candidate_ids, feature_rows) unchanged: static feature
definitions plus 50 positional arrays containing candidate_id, prior_asset_buys,
category_affinity and normalized_popularity. Preserve raw counts, numerical
values and original candidate order; do not include the deterministic score.
Render using the pinned tokenizer's chat template and add_generation_prompt.
Save/hash the final template and rendered prompt locally.

No customer ID, profile, asset name, history text, evaluation truth, saved
per-user scores or extra metadata enters the prompt. User/protocol identifiers
are routing metadata outside the prompt. No demonstrations, fine-tuning or
external retrieval. The inference process accepts only the manifest/protocol,
model and configuration paths; it does not read transactions or per_user.csv.
Evaluation runs in a separate process after responses/config are frozen.

Freeze prompt/config/source hashes BEFORE generating the real cohort.
Synthetic parser tests are explicitly synthetic. A neutral non-cohort smoke
prompt may check model loading; it is not a measured recommendation.
Do not test alternative prompts/models against the known evaluation labels,
select favorable generations, or regenerate failures with improved instructions.

## Strict validation and failure handling

One actual generation attempt per user. Decode completion tokens only.
Require the complete output to parse as a JSON list containing exactly ten
unique strings, each in that user's frozen 50 candidates. Reject surrounding
commentary/fences, wrong types, duplicates, missing/extra IDs and truncation.
No silent repair, ID coercion, reordering or candidate insertion.

For invalid generation, generation exception, or 120-second per-user timeout,
log a failed LLM attempt and explicitly use that user's frozen deterministic
Top-10 as fallback. Validate the fallback against the same pool. If the runtime
cannot be recovered after a worker crash/OOM, stop the run as incomplete rather
than fabricating calls for the remaining users. Resume only with the exact same
run contract; never overwrite earlier raw attempts.

This produces an LLM-with-deterministic-fallback method. Report that label and
all failures; do not describe fallback predictions as model reasoning. No repair
or retry is planned. The primary denominator remains 100, including failures
and empty truth. Valid-output-only quality is at most a secondary diagnostic.

Private local audit records: ordered user routing ID, attempt ID, raw completion,
prompt/model/config hashes, token counts, stop reason, elapsed times, error class,
parse validity, repaired=false, failed flag and fallback target. Keep all of this
ignored. Shared summaries contain aggregate counts and hashes only.
A fatal preflight error is not a per-user model failure.

## Proposed files and implementation order

1. hw2/inference/run_llm.py: hash-checked manifest loader, frozen prompt adapter,
   MLX worker lifecycle, generation and private resumable journaling.
2. hw2/inference/output_validation.py: pure strict parser and response envelope.
3. hw2/inference/evaluate_llm.py: require complete 100-user coverage, create
   Starter responses/events, invoke unchanged Starter, verify protocol/pools.
4. hw2/evaluation/compare_control_llm.py: paired per-user analysis and independent
   aggregate checks. Reuse/adapt Yuqi's evaluator with explicit local paths.
5. hw2/tests/test_llm_*.py: synthetic schema/parser, hidden-context exclusion,
   input parity, log consistency, resume identity and evaluation contract tests.
6. docs/hw2-llm-run-plan.md plus inference dependency lock/config: frozen choices,
   source citations, commands, attribution and reporting policy.

Use new ignored output directories (e.g. outputs/hw2/chen_llm_qwen25_seed0).
Hash all existing frozen baseline/control files before/after; never overwrite.
Keep models, environments, prompts and logs ignored before creating them.
Synthetic fixtures cannot stand in for model inference.

## Actual 100-user run and evaluation acceptance

After implementation/environment preflight, generate once for each of the 100
manifest users in order; save every real attempt immediately. Validate all
envelopes: user_id, stage=ranker, original protocol_hash, ranked_ids.
Seal raw attempts, final responses and run contract before loading labels.

Evaluate via the unchanged Starter in the baseline Python 3.10.11 environment,
fresh process with PYTHONHASHSEED=0:

python3 third_party/teacher_far_trans/starter.py run --data-dir data
  --output-dir <fresh-evaluation-directory> --stage ranker
  --responses <sealed-responses.jsonl> --on-invalid error

The response adapter's deterministic fallbacks are already valid envelopes;
Starter must not silently substitute CBF. Assert zero Starter-level failures.
Create compatible evaluation-events.jsonl recording genuine LLM failures and
deterministic fallbacks, and measured evaluation-run.json. Do not claim that
zero Starter errors means zero model errors.

Require full protocol equality, ordered cohort equality, byte-identical baseline
contexts, every ordered top-50 pool and manifest hash/schema parity, ten unique
eligible candidates per final output, 100 response records and four unchanged
official baselines. Recompute nDCG independently from sealed rankings.

Compare each user's LLM-with-fallback nDCG minus frozen deterministic nDCG.
Report the all-100 mean delta, the nonempty-11 mean delta, wins/ties/losses,
both method means, failure/fallback counts and measured runtime scopes.
Retain empty-truth users; use labels only in this final evaluation.
Existing control references are 0.026481063267163697 (all) and
0.24073693879239724 (nonempty), not new LLM results.
Report all four official baselines alongside both custom conditions.

## Gates and limitations

This turn stops at inspection and a proposed plan. No model installation,
download, smoke generation or cohort inference is authorized by this plan alone.
The later implementation must pass a separate complete pre-push review; no
commit/push/merge before explicit authorization of that exact patch.
Real inference performance and runtime compatibility remain unmeasured.
The conversion card's base_model metadata is less specific than its prose;
retain the original metadata and pinned conversion instead of inventing provenance.
Feature-policy agreement and the student's independent verification remain
separate from AI-executed technical checks. Model training postdates the teaching
cutoff; strict temporal filtering applies to supplied FAR-Trans evidence and does
not establish a point-in-time historical model or profitability.
