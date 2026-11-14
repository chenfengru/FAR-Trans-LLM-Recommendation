# Phase 2A: full-cohort runner engineering, no real inference

Branch: feature/chenfengru-hw2-llm-reranking. Base/HEAD remains
80f81170376fb7e588baa2cac569b005a465eff7. No commit, push, merge or evaluation.
Phase 2A invokes only --check-only and synthetic unit tests. It does not load
the MLX model, generate cohort responses or calculate nDCG. Tokenizer-only
rendering of all frozen inputs is an input audit, not model inference.

## Frozen method

The successful Phase 1B format-only-v1 instructions are unchanged. The exact
static feature/output template is hw2/inference/feature_prompt_template.txt;
__ROWS_JSON__ is replaced with Yuqi's original canonical positional row block.
The original four columns, feature definitions, candidate order and numerical
values are unchanged. No deterministic scoring formula or extra ranking signals
are included. The exact Qwen Jinja template is qwen_chat_template.jinja.

Feature/output template SHA-256:
3fa4dce1754589a8405210997ce8cf84329822b1bed7f3c700bf1dbb3b6fa129.
Clarification SHA-256:
d30ac596b935e2eef7136853b1c20d5cf6d6b042bc60325ca0d57edc12310e81.
Chat-template SHA-256:
cd8e9439f0570856fd70470bf8889ebd8b5d1107207f67a5efb46e342330527f.

frozen_phase1b.json records all model/tokenizer/config file hashes, exact installed
package versions (including MLX-LM 0.32.2, MLX/Metal 0.32.4), Python 3.12.12,
Phase 1B provenance, the dependency-lock hash, source pins and three successful
smoke prompt hashes. Model: mlx-community/Qwen2.5-7B-Instruct-4bit revision
c26a38f6a37d0a51b4e9a1eb3026530fa35d9fed. No new packages or weights were fetched.
Generation remains greedy seed 0, max 512 generated tokens, prefill step 2048,
batch one, no draft model/logits processing, fresh unquantized KV cache.

Manifest SHA-256:
fa5649afdf938ebb3a68447cc7e9fe4027c11df3ee1c3fb9b41cca25b7901be6.
Protocol SHA-256:
50efd4aeb415ba6f0c66dd0793a7c2033cdc32a42b86b58eebbca3e81eaf3417.
Contexts SHA-256:
dec2d41c4ff52072b4f548102c102f0aacc743466204ccdf627f58f90e75427d.

## Input preflight

The runner validates full source/snapshot/dependency pins, protocol seal and
teaching settings, all 100 users in protocol order, 100 exact ordered top-50
pools, all 5,000 strict feature rows and original prompt serialization. The
first three rendered prompts must match Phase 1B's actual successful prompt
hashes. Contexts are read only to audit ordered candidate IDs; names/profiles
are not passed to prompts or the model worker.

Fallback IDs are loaded ONLY from the hash-pinned existing custom rows in
outputs/hw2/chen_control_seed0_pr9/predictions.csv. Rank sequence, user order,
1000 rows and ten unique in-pool IDs are validated. They are not recomputed,
selected from future relevance, or taken from the Starter's CBF fallback.
Reading this historical prediction artifact is needed for the approved fallback;
per_user.csv, metrics.json, transactions.csv and evaluation examples are blocked.
Any other predictions.csv is also blocked in the parent process. The worker
blocks all prediction/evaluation artifacts and receives only already rendered
token IDs, an opaque attempt identity and a private spool path. An unowned nonempty run directory is rejected before
creating a new run contract.

## One-attempt state machine and fallback

cohort_journal.py implements immutable hash-linked started/sealed/completed event
files, an exclusive process lock, atomic no-clobber publication, file and
directory fsync, and deterministic ordered response export. Run identity binds
the input/prompt/config/source/runtime hashes and every user's candidate/feature/
token/fallback bundle. A changed contract, parser, code, package set or order
aborts resume rather than mixing experiments.

A durable reservation precedes sending a request. Exactly one generation is
permitted for a reserved user. The parent uses one persistent spawned worker
and one model load per invocation; that worker creates a fresh KV cache and
resets seed 0 for each user. Raw continuation fragments/token IDs are fsynced
privately during streaming; final sealed records retain raw responses, token
statistics, latency, termination, llm_valid, failed, repaired=false and fallback.

A success requires EOS termination plus one complete JSON array containing ten
unique supplied strings. Fences, explanations, duplicates, missing/out-of-pool
IDs, wrong types, incomplete JSON and truncation are failures. No repair occurs.
Invalid/missing rankings use that user's already frozen deterministic Top-10.
Fallback responses are never marked valid LLM outputs. The final Starter
responses have only user_id, stage=ranker, protocol_hash and ranked_ids; the
separate evaluation-events file records adapter failures and fallback reasons.

An external parent watchdog enforces the 120-second per-user deadline, including
worker generation and raw-fragment persistence. On timeout the producer is terminated before the partial spool is sealed.
On timeout/process loss/runtime exception it preserves available fragments, observed tokens and timing evidence,
seals that user's failed fallback, and aborts. Remaining users are unattempted,
not fabricated failures. Startup has a separate 180-second deadline before any
reservation. Worker load metadata is saved privately for successful startups.

On explicit resume, sealed successes AND sealed failures are never regenerated.
A reserved but unsealed outcome is conservatively sealed as
interrupted_completion_unknown_no_retry and uses the frozen fallback. This may
include a crash after reservation but before actual generation; do not claim a
model call definitely occurred. Unknown counts remain unknown. A complete but
unsealed spool is also conservatively treated as uncertain, not silently salvaged.
Malformed partial-spool tails remain untouched, and already parsed fragments
are retained separately. Corrupt sealed journal records or gaps cause an abort.

Before final responses are published, every frozen user must have exactly one
sealed outcome in order. Final output is atomically published without overwriting
prior responses. Restart after completion validates and reuses identical output.
No Stage-2A response file for the real cohort has been produced.

## Tests and unchanged Starter interface

Synthetic tests cover success, wrong types, duplicate/out-of-pool IDs, missing
ranking, incomplete JSON, truncation, exact frozen fallback, interruption before
or during generation, sealed success/failure resume without regeneration,
changed identity/config/protocol/prompt/candidate order, journal corruption/gaps,
partial tails, concurrent runners, no-clobber output, hard watchdog timeout,
worker crash and one fake worker serving multiple invented users. A separate
fixture accounts for exactly 100 INVENTED users; it is not cohort inference.
Input fixtures independently exercise 100 users / 5,000 invented feature rows.

Exact four-field response envelopes are tested using the unchanged instructor
Starter.read_responses and validate_ranking functions. No Starter run/load_data,
truth construction, metric function or model inference is invoked by those tests.

Actual test commands and results are included in the local review package.
At the latest development checkpoint: 72 HW2 tests passed (1.683 s), including
33 new Phase-2A tests before final unowned-directory/producer-stop hardening; the final package rerun is authoritative. No instructor
metric tests were needed: compatibility was checked with its parsing/validation
seam only. Future evaluation is a separate stage after sealed response review.

## Commands: check now, execute only after Phase 2B approval

The preflight command was executed during engineering; it makes zero generation
calls and does not create a real run journal. The final package records its
exact run identity and exit code.

```sh
PYTHONHASHSEED=0 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 .local/llm-venv/bin/python hw2/inference/cohort_runner.py --check-only --baseline outputs/hw2/chen_baseline_seed0_a --manifest outputs/hw2/chen_manifest_seed0_pr9/manifest.json --control outputs/hw2/chen_control_seed0_pr9 --model .local/models/qwen25-7b-instruct-4bit/c26a38f6a37d0a51b4e9a1eb3026530fa35d9fed --prompt-source outputs/hw2/pr9-source-71c4a59/feature_prompt.py
```

Future full inference command, NOT executed in Phase 2A:

```sh
PYTHONHASHSEED=0 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 .local/llm-venv/bin/python hw2/inference/cohort_runner.py --execute-full-cohort --baseline outputs/hw2/chen_baseline_seed0_a --manifest outputs/hw2/chen_manifest_seed0_pr9/manifest.json --control outputs/hw2/chen_control_seed0_pr9 --model .local/models/qwen25-7b-instruct-4bit/c26a38f6a37d0a51b4e9a1eb3026530fa35d9fed --prompt-source outputs/hw2/pr9-source-71c4a59/feature_prompt.py --run-dir outputs/hw2/chen_llm_full_phase2b
```

Resume uses the EXACT same command, inputs, environment and source files. A
fresh invocation reloads the model once for still-unattempted users; the journal
prevents repeated generation of any reserved/sealed prior user. After all users
are sealed, the same command validates/exports without loading the model.
Require at least 5 GiB free disk before execution. No automatic retries, tuning
or execution follow a passing preflight. No evaluation command is run here.

## Privacy, provenance and limits

All run identities, user IDs, rendered prompts, token IDs, raw responses,
spools, response JSONL and worker telemetry stay under ignored outputs with
private file modes. The review package contains source/tests/static templates,
public model metadata, aggregate preflight evidence and synthetic test output,
not real prompts/responses/prediction CSV or credentials. Existing deterministic
sources, frozen outputs, earlier smoke artifacts and Starter are preserved.

This reuses Yuqi's pinned local feature-only interface; her source remains a
separate ignored PR #9 dependency with attribution. Its proposed feature-policy
status is not silently converted to team agreement. The original scorer remains
attributed to the student's earlier ChatGPT-assisted implementation. Phase-2A
code is new Codex-assisted work, validated synthetically only.

Runtime model behavior of the new persistent worker has NOT been exercised:
only the prior Phase-1B runner performed the three real smoke calls. Thus unit
success/preflight cannot establish a full-run success rate or runtime. The
watchdog/IPC tests use fake worker processes, never MLX. Deadline logging and
per-token fsync add operational overhead, not new ranking inputs. Hash-linked
records detect accidental modifications but are not signed third-party proof
against an attacker able to rewrite the entire directory. No repair of a corrupt
sealed ledger is automatic. Interrupted reservations conservatively count as
adapter failures/fallbacks with uncertain model completion.

The runner does not yet evaluate responses or compute paired quality metrics.
That must be separately authorized after genuine inference and response sealing.
No results, model inference, personal verification or Git history are fabricated.
Stop for ChatGPT review before Phase 2B; do not commit, push or merge.
