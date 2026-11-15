# Private evaluation handoff checklist for Chen

Prepared locally only; no message sent. Do not regenerate models, tune outputs,
replace frozen inputs, edit protocol hashes, or publish user-level files.

## Required scoring materials and requested accounting

- [ ] **Chen, private:** actual frozen manifest with recorded raw SHA-256; matching
  local baseline `protocol.json` and `contexts.jsonl`; seed-0 producer provenance.
  Use the already-frozen Mac artifacts, not a migrated Windows/V2 substitute.
- [ ] **Chen, private:** matching four CSV source files in their genuine byte
  form: transactions, asset information, customer information, close prices. The
  chosen `--data-dir` must match that baseline's complete source hashes; Windows
  LF/CRLF differences must not be bypassed by changing a hash.
- [ ] **Chen, private:** baseline, control and LLM Starter output directories.
  Each needs `protocol.json`, `contexts.jsonl`, `predictions.csv`, `per_user.csv`,
  nested `metrics.json`; custom directories retain the same four supplied methods
  plus `custom`. Preserve all 100 users, including empty truth and fallbacks.
- [ ] **Chen, private:** control and LLM `evaluation-run.json` bound to the same
  real protocol/`manifest_sha256`, and one ordered `evaluation-events.jsonl` row
  per user. Control's documented v1 events are supported. The LLM needs the
  explicit v2 raw-valid/parsed-valid/parsing/failure/fallback contract described
  in `EVALUATOR_V2.md`, with an evidence-backed mapping from native records.
- [ ] **Chen:** trusted checksums/provenance for the scoring inputs actually
  supplied, especially final predictions, protocols, manifest and accounting
  sidecars. Identify the scored run's producer/source without requiring transfer
  of raw streams or replay of the original journal.
- [ ] **Yuqi:** verify received bytes/protocols, input digests, all ordered pools,
  shared feature pin, fallback sources and per-user/aggregate consistency before
  accepting metrics. No silent event normalization or original-validity guesses.

The evaluator does **not** directly ingest native `responses.jsonl`, `run.json`,
raw streamed-token journals, flat metrics or `per_user.json`. If only native or
unscored artifacts exist, document their schema and transformation/integrity
contract first; sending hashes of unavailable files is insufficient.

For already-supported saved Starter outputs, **raw model text, token streams,
native event bodies, worker-session records, and sealed journal inventories are
not scoring prerequisites**. They are conditional evidence for stronger replay
claims below. The normalized accounting labels are sufficient for their stated
consistency checks; do not describe them as independently replayed raw evidence.

## Conditional files/evidence

- [ ] **If using digest exchange for cross-platform identity:** aggregate
  `comparison-digests.json` under `fkn-ordered-feature-digest-v1`, with ordered
  100/50/5,000 counts, all three component hashes and own genuine provenance.
  A separate public digest report is not an additional file gate if the actual
  complete matching private input bundle has already been directly validated.
- [ ] **If global input digests differ:** private `per-user-digest-audit.json`
  from both sides; compare frozen index, candidate order and numerical content.
  No public real IDs and no replacement input pools.
- [ ] **If reporting inference/scoring durations:** actual timing JSON evidence
  files, hashes and numeric pointers, explicit phase/scope, and a description of
  loading/cache/worker/scoring boundaries. Otherwise timings remain not measured
  or legacy phase-unclassified; do not invent method-specific timings.
- [ ] **If independently replaying raw validity/repairs:** original private raw
  streams/response text and parser/config pin. This extra verification is optional
  and must not hold up scoring supported saved predictions and supplied labels.
- [ ] **If independently replaying the sealed journal/hash chain:** private native
  event bodies, sealed inventory/checksums, session/run records and the exact
  chain/sealing schema. This is separate from scoring and normalized event checks.
- [ ] **If source paths/archives were relocated:** preserve original provenance;
  provide hash-bound normalized sidecars rather than editing old path/hash fields.

## Uncertain native fields (only if native import or replay is requested)

1. Native original-valid versus parsed-valid fields, extraction operations,
   failure categories, attempt/resume semantics and exact fallback-source IDs.
2. `run.json`/worker-session duration field names, units, phase boundaries and
   numeric JSON pointers; the published ~623.55 s is not a per-user timing file.
3. Native response/event/journal inventory and chain encoding, and linkage to
   scored Starter artifacts. Existing public hashes are verification targets,
   not the missing bodies.
4. Any non-Starter method names or flat/per-user JSON output shapes. No automatic
   aliases are assumed.

All per-user pairing records stay in a fresh ignored local evaluation directory.
Only aggregate means, mean differences, wins/ties/losses, accounting totals and
evidence-linked timing summaries are shareable. Personal verification remains a
separate student responsibility.
