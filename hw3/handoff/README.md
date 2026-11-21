# HW3 independent-evaluator input handoff — review-only

**Status: first implementation, no Qwen or label access.** This module prepares the **historical input half** of the evaluator interface proposed in Yuqi's [PR #18](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/18). It does not produce `attempts.json` or `truth.json`, does not read model journals, and cannot compute nDCG.

## Source and ownership boundaries

- Consumes four **sealed PR #16** artifacts from one matching local March or April run: `protocol.json`, `manifest.json`, `contexts.jsonl`, `provenance.json`. Requires the existing confirmed-HW2 feature validator and the provenance's file-byte digests.
- Uses Chen's now-merged `hw3.id_swap.prompt_adapter.build_prompt_pair` for paired A0/A1 prompts and the original `hw2.ranking.scoring.rank_top10` to create the **asset-ID** Control fallback. Does not refit features, retrieve candidates or touch labels.
- Serializes the exact PR #18 **`hw3-independent-inputs-v1`** schema: immutable original candidate order, three pre-cutoff features, per-user A0/A1 aliases, private mapping hashes, shared `settings_sha256`, original Control Top-10, and the full pre-chat-template text. It uses Yuqi's documented canonical JSON convention (UTF-8, sorted keys, compact, one LF).
- Requires a **caller-supplied settings-preimage JSON** with real model, tokenizer, chat-template and runner-source pins. `settings_sha256` is a digest of this explicitly supplied object, **not proof** that a future Qwen run actually used those settings. Do **not** invent pins or substitute a generic placeholder in real work.
- Output lives only in a **new Git-ignored `outputs/` subfolder**. The full normalized input JSON is private; public reports/comments must contain only aggregate counts/hashes and no user, asset, feature-row or raw prompt data.
- Core `assemble_inputs()` is pure to permit synthetic tests; the source-backed CLI uses `validate_document()` and PR #16 byte-provenance checks before assembly.

## Tests and independent compatibility review

```sh
PYTHONHASHSEED=0 python3 -B -m unittest discover -s hw3/tests -p 'test_handoff_inputs.py' -v
```

Seven synthetic tests cover schema and settings, original ordered candidates, unchanged non-ID fields, deterministic Control in asset-ID space, invalid inputs, a namespace collision and non-mutation. **They have been authored but must be executed and reviewed in the actual Mac checkout before claiming PASS.** Yuqi should also run her PR #18 `checks.validate_inputs` against the **private** produced `inputs.json` (or a synthetic fixture first) and verify its canonical digest matches. No real labels or attempts are needed for that structural check.

## Example CLI: historical-input check only

In a fresh Mac Python 3.10.11 process with `PYTHONHASHSEED=0`, after pinning the model settings locally:

```sh
shasum -a 256 outputs/hw3/private-frozen-settings.json

PYTHONHASHSEED=0 python3 -B -m hw3.handoff.normalized_inputs \
  --manifest-dir outputs/hw3/march-dev100 \
  --settings-json outputs/hw3/private-frozen-settings.json \
  --settings-sha256 <actual-full-file-SHA256> \
  --permutation-seed 3101 \
  --output-dir outputs/hw3/march-handoff-inputs-v1 \
  --check-only
```

`--check-only` does **not** create an output folder. After all parity/model/runtime gates and settings preimage have been reviewed, remove that flag to publish one *new private* `inputs.json`, `settings-preimage.json` and `provenance.json` there. Do not use placeholder SHA-256 values. April must have its own separate manifest and output directory, and March/April must not be pooled.

## Still unresolved / hard gates

1. PR #17 requires a complete Mac-vs-Windows CPython 3.10.11 **private checksum-bound** bundle with the original pinned `selections.json`. This module does not establish that parity.
2. No reviewed HW3 Qwen runner, tokenizer/rendered-chat parity evidence, genuine native attempt journal, timeout/finish-reason provenance or producer-side `settings_sha256` attestation exists yet.
3. Do not fabricate `attempts.json` or `truth.json` from inferred fields. These need a separate, reviewed native-to-normalized adapter with explicit source seals and post-freeze data/evaluation rights.
4. The statistical plan, March/April split, A1 seed 3101 and official final test use are **proposed**, not automatically frozen by creating this code. Frozen HW2 is read-only.

This is independent integration engineering in Chen's workspace; Yuqi retains ownership of her evaluator/parser/stats.
