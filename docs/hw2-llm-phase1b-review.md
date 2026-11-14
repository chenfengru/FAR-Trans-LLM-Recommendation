# Phase 1B: output-format diagnosis and limited recovery

Completed on feature/chenfengru-hw2-llm-reranking, with HEAD unchanged at
80f81170376fb7e588baa2cac569b005a465eff7. No commit, push, merge or full-cohort run.
No real evaluation labels, nDCG or recommendation-quality calculations were used.
All examples below are structural descriptions; no real customer/candidate IDs
or raw private responses are copied into this document.

## Read-only diagnosis of the preserved Phase 1A outputs

| Original user ordinal | Begins with JSON | Explanations/reasoning | Enumeration evidence | Complete JSON array inside response | Repetition | Actual stop / final structure |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | No | Prose, self-proposed scoring formula, calculations, Markdown fence | 8 numbered calculation items started; no completed 50-item enumeration | Yes: 10 unique allowed IDs inside a code fence | Repeated calculation pattern, no exactly repeated nonempty lines | 512-token limit; inner array complete, trailing explanation unfinished |
| 2 | No | Prose and self-proposed arithmetic | Says each candidate; 10 numbered items before cutoff, not 50 completed | No | Repeated calculation pattern, no exactly repeated nonempty lines | 512-token limit; JSON array never started |
| 3 | No | Prose, self-proposed weights/formula, calculations, Markdown fence | Says each candidate; 5 numbered items started, not 50 completed | Yes: 10 unique strings, but 1 outside its supplied pool | Repeated calculation pattern, no exactly repeated nonempty lines | 512-token limit; inner array complete, trailing explanation unfinished |

Sanitized structural examples: prose -> fenced array -> calculations -> cutoff;
or prose -> numbered calculations -> cutoff. There is no evidence that any
response completed an enumeration of all 50 candidates, nor of an exact-line
repetition loop. Two invite per-candidate calculation but are cut off early.

Supported diagnosis: the model did not follow the requested response format. It
spent the completion budget on explanations/calculations and, in one embedded
array, introduced an out-of-pool ID. The strict parser correctly rejected whole
responses containing prose/fences or lacking an array. It was not a JSON-parser
bug, and loosening fence extraction alone would not fix all three. A complete
inner array must not be confused with a valid whole-response JSON result. No
Phase 1A response was retroactively repaired or reclassified as successful.

## Actual generation pipeline audit

- Model AND tokenizer/config files came from the existing pinned conversion
  mlx-community/Qwen2.5-7B-Instruct-4bit revision
  c26a38f6a37d0a51b4e9a1eb3026530fa35d9fed. All ten snapshot file hashes were
  checked, including weights SHA-256
  86110f368236b53cf4c2336f991a85703b17bcc60bb75f292b4002ec0219f071.
- Saved chat template equals tokenizer_config.json exactly; SHA-256
  cd8e9439f0570856fd70470bf8889ebd8b5d1107207f67a5efb46e342330527f.
- Regenerating each original input with add_generation_prompt=True reproduced
  its saved rendered prompt exactly. Each has one user payload, three message
  starts (system/user/assistant), two completed input turns and one assistant
  generation suffix. No accidental double templating was found.
- Rendered input is encoded once with add_special_tokens=False, then passed as
  token IDs to stream_generate. Its token-list path does not reapply a template.
- Decoding the stored generated token IDs independently reproduced every
  original raw completion. The parser sees continuation only, not the prompt.
  New synthetic and real attempts also pass continuation-only decode checks.
- Installed mlx-lm 0.32.2 make_sampler(temp=0.0) returns greedy_sampler; the new
  adapter checks that function identity. There is no stochastic sampling,
  repetition penalty, grammar constraint, logits processor or draft model.
- Qwen end-of-turn is <|im_end|>, ID 151645, present in the tokenizer's effective
  EOS set. MLX breaks on an EOS token and reports stop. New valid attempts
  actually terminate with this EOS; no custom string-stop workaround was added.
- A fresh make_prompt_cache(model) is created for every attempt. No prefix/KV
  reuse across users; KV quantization disabled. Weights alone are reused.
- Installed generate.py passes max_tokens to generate_step and counts GENERATED
  tokens. It is not an input-plus-output limit. Original 512-token completions
  were genuine length stops, not an EOS handling error.

## Predeclared synthetic format experiment

Two genuine model calls on the same 50 invented IDs and invented numeric rows,
with the same model/runtime/cache/greedy settings. The synthetic rows follow
Yuqi's four-column schema and candidate order. No real feature rows or labels
selected the clarification.

1. Original feature-only prompt: 1,067 input tokens; 512 output tokens; length
   stop; invalid whole-response format; 12.380835 seconds.
2. Original payload plus one static output-format suffix: 1,120 input tokens;
   71 generated tokens (70 non-EOS); EOS stop; valid ten-ID JSON array;
   3.998348 seconds.

No further prompt variants or decoding parameter searches were performed.
The original feature definitions, ordered positional arrays and values remain
byte-identical prefixes. No deterministic scoring formula or weights were added.
No output extraction, repair or grammar-constrained decoding was introduced.

Exact appended clarification, revision format-only-v1:

> Output format requirement: Respond with exactly one JSON array of ten distinct supplied candidate_id strings. Do not include explanations, reasoning, calculations, scores, headings, Markdown, or code fences. Begin your response with [ and end it with ]. After the array, stop.

This is a format clarification, but it IS a new prompt version and can change
rankings. Do not claim the LLM method is behaviorally identical to Phase 1A.
The information policy remains unchanged: zero-shot, same 50 candidates, same
three feature values, no extra user/profile/name/future information. The suffix
adds 53 input tokens per real prompt with this tokenizer.

## Freeze and limited real rerun

The clarified version passed the synthetic gate before real inference. The real
adapter refused to run unless clarification, adapter and format-module hashes
matched the successful synthetic contract. Independent post-run checks also
matched settings, full model inventory, template and installed package versions.

- Clarification SHA-256: d30ac596b935e2eef7136853b1c20d5cf6d6b042bc60325ca0d57edc12310e81.
- Phase 1B adapter SHA-256: 193548b0a675dc5bf71b2004cfa5cb5467550a5b77ed107e8b0b746da5bbedd9.
- Format module SHA-256: 03c1137cb712e54b74fd918904237f57755233a3c9d7abd2f2662aad10f02724.
- Real frozen contract SHA-256: 4ef8a81ee8325f89facfb42efeb5f73f0ce1dc6dbad0b240c2a2767a9e38ab23.
- Unchanged Phase 1A helper SHA-256: b5689e82aa78344c26eef6aacd81e9e6e23eac649bcab8ba7ce117e572169d99.
- Manifest SHA-256:
  fa5649afdf938ebb3a68447cc7e9fe4027c11df3ee1c3fb9b41cca25b7901be6.
- Full rendered prompt hashes, parser/dependency-lock hashes and exact installed
  versions are recorded in the private contract. Configuration was sealed before
  the first generation. No changes were made between real attempts.

Exactly the same three predetermined users, frozen manifest indices 0,1,2,
one real attempt each. The original Phase 1A run was preserved. No new users
were chosen. All original feature payloads and numerical rows were independently
compared with the frozen manifest and Phase 1A inputs, and matched exactly.

| Same user ordinal | Input tokens | Generated (non-EOS) | MLX prompt seconds | MLX generation seconds | Wall inference seconds | Output |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 1435 | 131 (130) | 3.730319 | 2.336902 | 6.322854 | EOS; valid |
| 2 | 1409 | 129 (128) | 3.553862 | 2.295625 | 5.859782 | EOS; valid |
| 3 | 1599 | 131 (130) | 3.899328 | 2.334930 | 6.245028 | EOS; valid |


Strict valid JSON rate: 3/3 (100% of this limited smoke sample). Each response
contains exactly ten distinct strings from its own original 50 candidates.
Termination: EOS for all three. Truncations: 0. Failures: 0. Repairs: 0.
Fallbacks: 0. No fenced arrays were salvaged; all raw responses passed the
unchanged strict parser. This measures format validity, not ranking quality.

Model load: 0.838050917 seconds. Three-attempt loop:
18.438611583 seconds including journaling/cache cleanup, excluding load
and preflight/import/hash work. Peak MLX allocation:
5223613756 bytes
(5.224 GB;
4.865 GiB).
Process RSS high-water mark: 3416113152 bytes.
RSS and MLX allocations have different accounting scopes and must not be added.
MLX prompt timing includes first-token work. Generated counts include terminal
EOS; non-EOS counts are given in parentheses. These small smoke timings are not
a general performance benchmark or forecast of a 100-user run.

Remaining disk: 15895977984 bytes (14.80 GiB), on the actual data volume.
No package installation, weight download, model deletion or cache deletion was
needed for Phase 1B. Runtime remains Python 3.12.12, MLX-LM 0.32.2,
MLX/MLX-Metal 0.32.4 and Transformers 5.23.0, with the same 38-package wheel lock.

## Commands, artifacts and preservation

Both inference commands exited 0. Synthetic mode intentionally contains one
failed original-prompt probe; exit 0 means logging/workflow completion.
Use the existing isolated Python with PYTHONHASHSEED=0, HF_HUB_OFFLINE=1 and
TRANSFORMERS_OFFLINE=1. Actual arguments:

```sh
.local/llm-venv/bin/python hw2/inference/run_format_recovery.py --mode synthetic --model .local/models/qwen25-7b-instruct-4bit/c26a38f6a37d0a51b4e9a1eb3026530fa35d9fed --model-inventory outputs/hw2/llm_phase1_environment/model-inventory.json --prompt-source outputs/hw2/pr9-source-71c4a59/feature_prompt.py --output-dir outputs/hw2/chen_llm_phase1b_synthetic
.local/llm-venv/bin/python hw2/inference/run_format_recovery.py --mode real --baseline outputs/hw2/chen_baseline_seed0_a --manifest outputs/hw2/chen_manifest_seed0_pr9/manifest.json --synthetic-run outputs/hw2/chen_llm_phase1b_synthetic --model .local/models/qwen25-7b-instruct-4bit/c26a38f6a37d0a51b4e9a1eb3026530fa35d9fed --model-inventory outputs/hw2/llm_phase1_environment/model-inventory.json --prompt-source outputs/hw2/pr9-source-71c4a59/feature_prompt.py --output-dir outputs/hw2/chen_llm_smoke_phase1b
```

New source: hw2/inference/format_recovery.py and run_format_recovery.py.
New tests: hw2/tests/test_format_recovery.py. Existing Phase 1A adapter, parser,
shared prompt, runtime lock, instructor Starter and deterministic sources unchanged.
39 HW2 tests passed after changes (0.145 s), exit 0. git diff --check passed.
All 96 previously existing output/Starter artifacts matched pre-Phase-1B hashes,
including all Phase 1A raw attempts, control outputs and frozen baselines.

Private raw prompts/completions, IDs and token IDs remain in ignored outputs.
The synthetic run, real run and post-run verification records use new paths.
Structural diagnosis did not load any future truth or quality scores; both new
inference and independent validation used the evaluation-file access guard.
The model's self-proposed arithmetic was inspected only to diagnose verbosity,
not to assess or tune prediction quality.

## Readiness and next approval

The output-format gate passes this three-user smoke test. This is sufficient to
propose the frozen configuration for a separately approved full-run stage, not
to guarantee validity for the remaining users or establish recommendation quality.
The complete 100-user driver, durable resume/identity checks, an external hard
watchdog and separate sealed-response evaluation still require implementation
and review. The current deadline is checked at token boundaries only.

Do not automatically alter this prompt or reuse Phase 1A results as Phase 1B.
No 100-user inference/evaluation, commit, push or merge was performed. Stop here
for review. Actual commands, diagnosis, model responses and outcomes remain in
the native private Codex session and local artifacts, with no fabricated history.
