# Proposed instructor-only reproduction material scope

Status: inventory and proposal only. No private artifact has been uploaded or
transferred by this engineering task. Teacher repository write access does not
automatically grant access to existing private evidence Releases.

## Minimum cached replay

Yuqi holds the original CPU directory: INPUT-INVENTORY.json, users.txt,
eligible.json, inputs.json, features.npy, INPUT-MANIFEST.json and
rankings.full50.jsonl. Chen/Yuqi hold the independently accepted original-asset
LLM rankings.json and its native inventory. Add the final CSV/checksum if direct
byte verification is desired. These records are private, not Git attachments.

External frozen pins:

| Material | SHA-256 | Holder |
|---|---|---|
| Original LightGBM Booster | 2d211d778b6da1d8209825a1e00d76156b79f9250e8f5a13027fbaeff9875d7e | Yuqi |
| CPU input inventory | a970cfabb483e0b80731139e925f8bfaf0f03461deec2ec6b421fef386f26b3c | Yuqi |
| CPU Full50 | cb3fb208997d181def4c771466b4267660e50337128de165fdf5a213ef01f4e4 | Yuqi |
| Accepted LLM Top10 | a3f2b3f72794e0437066d07290d2654a14948cf9442e6958fd74d4d32903131b | Chen/Yuqi |
| Final CSV | 847c202a71e7270baa0fd2fb8b30cd78b38cdf73f3c55eb507f49686b2bd6eac | Chen/Yuqi |

The Booster is needed only for checkpoint prediction, not saved-ranking replay.
Full50, feature matrices and input records contain user-level information; they
are included here as a proposed private scope, not as permission to disclose.

## Fresh execution prerequisites

- The four original FAR-Trans CSVs at the recorded raw hashes; dataset provider
  distribution/licence and access remain applicable. Windows LF working copies
  must be separately authenticated; do not normalize an authoritative original.
- Original teacher433 v2 package, roster, protocol and evaluator. The local
  package inventory and exact protocol are available; do not use the old500 list.
- Original Booster and CPU context above, or separately authorized fixed
  March+May training. A model refit is unnecessary when loading the checkpoint.
- Exact frozen Qwen3 MLX model/tokenizer/cache and Mac environment with source
  materialization accepted by Chen. Original source checks are fail-closed.
- Accepted input-only433 archive, preflight and actual NEW execution permits.
  Raw future labels and per-user evaluation results are not LLM prerequisites.

The byte-only `materials.py` inventory supports an explicitly pinned private
manifest with schema `private-reproduction-materials-v1` and a `materials` array.
Each item has name, absolute local path, SHA256, owner, access and purpose. Output
omits paths, and records only verified hashes/sizes plus metadata:

```text
python -B -m reproduction.materials --manifest <PRIVATE_MANIFEST> --manifest-sha256 <MANIFEST_SHA256> --output <NEW_LOCAL_INVENTORY_JSON>
```

The private manifest never belongs in Git. Inventory does not deserialize a
Booster/feature matrix or decode future purchases, does not transfer anything,
and does not establish historical execution or recipient access.

## Before any instructor handoff

Chen confirms exact recipient account, minimum material scope, lawful/private
channel, access duration and whether model/CPU-context transfer is necessary.
Only then create an independently sealed private handoff; preserve source/member
pins and obtain recipient-side checksum acknowledgement. Existing team-private
Releases do not silently become instructor-visible. Do not send truth, per-user
scores, credentials or unrelated native responses with an input-only package.

## Outstanding owner work

Chen reviews the LLM dispatcher and supported Mac source materialization,
confirms any missing environment/model prerequisites, authorizes any actual
execution separately and returns the resulting evidence. Teacher submission,
paper, AI-review response, booking and final CSV receipt remain team-side work.
