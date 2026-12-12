# July adapter review readiness and supplied Encoder cache contract

## Material Passport
- Origin Skill: academic-research-suite / experiment-agent
- Origin Mode: input-only feasibility verification
- Origin Date: 2026-12-08
- Verification Status: actual corpus/source checks PASS; July adapter and teacher output acceptance NOT PERFORMED
- Version Label: encoder_readiness_v1

## Current source state
As checked on 8 December, open #44 still has0f0fbf8884613998ce1418cfa11a615b20c0fa45 (May V1.1); no new July branch/PR/source or July generation receipts were found among repository branches/open PRs/private releases. #47 CPU code remainsb3cacae6d4cb236f1bde6e1ed501c3c07af9f885 before this documentation update. There is no July adapter to approve or test yet; the May source acceptance must not be relabelled July acceptance.

Teacher public main remains97a6d453ef4de83f18ee2587e2e39b72f3663539. No teacher cache/prediction delivery was found in the connected verification repository. Public releases were previously empty. This does not establish that the instructor has no privately held artifacts.

## Actual asset input audit, zero labels/models
Used byte-pinned teacher encoder.py source_text/paraphrase_prompt pure functions, plus data_adapter.py/runtime.py imports only. Did not call load(args), prepare-only CLI, LocalGenerator, torch, transformers, a scorer or any model. Only the raw asset_information.csv and close_prices.csv sources were read, with full raw-byte hashes verified and semantic row projection strictly before each cutoff. Existing frozen bridge envelopes were also decoded solely to check their eligible universes; their user histories were not used or exported by this audit. No transactions.csv, raw profile CSV, future Buy labels or user-level scores were read.

Latest as-of metadata ties retain the original teacher's first equal-timestamp row. Eligible assets were independently reconstructed from metadata plus positive historical price and matched the immutable May/July input manifests exactly. This deliberately preserves teacher semantics rather than replacing them with team category-conflict logic.

| Window | Eligible corpus | Unique source prompts | Duplicate slots |
|---|---:|---:|---:|
| May cutoff2021-05-01 |764|700|64|
| July cutoff2021-07-01 |774|709|65|

All700 May unique prompts are byte-identical to prompts in July. Conditional on a complete compatible700-request May cache, July has9 new unique requests; from scratch July requires up to709 distinct generations plus cache hits for65 duplicate asset slots. This is measured input equivalence, not proof of cache availability, authorization or generation latency. The existing200-user LLM budget is separate and does not authorize709 teacher calls.

Full original/generated TF-IDF must still be recomputed over each window's complete corpus. Reusing generated text does not mean reusing the May TF-IDF matrix, a200-user subset corpus, or changing the teacher full-universe ranking to Top50. Unique cache requests and per-asset invalid/fallback counts are different denominators.

- May input payload SHA256:0f0d1a11719ede4813b8e0168923e81f16189912641160f96370510ea71ddc7d.
- May asset/prompt index SHA256:785d1b8a680c8a847453559b3b545ed3d14cd09bca0174625723b86f78ddf966.
- July input payload SHA256:f1574f635d2d37f20f6f5cfa0a1518c7564825abbe5728648214817092f27298.
- July asset/prompt index SHA256:29601308ee5cbcd6ce3b812c80557ba5fed5712a9036b57e3e76a65cf748c857.
- Executed input-audit script SHA256:7692659ad14b6f4ce3b8075b03d1835bddaa178b2151bc405b26b386320a3490.
Asset IDs/source facts/prompts remain private. Public report contains aggregate counts and hashes only.

## Teacher artifact request, preferably through Chen
Ask for either:
1. Original generated asset views/cache plus original generations.jsonl, run manifest and trusted file/archive SHA256 inventory, or
2. Exact selected-cohort frozen predictions with the complete corresponding protocol/source/model/fallback provenance.

For generated views, require:
- Teacher-confirmed source/model/revision and whether the artifact is the relevant new C1 Encoder reference. The current published source documents Qwen/Qwen3-1.7B revision70d244cc86ccca08cf5af4e1e306ecf908b1ad5e; do not silently substitute team4B/MLX.
- Per-request exact prompt and original full backend metadata: model/requested+resolved revision, device,dtype,torch/transformers versions,tokenizer class,do_sample=false,thinking=false,context_limit8192 and max_new_tokens160.
- Original response text, available input/output token counts and timing, cache_hit and cache_key, plus failures/fallback records. Authenticate hashes against an independently supplied owner inventory; a self-reported positive flag is insufficient.
- Original asset-to-source/prompt mapping, or enough source facts to match our immutable private asset/prompt indices without guessing by ticker/name.

Exact LoggedGenerator key:
SHA256(json.dumps({'prompt':prompt,'settings':ORIGINAL_BACKEND_METADATA,'max_new_tokens':160},sort_keys=True).encode()).
This uses Python default JSON spacing/ASCII escaping and no added LF. It is not the raw prompt hash, the team's canonical-JSON-plus-LF hash, or a cache key made with new local CPU metadata.

Cache files contain response objects but no embedded descriptor; the filename alone does not establish that its contents belong to that prompt/model. Original generation log descriptors plus trusted inventory supply the recorded binding. Keep limitations of historical attestation explicit. Do not demand or fabricate the team's Native V2 EOS fields where teacher native logging never produced them.

For pure CPU replay of authenticated generated views, retain original generation backend metadata and implement a separately versioned view-consumption path; do not instantiate a different CPU backend merely to force cache hits or relabel historical generation time as zero. Preserve teacher generate_views validation (nonempty,1-40 words), explicitly chosen invalid policy and original-text fallback. Rebuild both original/generated TF-IDF and normalized combination exactly. Generated facts are not automatically validated by the teacher baseline.

For frozen predictions, require exact user membership/order,cutoff,horizon,eligible universe,as-of exclusions/repeats,full-precision nDCG and fallback/coverage scope. A different cohort or cutoff's aggregate cannot be substituted. To compute paired differences, original user-level predictions/results are needed privately; aggregate-only reference cannot provide a paired CI. Original-text CBF is Encoder's matched control; retain all four supplied CPU baselines in a same-protocol system comparison. Match system-level protocol while disclosing different retrieval; do not label it a same-pool component test.

New #48 is Chen's separate paper/robustness proposal; it contains no July adapter. Its deferred Mac Encoder reproduction does not transfer LLM execution to Yuqi: the existing CPU/LLM division remains. No C2 paper work or optional210-call diagnostic is accepted/executed in this task.

No teacher artifact is currently accepted and no Encoder score/threshold/gain is claimed. New final users/reference package remain pending. Chen has relayed Encoder as the primary target; old Ranker reproduction is deprioritized, not secretly substituted for Encoder.

## Targeted July adapter review checklist
When Chen publishes a concrete revision:
- Separate July context/version, validated774 eligible universe, exact frozen200-user order/sample and original manifestb2dd5345947296885d6b1db1c6ceaab4928d38ef5e31a70c1553bc65adcdfb14; date-bound reconstruction, no May-guard flag bypass.
- Preserve V1 history-aware information, last20 candidate-only Buy events, strict pre-July inputs, independent display/alias permutations, original-asset inverse mapping and no reference_only/learned CPU ranks/labels in prompt messages.
- Pin exact source/config/model/tokenizer; independently render and seal actual token IDs/profiles before generation. Old May token counts do not certify new July prompts.
- Constrained-only200 planned routes,one attempt/no repair/retry/fallback/replacement; any pilot consumes part of200, not an additional budget. Freeze explicit serving/completion and operational-error disposition before execution.
- Preserve native/runtime/binding/process/token/latency/attempt evidence, pre-start permits and input-access references, atomic receipts/budgets, fail-closed authentication, nonzero-exit completed prefixes, termination uncertainty, no later worker after an operational error.
- Keep output interface accepted original-ISIN rankings plus explicit unserved routes and complete immutable inventories. Require independently communicated hashes/private return. Current May two-arm400-route Native schema is not automatically compatible with July single-arm200.
- Yuqi joins returned accepted Constrained ranks to sealed selected-CPU full50 and applies the fixed protected-H3 rule. CPU-only is the same-pool ablation; no new weight search. Validate full truth IDCG/all200 users after acceptance. No teacher/final gain before actual comparisons.

This is a concrete review checklist, not advance approval of unpublished code or new inference authorization. July native acceptance must be performed on the eventual exact source and actual receipts.

## Handoff state
Completed: CPU fit/validation (#47 previous report), frozen July input delivery, current-source availability check, exact teacher cache semantics and actual full-corpus prompt-equivalence audit.
Pending on Chen/teacher: July adapter/source/token/run proposal; authenticated Encoder generated views/cache or exact-protocol saved predictions; new official cohort/reference.
No additional CPU fit, scoring, model call, teacher message or private user-level publication occurred. The request is sent to Chen; Yuqi did not contact the instructor directly.
AI-assisted input-only/source verification and coordination disclosed.

Raw corpus ZIP prepared locally: teacher-encoder-input-readiness-20261208-v1.zip,117950bytes,5 members,SHA256409483bd0b43d079ef2ef70ee53a41b173b366767c4fb4d7f885198292ef2337; original inventory1c58184effd21a1b995de1f91088496cc1bd7b65028e00a28dee2dbba2b0ad08. Not uploaded or transferred. Only aggregate counts/hashes and this data-free contract are published; original prompt facts/IDs remain local. The original July200 handoff is unchanged.

## Delivery update — explicit user authorization received
The user explicitly agreed to upload this additional May/July asset prompt corpus after being asked about this exact payload. It has now been uploaded as a separate asset to the existing private July Release, leaving original assets unchanged:
https://github.com/chenfengru/FAR-Trans-April300-Independent-Verification/releases/download/final-july200-input-only-20261208-v1/teacher-encoder-input-readiness-20261208-v1.zip
117950bytes,5 members,SHA256409483bd0b43d079ef2ef70ee53a41b173b366767c4fb4d7f885198292ef2337. Repository privacy rechecked; uploaded asset downloaded byte-identically. The package contains source asset prompts plus input-only summary/inventory, no user records, transactions, evaluation truth, generations or model weights. Prior local-only/upload-blocked statements above are historical and superseded by this dated delivery update. No cache existence, Encoder score, new teacher/LLM run or budget authorization is implied. Chen should authenticate these input pins, obtain original teacher-generated artifacts and apply the documented exact-descriptor contract. No training/scoring/merge occurred.
