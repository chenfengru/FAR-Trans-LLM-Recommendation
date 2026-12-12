# Fixed invented MLX backend smoke V1 — prepared, NOT executed

This entrypoint is for independent source review, then separate explicit owner
execution authorization. It is not a real-input adapter or a recommendation-quality
experiment. Maximum two generation calls in one isolated worker: Free-form then
Constrained. No retry, fallback, repair, continuation, replacement or tuning.
The two calls are separate from the future real-cohort maximum400-call budget.

## Exact scope and pins

Only frozen independent-suite case0, `INVENTED-INDEPENDENT-D4-N20-R0`:
50 candidates, four purchased assets,20 total/visible historical events. The
record is reconstructed from that existing frozen fixture and checked byte-content
and prompt equivalent; no fixture/input/model/CSV override exists. Synthetic native
input/reconstruction envelopes are transport for this invented fixture only; they
are **not evidence of historical source reconstruction**. Production Store.create
still requires200 users; real-input/model entrypoints still refuse authorization.

- Record SHA-256: `025a6575034587a18e8440cebf5ca0df6229ed8c3afac623c091549cb88657d4`
- V1 prompt SHA-256: `432291acd4ad5b2e93be3e747f515cba081cbc72b7c8b47f5c8bd3127ccaa714`
- Rendered token IDs SHA-256 (2,609 tokens): `6b694f9241ce44c6cc4bef044bef10d1375f2c4a53500efc2235712823f13119`
- Frozen config SHA-256: `974c29baad1258a4b7f34a885e928baf628f1cfaac9bf6f31e0e107630edd304`
- Qwen3-4B-MLX-4bit revision: `52a5ab34fa604bc8af6d3ce0cac0cab10b7eb495`
- Tokenizer SHA-256: `aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4`
- Template SHA-256: `a55ee1b1660128b7098723e0abcd92caa0788061051c62d51cbe87d9cf1974d8`

`specification.json` binds fixture/config/execution-source hashes. Its canonical
SHA-256 uses the existing prompt contract's canonical JSON bytes. Source changes
invalidate the permit. Model integrity means pinned directory/revision and checked
metadata/tokenizer/source bytes, **not all weight files cryptographically hashed**.
Frozen V1 messages, alias/display mapping, history, strict parser and constraint
policy are unchanged. Temperature0, seed0 per attempt,8192/256 input/output budgets,
prefill2048, fresh cache/processor, no KV quantization/size override, thinkingFalse,
EOS151645; package/runtime pins are checked by the existing producer.

## Review and subsequent authorization

Yuqi reviews the source increment, fixed fixture/spec hashes, scoped authorization
seam, process lifecycle and receipts. Only after that, the owner supplies a private
JSON authorization with exactly:

```json
{
  "schema": "owner-fixed-invented-two-call-authorization-v1",
  "spec_sha256": "<canonical specification SHA-256>",
  "owner_authorization_reference": "<actual explicit two-call approval>",
  "independent_review_reference": "<actual reviewed commit/reference>"
}
```

The operator independently authenticates those references and the exact approval
file hash. A digest/reference string is an integrity check, not a signature or
proof of consent. Do not generate self-approved permissions. No execution approval
or usable authorization file is included in this increment. One authorized launch
only; do not rerun it in a second directory to replace a failure.

Proposed command, **not executed**, from the reviewed checkout. Set the two
SMOKE_AUTHORIZATION variables only from the independently authenticated handoff;
SMOKE_OUTPUT must name a nonexistent directory under an existing private parent.

```sh
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
  "$HOME/Practical-DeepLearning/week09_llm/.venv-mlx/bin/python" -B \
  -m individual.chenfengru.final_backend_smoke_v1.smoke \
  --output "$SMOKE_OUTPUT" \
  --authorization "$SMOKE_AUTHORIZATION" \
  --authorization-sha256 "$SMOKE_AUTHORIZATION_SHA256"
```

Model-free spec display: `python -B -m individual.chenfengru.final_backend_smoke_v1.smoke --spec`.
The hidden --request argument is internal parent-to-child transport, not a data
adapter: it accepts only a pinned fixed-fixture smoke run and matching permit.
No automatic real-data next step exists.

## Acceptance and evidence

Before discovery, create INITIAL.json; before launch, persist fixed two-slot native
journal/config/input/profile pins and worker_start. Independent parent tokenizer
and actual loaded worker tokenizer render the same unchanged messages. Producer
checks prompt/template/token/config/mapping binding before any generation. The
worker records runtime identity and independently measured binding sidecars.

Use the reviewed Executor V1.1 hard600s load+generation deadline, ambiguous-start
handling and terminate/kill confirmation (up to two seconds per cleanup escalation). Never replace an unconfirmed worker.
Unconfirmed termination writes BLOCKED.json and forbids a terminal seal. Other
operational/binding/persistence errors fail the gate, preserving available evidence.
The same worker serializes both attempts; a first operational failure leaves the
second planned/not_started. Ordinary completed invalid Free-form remains an
observation and permits the Constrained call.

Pass requires both attempts completed with observed native terminal token151645,
finish_reason stop, consistent positive EOS-inclusive native counts, independent
bindings and confirmed exit; Constrained must strictly parse ten distinct supplied
aliases and match the actual final processor state/text. Free-form strict invalidity
is disclosed and does not by itself fail this integration gate. Its EOS is labeled
free_form_observed; Constrained EOS is constraint_enforced, not spontaneous
instruction compliance. The pinned MLX-LM final response uses n+1 including EOS;
copy the actual GenerationResponse count, never re-encode raw text to invent it.
Fake responses cannot pass the actual-backend gate.

Private output: atomic CHECKPOINT.json contains all two slots, raw/partial text,
status, counts, native constraint state and ordered events. Worker request/response,
supervision/stdout/stderr, runtime/bindings, per-attempt metrics and latest metrics
are allowlisted. Allocator peak is cumulative since worker start, not per-attempt
increment or total machine memory. Seal includes final ledger/acceptance/gate and
an explicit file-byte checksum inventory. Verify every hash after lock release;
make sealed files read-only. This is logical no-overwrite/checksum immutability,
not OS immutable flags or protection from an authorized owner rewriting files.
Keep the printed inventory hash independently. Unknown files/symlinks fail sealing.
A persistence failure can leave partial evidence/FAILURE.json; it is never success.
FAILURE.json/BLOCKED.json overrides any historical seal after a late failure.
Receipt validation cannot prove absence of undocumented external model calls.

## Targeted model-free checks

```sh
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
FAR_TRANS_REVIEWED_TRACK_A_SOURCE="<pinned reviewed CPU source directory>" \
  "$HOME/Practical-DeepLearning/week09_llm/.venv-mlx/bin/python" -B -m unittest \
  individual.chenfengru.final_backend_smoke_v1.test_smoke \
  individual.chenfengru.final_executor_v1.test_executor \
  individual.chenfengru.final_executor_v1.test_review_blockers -v
```

Tests use invented records/fake engines and tokenizer-only local loading. They do
not establish actual MLX backend success. The bounded two-call execution remains
pending review and owner authorization; no broad synthetic suite is required.

Preparation verification:49 targeted tests are required (21 new smoke tests plus28
existing executor lifecycle/review regressions); zero model calls. The final fixed
profile/specification checks are rerun at the committed source.
