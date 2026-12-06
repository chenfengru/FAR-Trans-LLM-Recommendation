# Final constrained method freeze — 7 December 2026

Synthetic engineering development is **closed**. Independent validation at
`d6ac447dd489fed24412d4409d6954c3b77e7baf` passed every predeclared criterion:
32/32 constrained strict acceptances and constraint-enforced EOS completions;
zero duplicate slots, out-of-pool aliases and operational failures. Free-form
accepted 24/32, with 18 duplicate slots across eight rejected outputs. All 64
attempts were retained. No further prompt, decoder, repair or ranking development
is proposed. These results establish engineering compliance on invented cases,
not recommendation quality or real-cohort reliability.

## Frozen implementation

Authoritative source snapshot: `d6ac447dd489fed24412d4409d6954c3b77e7baf`.
The saved execution receipt contains the complete 22-file SHA-256 source map,
independently checked against both checkout bytes and that Git commit at closure.
No historical implementation or evidence was changed.

| Component | Frozen identity |
|---|---|
| Prompt contract | `chen-history-aware-prompt-v1-proposed`; original V1 system and user serialization |
| Prompt implementation SHA-256 | `625950307dcdc6321d980925b4ed892402666da704529c2f932f939f4fc0df99` |
| Constraint policy | `compact-distinct-c01-c50-v1` |
| Constraint implementation SHA-256 | `c0ac3973c9973e4bdca6a28bc305d76b10b77c17a29611a3acf15ffa3982a1b1` |
| Strict parser SHA-256 | `908afceba0b419ee8c090bf405194ced50243fe28158eda9ad2caaf6848d6510` |
| Model | `Qwen/Qwen3-4B-MLX-4bit`, revision `52a5ab34fa604bc8af6d3ce0cac0cab10b7eb495` |
| Model config SHA-256 | `76eae114d67a444c7296be7a6bc0409ecc15c340e113f1bac7572cb7d0928b6f` |
| Tokenizer JSON SHA-256 | `aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4` |
| Chat-template SHA-256 | `a55ee1b1660128b7098723e0abcd92caa0788061051c62d51cbe87d9cf1974d8` |
| Installed MLX-LM generation source SHA-256 | `270778ad53eaca55a8533d82e6752660fe5d2605c4aa0879b48a50a91f69345f` |
| Independent fixture manifest SHA-256 | `6d3d808c0de51082ed85a3e0d1e1eb5b428b450ef2517cbff77990ef1cc32914` |

The snapshot-directory revision, config and tokenizer identities are checked.
This is **not** a claim that all model weight bytes were cryptographically hashed.

Keep System+User roles; `enable_thinking=False`, generation prompt enabled;
temperature 0, MLX seed 0 per attempt; input limit 8192; output limit 256;
prefill step 2048; `kv_bits=None`, `max_kv_size=None`; fresh prompt cache and
constraint state per attempt. EOS is token 151645. MLX 0.32.4, MLX-LM 0.31.3,
Transformers 5.20.2 and Tokenizers 0.23.3 are the recorded execution packages.
The strict parser requires one complete JSON list of exactly ten distinct
supplied string aliases. Completion also requires observed EOS and stop status.
Constrained EOS is enforced, not spontaneous instruction compliance.

Preserve 50 canonical assets and aligned full pre-cutoff feature rows: Buy count,
latest Buy day, integer age and distinct-buyer popularity. Transmit the last 20
candidate-only Buy events, retaining repeats and deterministic equal-time
bookkeeping. Never transmit the reference Top10 or original identifiers.
Alias and display permutations retain their original V1 namespace and independent
hash domains, seeds 20261207 and 20261206 respectively. Invert the bijection once.
Canonical Recent-Buy50 order remains separate from presentation and alias order.

The decoding intervention alone masks illegal tokens. It preserves legal logits,
uses independent per-attempt state, emits compact JSON and blocks repeated aliases,
unknown aliases, premature close/EOS and unreachable completion. No fallback,
retry, deduplication, filling, relaxed parser, model replacement or prompt change.
Operational failures fail closed. Any real-input executor is an integration
artifact requiring review; the synthetic-only guard must not be bypassed.

## Evidence closure and measured cost

Original receipt byte hashes, observed at closure:

- `comparison.json`: `d9c3dac02a9d8dee33d75b881180d7f9a8480ece25f495c98d6ff81b4b74b7fb`
- `worker.json`: `d2adb11f291a3da3fb5524215d0364deecc7f0c166eebc9c3603c4efaf3c6c9a`
- `REPORT.md`: `30877dd4ac524b25bd1dcaefcaeed6700d152a15bcd916b656bf2aeb6770e1c9`

All 32 paired prompt/rendered-token profiles match; input lengths 2602–2772.
Generation mean: Free-form 4.663919604106923s, Constrained 4.694706744798168s;
relative aggregate overhead 0.0066011302304900266 (+0.660113%). Constrained
nearest-rank p95 4.904291540849954s, below 12s; mean below 8s. Supervised worker
wall time 302.2749258328695s, below 600s. All gates pass.

Processor time totals 18.6489640774671s, including synchronization and telemetry;
it is already inside generation latency. Existing counters cannot separate
syntax from uniqueness interventions. MLX peak 3,303,138,900 bytes is cumulative
since worker start, not a per-case isolated peak or total Mac unified memory.

V2 remains a documented negative result (4/8 versus V1 5/8 in its fixed paired
suite). Preserve its source, receipts, hashes and reports, together with all V1,
eight-case constrained pilot and independent-suite evidence. Do not reinterpret
synthetic factor associations causally: full/visible diversity, replicate,
history length and counts are partially confounded.

## Scope of this freeze

This freezes the method for review, not a real cohort or data-access permission.
No model calls, real inputs, labels, scoring, training, push or merge occurred
during closure. The next scientific objective is matched recommendation-quality
evaluation under the separately approved protocol in the companion proposal.
May is exposed development data. April300 authorization and official A0 policy
do not authorize May or this constrained method.

Closure verification reran the unchanged offline model-free regression suite:
**83/83 PASS in 4.809s**, including actual local tokenizer tests and fake workers.
Expected argument-rejection diagnostics are test output, not suite failures.
The saved-evidence closure additionally checked invented arithmetic fixtures
before opening receipts, all 64 routes and raw statistics, 32 paired profile
identities, all gate arithmetic, source/commit bytes, fixture seals and unchanged
original receipt bytes. No test loaded model weights.
