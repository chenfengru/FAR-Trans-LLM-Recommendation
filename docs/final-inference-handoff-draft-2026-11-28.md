# Final inference handoff — proposal for Chen's confirmation

> **1 December 2026 — input-stage closeout:** recipient real-input validation and 500/500 mapping acceptance are now reported ([input](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/36#issuecomment-7309092510), [mapping](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/37#issuecomment-7310203339)). [Policy confirmation](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/37#issuecomment-7316864768) fixes `final_qwen3_feature_only`, EOS required, invalid/incomplete returned→original-ISIN Control, operational error→unserved/stop, single attempt/no extraction/repair/retry. Original inputs remain immutable; model mappings stay separate. Earlier pending statements are dated history. **#36 acceptance/merge covers input preparation/validation and evidence only—not predictions, live/batch correctness, scoring or completed Final outputs.** Owner execution permission is separately recorded in [7317535329](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/37#issuecomment-7317535329); no repeat permission prompt is needed, and permission is not independent source/test acceptance. #37 remains Draft and separately reviewable.

> **1 December 2026 — dated delivery/interface status:** the actual immutable input bundle is now available through the explicitly authorized [private Release](https://github.com/chenfengru/FAR-Trans-April300-Independent-Verification/releases/tag/final-2026-inputs-original-assets-20261130-v1). ZIP SHA-256 `9a6c039ed0bcbf57feea5d0b07868c8df24e8e8aa296b8e8277d6f274def445d`; original inventory `d55e7efd0901b93b3853eacbd46dfc8b7e70ebdc54fd02f4fdd131cc094a755d`. Sender download/byte verification and input-only validation passed. Chen's 8/8 at `7f953e4` tests code only; **recipient actual 500-user bundle validation remains pending**, with exact revision/environment/results requested. Earlier "not uploaded" statements below are dated history, superseded only for this authorized private transfer.
>
> Accept keeping original bytes unchanged and a separate model-facing positional `C01`…`C50` view with sealed forward/inverse and ordered mapping hashes, one inverse projection of accepted outputs and untouched original-ISIN Control fallback. No original bundle change, actual alias generation or official inference occurs here. Propose **`final_qwen3_feature_only` for Chen's confirmation**; exact adapter/hash schema is separately reviewable. EOS, operational-error, recovery and serving policies remain pending—not silently adopted from the prototype.

> **30 November official-input preparation delivery:** [preparation/validation code and summary](final-official-input-preparation-2026-11-30.md) are ready for review from a separate current-main branch. Previously validated **500 users, 25,000 three-feature rows, 500 new full Control orders**; official CPU-baseline user/ordered CBF Top50/context bytes preserved. Bundle is outcome-free, original-asset schema; **aliases remain `pending_not_assigned`**. Inventory SHA-256: `d55e7efd0901b93b3853eacbd46dfc8b7e70ebdc54fd02f4fdd131cc094a755d`. Only code, invented tests and shareable summary are published; private records/output files are not uploaded. Reused 8/8 adapter test evidence; no code change beyond dependency checkout line endings, no rerun.
>
> A newer three-feature synthetic bridge is reported in #34 (preparation-reviewed head `065b7eb3d8e5d13480b2db5d7d14588142bfdc38`), superseding the dated two-feature-only observation below. It still validates invented fixtures and is **not** the real-input reader. Do not bypass synthetic-only validation. Confirm alias/method label, explicit real-input adapter, policies/runtime evidence, private channel and input-acceptance/result-delivery times before any later transfer/execution. The private bundle will be transferred separately only after a channel is agreed; no inference or scoring is authorized by this delivery.

**Updated 29 November 2026. Draft interface; no candidate policy, model, final method or inference execution agreed.** [PR #33](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/33) records Yuqi's candidate/feature/interface preparation and independent verification, Chen's deployment/inference responsibility and joint design/final selection. PR #32 scientific extensions remain pending.

This shareable version contains interface descriptions and links to executable **invented** examples. No real user/asset records, predictions, labels, model responses or private files are attached. Delivery initially uses the generator/tests only; no ignored bundle is uploaded before a private channel is agreed.

## Executable fixture delivery and latest reply

The [three-feature Top50 generator, validator, tests and README](../individual/xiayuqi/final_integration/README.md) are ready for review. They retain reviewed `prior_asset_buys`, `category_affinity`, `normalized_popularity` arithmetic/precision; check strict cutoff, mapping round-trips and deterministic Control; and cover valid/malformed/duplicate/out-of-pool/operational cases. Five invented users × 50 candidates yield 250 aligned rows. Candidate rotations and cyclic aliases are fixture examples, not a Final policy choice.

Reused evidence: **13/13 synthetic tests PASS**, generator/pinned validator PASS. All 10 source files in that evidence match this publication's bytes exactly, so no additional execution was needed. The generated bundle remains local. The recipient can generate/validate a fresh local example using the README commands and its own printed inventory hash; do not assume our ignored bundle exists on their machine.

Reviewed [Chen's PR #35 reply](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/35#issuecomment-7255221222), updated `2026-11-29T11:35:58Z`; pre-fixture PR #35 head `6806df6c58ed96130516f63bcc7cf7f5f28d9d37`. PR #34 was inspected and delivery-rechecked at **`159bffa8304ae572b915ee65bde44ba763a1d155`**, base `8658e30e887c25e2a33ad3a989cf468988de4f0b`; its latest startup/cutoff/source-hash fixes explicitly require retesting. The earlier `656aca2` smoke is not current-head acceptance evidence.

**Not directly compatible with #34:** its current Request has only `candidate_id,as_of,affinity,popularity`, a 15-item toy sample, explicit fallback permutation and no asset/alias mapping. This fixture has exactly 50 rows, all three reviewed features, historical lineage, full deterministic Control order and a verifiable original/alias bijection. Do not silently drop prior buys or rename affinity without confirming semantics. A three-feature adapter and method/original-ISIN serialization require joint confirmation; Chen's code is not modified by this PR.

The fixture's invalid-returned cases demonstrate an explicit Control fallback, but operational failures stay **unserved**, with Control only available. It does not independently choose EOS, native completion, recovery or final failure policy. Chen's proposed Qwen3-4B/MLX/M4 Pro/greedy/non-thinking route remains a proposal, not a model selection here.

**Deadline status:** Chen reports extension to **15 December 2026**, pending written instructor/course source and **exact deadline time/time zone and scope**. The package still states 1 December, 18:00 MSK. Do not infer that its old time carries over; request the announcement before treating the extended date/time as confirmed.

## Official fixed rules and reused evidence

**Official:** exact 500 users, 785 eligible assets, strictly pre-2021-09-01 inputs, 60-day `[2021-09-01,2021-10-31)` target window, repeats allowed. Final CSV is one method, `method,user_id,rank,ISIN`, 5,000 rows with ten distinct eligible ISIN strings/user. Primary nDCG retains all users, empty truth zero. Reranking-only comparisons match candidates and initial order. A 50-candidate pool, particular model/parser or fallback is not universally mandated.

**Completed:** all four CPU baseline metrics and population fields exactly match both full-precision reference files; all official evaluator checks passed. Reuse the [baseline report](final-cpu-baseline-reproduction-2026-11-28.md), not a rerun. The [checklist](final-package-compatibility-checklist-2026-11-28.md) records verified data/protocol/users hashes. These results neither select a final method nor authorize inference.

## A. Supplied Ranker — existing behaviour

Sources: supplied `far_trans_llm_baselines/{ranker,data_adapter,runtime}.py`. The package is not modified or added by this PR.

| Area | Existing behaviour |
| --- | --- |
| Inputs/candidate order | Dataset/users through supplied adapter; instructor CBF Top50 by default, at least ten accepted. Optional shuffle changes presentation only; original candidate order remains the fallback/control order. Explicit Final users/cutoff/horizon replace June/100-user/30-day defaults. |
| Information | Original ISINs, as-of asset metadata/profile, retained Buy counts, last 15 chronological Buy events by default and most recent Buy. Same-day ties by ISIN. This is richer information than the team numerical-feature prompt. |
| Configuration | Model argument required; revision or local inventory must be recorded. Transformers/PyTorch, local files by default, greedy/thinking disabled, CPU float32 or CUDA bfloat16, 8192 total-token ceiling and 512 requested output tokens. The package example model is not mandatory or selected here. |
| Parsing/repair/retry | Whole JSON parse after outer whitespace; on syntax failure, fenced or first-bracket/last-bracket extraction; then ten unique candidate strings. Extraction sets `parse_repaired`. Valid JSON with wrong shape is rejected without extraction. No generation retry in the loop. |
| Failure/fallback | Default `error` aborts; explicit `fallback` uses original candidate first ten, not prompt shuffle order or deterministic Control. Native `raw_invalid_count` is post-extraction failures/handled errors, not strict raw-JSON invalidity. |
| Outputs | Native run manifest, generation/cache log, append-only response history, completed-pass response log, multi-method predictions, metrics and per-user results. Keep native artifacts private and immutable; later extract one selected method for a submission-shaped file. |

**Boundary/pending decision:** stock `data_adapter.load` constructs truth even for `--prepare-only`; stock saving scores it. Choose, under separately confirmed scope, either the stock comparator route or a reviewed historical-only external adapter that calls unchanged Ranker functions and demonstrates candidate/prompt/policy fidelity. No adapter implementation or execution is approved by this document.

## B. Team feature-only path — existing behaviour and gaps

Reviewed working-tree `hw2/inference/{cohort_runner,cohort_worker,cohort_journal,output_validation}.py` and `frozen_phase1b.json`; retrieved `hw3/inference/paired_runner.py`, `attempt_journal.py` and `hw3/id_swap/prompt_adapter.py` at `8658e30e887c25e2a33ad3a989cf468988de4f0b`.

| Area | Existing behaviour |
| --- | --- |
| Inputs/order | HW2 pinned protocol/contexts, manifest, prompt source and Control predictions; exactly 50 unchanged ordered candidates. HW3 pinned inputs/settings-preimage/provenance with paired A0/A1 aliases; numerical rows/candidate positions unchanged. |
| Information | Only identifiers and `prior_asset_buys`, `category_affinity`, `normalized_popularity`, plus static instructions. Counts uncapped, ratios quantized once to six decimals. Routing user/protocol/fallback do not enter the prompt. |
| Configuration | Historical local MLX Qwen2.5-7B-Instruct-4bit revision `c26a38f6a37d0a51b4e9a1eb3026530fa35d9fed`, pinned inventory/template/runtime, greedy seed 0, 512 output tokens/8192 total budget, no candidate truncation and fresh per-attempt prompt cache. This is not a Final CUDA/model selection. |
| Parsing/repair/retry | Strict whole-value JSON array of ten distinct presented strings; no output extraction/repair. Static clarification is prompt text, not a retry. One durable reservation/user (HW2) or user/arm (HW3); uncertain completion sealed failed, not redrawn. Failure can stop further dispatch until explicit resume. |
| Completion/fallback | HW2 additionally requires native stop and EOS; complete JSON at token limit falls back. HW3 permits complete strictly valid truncated JSON; explicit operational errors always fall back. Both use original-asset deterministic Control Top10; inverse-map only valid alias results, never fallback. |
| Outputs | Native run/bundle seals, raw spool, journal/events and worker sessions. HW2 final `responses.jsonl` contains ranked IDs, **not raw responses**. HW3 has separate native and normalized attempt exports. Prediction CSV conversion is a distinct step. |

**Recommendation:** reuse serialization, parsing and journaling through a versioned Final adapter; preserve historical contracts and avoid adding paired arms merely to satisfy old schemas. HW2 is June/100-user/Mac-bound; HW3 is paired/runtime-bound. Neither is a drop-in single-method Final GPU runner. **Pending:** backend/model, IDs/aliases, completion policy, parser/repair/retry and fallback for the proposed Final path.

## Minimal proposed handoff

Use separately confirmed private storage, with fresh ignored/untracked destinations. Native formats are preferred; add small sidecars only for missing evidence. Names below describe interfaces, not files included in this PR.

### Yuqi → Chen

- Official protocol/users byte pins and separately sealed eligible universe; four verified raw data hashes. Never substitute a starter semantic protocol hash for an official file hash.
- Existing manifest layout: user routing ID, ordered candidate IDs, aligned three-feature rows; preserve arithmetic, order and quantization. For the supplied comparator, add historical prompt inputs/events or sealed prepared prompt text with provenance. Baseline contexts alone lack chronological event dates.
- Declared matched control/fallback lists in original asset space: candidate-first-ten and deterministic Control are distinct. No June/April ranking substitution. If aliases are confirmed, include a sealed bijection.
- `provenance.json`/native protocol and `SHA256SUMS`: source revision plus dirty patch/source hashes, preparation command/environment, candidate/count/order/ties, feature/template/ID policy, ordered user/candidate/feature digests and actual file inventory. Communicate inventory checksum independently. Send no outcome-bearing metrics or label/per-user evaluation files to inference.

Preserve existing hash recipes; for genuinely new JSON only, jointly agree UTF-8/no BOM, sorted keys, compact separators, finite values and one LF. Receiver verifies bytes and ordered payloads; never recompute/round features. Existing 50-row loaders remain 50-row contracts, not a candidate choice made here.

### Chen → Yuqi

- Single-method prediction interface: official header, complete 500-user coverage, ten ranks/distinct eligible original ISINs per user, and frozen-pool membership for reranking. Bind to inputs/configuration.
- Unmodified native artifacts for each path and explicit source-to-normalized projection if needed. Preserve all attempts/partials; distinguish append-only history from completed-pass records. Do not treat HW2 ranked-ID responses as raw-text evidence.
- Actual run manifest/configuration: input/source pins, command/Python/packages, resolved model/tokenizer revision or inventory, system/chat-template/rendered-input pins, GPU/backend/driver, precision/quantization, budgets/decoding/seeds/batching/cache, parser/repair/retry/completion/fallback policy. Distinguish requested settings from observations.
- Attempt/evaluation-event interface: user/method/attempt identity, raw text reference/hash or explicit absence, native status/error/finish/EOS where observed, strict raw validity, parser acceptance/repair, retry/selection record, fallback reason/source and final original-asset ranking. Partial runs stay partial; no best-attempt selection based on official scores.
- Timing/accounting: UTC boundaries and monotonic end-to-end duration; preparation/load/tokenization/generation/validation/output components where measured, cache-hit/miss handling, hardware and separate training/evaluation. Report call/user denominators and potentially overlapping unavailable/invalid/repaired/retried/operational-error/fallback counts. Inventory returned artifacts and deliver its checksum separately.

**Evidence limitation:** supplied runtime records tokens and CUDA-synchronized generation time, but not native finish/EOS, rendered-chat digest, full GPU/driver inventory, load/end-to-end timers. Missing fields remain null/not recorded; a complete array does not prove EOS. Cached generation seconds are prior cost, not current lookup latency. Add non-behaviour-changing sidecars if agreed; do not edit the package or invent evidence. Historical MLX receipts do not prove Final GPU execution.

**Later independent acceptance:** verify byte/source/configuration bindings, exact ordered payloads, coverage/ranks/eligibility, raw parser outcome, repair/retry/fallback consistency and timing/accounting. No new label access or scoring is requested here. Existing baseline evidence is reused.

## Invented examples and private delivery

Use `make_fixture()` and `test_fixture.py` in the linked module for executable invented input/output cases; these include fabricated parser/error strings, not real model outputs. No generated JSON/CSV bundle is included in Git. A real input record and native return mapping remain subject to schema/Control/policy review, a private channel and separately permitted data/execution scope.

## Chen's confirmation requested

1. **Candidate/information scope:** generator/count/order, information in each path, matched control and original-ID/alias policy. Same pool alone does not establish same-information comparison.
2. **Configuration/policy:** comparator route/fidelity, model/backend/revisions, Final adapter and team completion/parser/repair/retry/fallback behaviour; distinguish historical HW2/HW3 completion rules.
3. **Evidence, retesting and schedule:** agree native formats/sidecars, private storage and timing/cache boundaries; adapt the interface and rerun latest-head offline tests plus one small permitted synthetic MLX check, returning revision/environment and receipts. Provide explicit **interface acceptance** and **complete results/evidence delivery** date/time/time zone, leaving independent-validation time. Supply the **written extension announcement and exact deadline time/time zone**, rather than assuming the old package clock time.

This Draft PR requests **interface agreement**, not experiment execution, scientific-extension approval or final-method selection. No pending configuration is selected on Chen's behalf.
