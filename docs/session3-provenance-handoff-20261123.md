# PR #17 original Windows 3.10 envelope — handoff receipt

**23 November 2026. Independently verified delivery/integrity; strict parity pending.**

## Sources checked

Re-read PR #17's [Mac selection receipt / complete-envelope request](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/17#issuecomment-7084633380),
PR #18's current discussion, [PR #23](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/23),
[PR #24](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/24), and
[PR #25](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/25).
PR #17 remains Draft. This updates the dated handoff history; it is not an
execution/protocol approval or a fresh historical builder run.

## Original bytes located and verified

The original local `outputs/pinned310/` envelope exists, complete, with **17 files**
and **23,477,415 original bytes**. Its original summary has the exact previously
published checksum and identifies CPython 3.10.11, fresh interpreter hash seed 0,
the complete **12-entry `source_code_sha256` map**, and March100/April300 metadata.

The original files include:

- `summary.json` (including the source map, environment and original checksum pins).
- `independent-{march,april}.json`, `fingerprints-{march,april}.json`,
  `reference-fingerprints-{march,april}.json`, `differences-{march,april}.json`.
- Both `reference-{march,april}/` directories, each containing `protocol.json`,
  `manifest.json`, `contexts.jsonl`, `provenance.json`.

Verified the existing independent-bundle byte hashes against the original summary,
reference file hashes against their existing provenance seals, and exact equality
of the existing independent/reference fingerprint documents. These are integrity
checks on saved files, not regeneration or new recommendation scoring. No source
CSV, new truth, saved model response or model file was opened.

All originals were captured read-only and rechecked byte-for-byte after packaging.
**Missing files: none.** No original was reserialized, subsetted, rewritten or
assigned a replacement hash; the original summary and source-map bytes are intact.

## Restricted release and round-trip verification

The repository was confirmed private, Chen's account had admin permission, and
existing releases had no matching complete-envelope asset before upload.

**[Original complete Windows envelope release](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/releases/tag/pr17-windows310-original-envelope-2026-11-23-v1)**

The archive contains the 17 original files under `pinned310/`, plus a new
`SHA256SUMS` outside that original directory. A separate archive-checksum sidecar
was uploaded. Source directory, package and downloaded copies remain Git-ignored
and untracked; private files were not committed.

| Artifact | SHA-256 |
| --- | --- |
| ZIP (1,418,770 bytes) | `1bcb01698c12e9146d37305425301899bda5e4945b79305d961a1313165e4103` |
| **Original** `pinned310/summary.json` | `ca8a57ec3689f1e34f3f67132246b7ec242c65c37af9e6fd1702bc532a57ff91` |
| Full-file `SHA256SUMS` | `d97cb5fda77119813be02d5ffdb7730dc5207792618d787a2d26b780c5f9f287` |
| ZIP `.sha256` sidecar | `3300fde2ef05064a5210694c3f54a689d839c9058f80f20697059b2e07e9fd7c` |

Uploader-side authenticated download passed: GitHub asset digests, ZIP and sidecar
bytes, ZIP CRCs, every inventory line, original summary hash and **all 17 members'
bytes against the still-untouched source files**. The inventory binds every original
file; its contents/per-user data are not published in this report.

[Sanitized delivery evidence on PR #17](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/17#issuecomment-7099910841).
Release is an administrative handoff, not a software or research freeze. The
earlier selection-file release is separate and was not duplicated or rebuilt.

## Evidence classification

| Item | Classification / current status |
| --- | --- |
| Original Windows envelope, summary pin, 17 files, 12-entry map | Independently verified locally this task |
| Upload/download and original byte preservation | Independently verified by uploader this task |
| Recipient's earlier original-selection ZIP receipt | Chen-reported in PR #17; distinct from this new envelope |
| Recipient download of this complete envelope | Pending confirmation |
| Mac original/independent builder 400/400 and four Windows fingerprints per window | Chen-reported, [PR #24 disposition](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/24#issuecomment-7085956834); no Mac files independently inspected here |
| Strict raw-source and full cross-platform comparator | Pending actual source-map check and passing receipt; not established by this delivery |
| Chen's acceptance of aggregate-only provenance for historical April300 | Recorded author position, not strict parity or Yuqi's acceptance |
| Yuqi's scientific acceptance / unresolved policy decisions | Not granted or inferred by this report |
| April execution/truth permission | Separate; no execution or truth access performed |

The newly delivered original envelope removes the *sender-side missing-file*
problem, not the known LF/CRLF source-provenance question. Chen must verify receipt,
the original summary and all inventory entries, then compare actual raw source
pins and existing Mac artifacts. Reuse already sealed evidence where its pins
permit; do not rebuild simply to obtain a desired result, replace the Windows
summary, or normalize away mismatches. A missing/mismatching strict receipt stays
pending/failed even if all published aggregate values agree.

## Permission is not scientific acceptance

PR #24 specification digest:
`e7fc91710a4fb889490847b9573927492a43ac274fa1b12f1b914a81f0bd132f`.
PR #25 v2 authorization-policy digest:
`09cec7e637cae9664a0fd0c6eb106cb71361e7c42c0c1b40a5f891db6834a70d`.

The newer v2 amendment proposes Chen-only execution authorization, optional
Yuqi/team review for execution, and truthful historical-scope guidance rather
than a fabricated instructor approval. It still requires a later standalone Chen
authorization bound to both digests and exactly **600 April slots**. At review,
the authorization template was blank and no such authorization comment was found.
That proposed authority does not produce a strict comparator receipt or sign
Yuqi's scientific acceptance. Existing comments are not repurposed as either.

April300 is the separate **600-call** candidate. The earlier **820-call** combined
March-development/April proposal is historical context, not the current April
budget. No model, new label, real score, artifact regeneration, protocol approval
or PR merge occurred in this handoff. This report records evidence, not consent.
