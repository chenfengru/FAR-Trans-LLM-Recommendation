# Configurable confirmed-policy interface and seed-0 historical input freeze

## Discussion/contract verification before implementation

Read the latest PR #9/#10/#11 descriptions/discussions and `TEAM_REVIEW_STATUS.md`.
At this check PR #9 is draft at `4e35b46`, #10 draft at
`80f81170376fb7e588baa2cac569b005a465eff7`, and #11 is stacked/draft at
`9b44c078ce60a524440ed9d66753e6eb30625ba6`. The latest #11 comment reports a
successful persistent canary and authorizes frozen Phase 2B inference; no models
or evaluations are run by this interface work, and that canary is not repeated.

Chen's [confirmation](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/9#issuecomment-6878368693)
accepts all four feature policies and original-ordered-CBF-position tie-breaking:

1. Missing/ambiguous latest pre-cutoff category -> zero affinity, no backfill;
   unknown-category historical Buys remain in denominator.
2. Affinity denominator is all retained eligible pre-cutoff Buy rows, including
   repeats and history outside the shortlist.
3. Popularity is all-customer distinct historical buyers / maximum within each
   user's fixed 50, or zero for an all-zero maximum.
4. Counts stay integers; ratios quantized once to six decimals, half even.
5. Equal deterministic scores break by original CBF candidate position.

The module location/promotion and [updated responsibilities](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/9#issuecomment-6880703107)
are still proposed; no consent or amendment is posted on Yuqi's behalf. This
implementation stays under her individual directory as requested.

Publication review: PR #11's [newer Phase 2B discussion](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/11#issuecomment-6882510456)
now reports 100 sealed predictions (77 originally valid LLM outputs, 23 frozen
deterministic fallbacks) and authorizes a later scoring step on Mac. Those are
reviewed local-report claims, not new execution or private-data inspection here.
No corresponding Mac input digests under the exact specification below were
posted in PRs #9, #10 or #11 at this publication check. Cross-platform input
identity and Chen's reviewed wrapper/source-pin update therefore remain pending.

## Versioning and preservation

The original `feature_manifest.py`, `feature_prompt.py`, baseline, original real
manifest and aggregate proposal metadata are unchanged. In particular, the old
`proposed_pending_team_agreement` marker and original manifest hash are preserved.

New `feature_interface_v2.py` reuses the exact historical feature arithmetic but
adds a new explicit policy record:

- `metadata_version: 2`
- `feature_policy.version: "fkn-hw2-three-features/2"`
- `status: "confirmed_in_pr9_discussion_2026-11-14"`
- confirmation URL, all four rule definitions, zero-denominator behavior, and
  `ranking_tie_break: "original_ordered_cbf_candidate_position"`.
- `freeze.pythonhashseed: "0"` and separate hashes of ordered users, ordered
  candidates and canonical user/feature payloads.

**`schema_version` remains 1**: this is the wire schema actually accepted by
PR #10's pinned consumer. Metadata/policy versioning is additive, not a silent
replacement of either the old artifact or its protocol hash. No feature values
are recalculated by consumers after deserialization.

## Configurable API

All data/baseline/output paths are caller-provided, with no hardcoded Windows
protocol/manifest hash. Relative paths and arbitrary absolute directories work.
The pinned Starter is resolved from the collaborator's own repository layout.

```python
build_artifacts(data_dir, baseline_dir, output_dir, regenerate_freeze=False)
load_manifest(manifest_path, expected_sha256, baseline_dir)
rows_for_user(document, user_id)
prompt_for_user(document, user_id)
```

- `build_artifacts(..., regenerate_freeze=False)` consumes an existing seed-0
  baseline, checks its genuine full protocol and source-byte hashes, regenerates
  historical contexts under seed 0, and fails closed on any order/content drift.
- `regenerate_freeze=True` uses the reference baseline's fixed teaching settings
  but independently regenerates the historical cohort/eligible set/contexts and
  ordered CBF pools. It reconstructs the protocol with the Starter's actual
  lines 327–342 recipe from the local source bytes. No protocol hash is manually
  copied/replaced to force compatibility.
- Both entry modes require a fresh process launched with `PYTHONHASHSEED=0`.
  Setting that variable inside an already-running interpreter is not a substitute.
- Outputs must be a new directory. Existing outputs are rejected, not overwritten.
- The reader validates one canonical serialized manifest/hash plus its local
  baseline's protocol and ordered contexts. Both future rankers must use the
  same returned rows; prompt rendering adds no profiles, names, history or labels.
- The reader checks six-decimal quantization as well as `feature_prompt.py`'s
  exact four-field/ID-order/numeric contract. It never reads transactions.

### CLI: build against an existing seed-0 baseline

From a fresh seed-0 interpreter (PowerShell example):

```powershell
$env:PYTHONHASHSEED = "0"
python -B individual/xiayuqi/hw2/feature_interface_v2.py build --data-dir data --baseline-dir <your-seed0-baseline> --output-dir <new-ignored-output>
```

No model, predictions, metrics or nDCG are generated. `frozen-baseline/` contains
only `protocol.json` and `contexts.jsonl`; it is an **input freeze**, not a scored
four-baseline run. It cannot be described as a newly evaluated baseline.

## Actual new artifact generation

Executed from the current Session 2 worktree:

```powershell
python -B individual/xiayuqi/hw2/freeze_seed0_features.py --data-dir data --baseline-dir individual/xiayuqi/hw2/local/baseline --old-manifest individual/xiayuqi/hw2/local/proposed-feature-manifest/manifest.json --output-dir individual/xiayuqi/hw2/local/seed0-feature-interface-v2 --gh <existing-gh-executable>
```

The orchestrator launches **two distinct fresh Python subprocesses**, setting
`PYTHONHASHSEED=0` in each environment before launch. They run:

```text
python -B individual/xiayuqi/hw2/feature_interface_v2.py freeze --data-dir <data> --baseline-dir <reference-baseline> --output-dir <new-run-a-or-b>
```

Actual worker PIDs: **20836** and **26228**. Both recorded seed 0 and equal hash
probes. Their `manifest.json`, `frozen-baseline/protocol.json`, and complete
`frozen-baseline/contexts.jsonl` bytes match exactly between processes.
The two subprocesses completed with exit code 0 in 21.065385 and 18.989122
seconds, including historical regeneration, repeated feature construction,
physical future-row removal, and reader checks; these are not scoring timings.

Everything containing real user IDs, complete per-user comparisons, reference
consumer source, and detailed execution logs is Git-ignored under:

```text
individual/xiayuqi/hw2/local/seed0-feature-interface-v2/
  run-a/manifest.json
  run-a/frozen-baseline/protocol.json
  run-a/frozen-baseline/contexts.jsonl
  run-a/provenance.json
  run-a/per-user-audit.json
  run-b/...
  per-user-comparison.json
  pr10-contract/...
```

The shareable aggregate report is `seed0-interface-summary.json`.

## Old/new comparison: actual local results

| Comparison | Result |
| --- | ---: |
| Users and user order | **100/100 identical** |
| Users with candidate-order changes | **0** |
| Candidate positions changed | **0 / 5,000** |
| Users with candidate-membership changes | **0** |
| Old-only / new-only candidate rows | **0 / 0** |
| Common candidate feature rows with changed values | **0 / 5,000** |
| Users with changed ordered canonical feature payload | **0** |
| Users with changed pool popularity maximum | **0** |

Each user's full comparison, old/new pool arrays and old/new canonical payload
hashes are saved privately. The original feature payload was also independently
reproduced against its original pools using the unchanged historical arithmetic.

**There was no local order drift to explain in this run.** A seed fix does not
necessarily change every previous output. The old Windows command did not record
its startup hash seed; equality does not prove that it ran under a particular
seed, nor does it contradict Chen's reported Mac unseeded/seed-0 differences.

The new whole-manifest hash differs because policy/status/freeze metadata is
versioned. The user/candidate/feature payload bytes themselves are unchanged:

| Artifact/hash | SHA-256 |
| --- | --- |
| Original preserved manifest | `57f5bb35982add551980a11031578c4011eeebf4a03f2417ec5a1327ff02d89c` |
| New confirmed-policy seed-0 manifest, both runs | `0f9fecf1142289b1c4174eaf212d67a8cf3cfc2e6e7332a18f2930137623b15d` |
| Ordered candidate payload, old and new | `ec5e12366e68fc2819250211216668b4e02611f4668ca4e4dce6dcbede6d8481` |
| Canonical user/feature payload, old and new | `e032f3551fca0f355c11fa4e080eb0da733c0e9ebc456c876a222f5582109557` |
| Genuine local protocol, independently recomputed, old and new | `7d4a2c42b747dbb058afcfdc62d8339f19242a4c2c72c433f4926684df93ad3f` |

The Starter protocol omits hash seed and ordered candidate pools. Thus the
protocol can legitimately stay equal even when runtime ordering could differ;
explicit pool/feature hashes and fresh-process checks provide the extra evidence.
No hash or old file was edited.

## Strictly historical checks

Feature construction and CBF retrieval use only transactions/metadata/profiles/
positive prices strictly before 2021-06-01. No call to Starter `load_data()` or
`ndcg10()` occurs. Full-file source byte hashes are provenance, not future labels.

For each new run, temporary copies physically remove all cutoff-day/later rows.
The cohort, eligible universe and full contexts remain equal, and feature
construction against the fixed reference protocol produces identical manifest
bytes. This is a **feature invariance check**: no new protocol hash is forged for
the truncated CSV files. Actual raw source hashes would correctly differ for
those temporary files, so they are not advertised as replacement baseline inputs.

## PR #10 compatibility: passed loader, remaining integration limits

The exact `deterministic_plugin.py` and `scoring.py` from PR #10 revision
`80f81170376fb7e588baa2cac569b005a465eff7` were cached unmodified in ignored local
storage, with Git-blob and SHA-256 identities verified against GitHub. A separate
seed-0 process called the **actual `_load_contract()`** against the new manifest
and new genuine local protocol. It accepted **100 users and all 5,000 feature
rows**, including six-decimal validation. Its pure validation computes score
units internally, but `rerank()`/`rank_top10()` were not called and no rankings,
control run or nDCG were produced.

The existing PR #10 preparation wrapper still pins the old PR #9 builder sources
at `71c4a59`. Those old files remain intact. Adopting this new API requires a
separate reviewed wrapper/source-pin update on Chen's branch; this task does not
modify it. PR #10's wire-level consumer itself accepts the additive v2 metadata.

### Cross-platform freeze identity is not yet established

Our new LF-written contexts file has SHA-256:

```text
a505745968316fb96f03a453726878d84501965a12482e81b54b8bf468a1093e
```

Chen's [published Mac seed-0 context digest](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/10#issuecomment-6879799100)
is `dec2d41c4ff52072b4f548102c102f0aacc743466204ccdf627f58f90e75427d`, which
does **not** match. A whole-file mismatch alone cannot identify whether candidate
ordering, metadata, serialization or platform/runtime differences are responsible.
No private Mac contexts or canonical candidate/feature hashes were available here
to resolve that. Do not claim this Windows freeze equals the primary Mac freeze.

The new provenance records each machine's genuine source-byte hashes and a
separate LF-normalized source-hash map, without changing any CSV. Synthetic
LF/CRLF tests prove that valid local protocol hashes can differ while canonical
feature payloads match. Actual cross-platform comparison still needs canonical
ordered pool/feature digests (and, if needed, a private per-user mismatch audit).
Do not replace protocol hashes or overwrite Chen's frozen Phase 2B manifest/config.

## Tests and remaining decisions

### Exact shared input-digest specification

The comparison format to use on both collaborators' already-frozen artifacts is
**`fkn-ordered-feature-digest-v1`**. It does not replace the existing raw manifest,
source or protocol hashes, or the earlier `freeze.*` fingerprints. Compare only
reports with this exact specification ID; identically named keys from older
encodings are not interchangeable. This exact format is supplied for Chen's
review/use; no corresponding Mac report or formal module-location agreement is
claimed.

Let `E(component, body)` be UTF-8 bytes of compact JSON for:

```text
["fkn-ordered-feature-digest-v1", component, body]
```

Use no BOM, `ensure_ascii=False`, separators `(',', ':')`, and exactly one final
LF byte. Use arrays, not unordered maps. Do not sort users or candidates, apply
Unicode normalization, or alter identifier strings. Compute lowercase SHA-256 of
these bytes. The components are:

| Report field | component / body |
| --- | --- |
| `ordered_users_sha256` | `users` / `[user_id, ...]` in frozen cohort order |
| `ordered_candidates_sha256` | `candidates` / `[[user_id, [candidate_id, ...]], ...]` in frozen user and candidate order |
| `ordered_six_decimal_features_sha256` | `features` / `[[user_id, [[candidate_id, count_string, affinity_string, popularity_string], ...]], ...]` |

The prior count is its exact nonnegative base-10 integer string. Both ratio
strings have exactly six fractional digits, e.g. `"0.000000"` or `"0.123456"`.
The helper **rejects** values not already quantized to six decimals; it never
rounds or changes stored features. Equivalent JSON spellings such as `0`/`0.0`
or `0.000001`/`1e-6` therefore compare as the same value. Metadata, genuine local
protocol/source-byte hashes, paths, runtime and display-only context fields are
excluded from these content digests and retained separately as provenance.

Export validates the unchanged manifest against its **own** internally valid
baseline protocol, exact ordered users and CBF pools. Reports require 100 users,
50 candidates each and 5,000 feature rows. Per-user audit records use the same
encoding with components `user_candidates` and `user_features`, each body holding
one `[user_id, payload]`; those records stay private.

### Digests computed now from existing artifacts only

No real input freeze/features were regenerated for this publication. Executed:

```powershell
python -B individual/xiayuqi/hw2/freeze_seed0_features.py --digest-existing --baseline-dir individual/xiayuqi/hw2/local/baseline --old-manifest individual/xiayuqi/hw2/local/proposed-feature-manifest/manifest.json --output-dir individual/xiayuqi/hw2/local/seed0-feature-interface-v2 --digest-audit-dir individual/xiayuqi/hw2/local/seed0-shared-digest-v1
```

The aggregate `seed0-interface-summary.json` now has an additive
`shared_comparison_v1` section. All pre-existing report fields are retained;
its original pre-extension bytes are backed up in the ignored audit directory.
Original manifests, contexts and protocols are byte-checked unchanged.

Both original Windows and new seed-0 Windows manifests yield:

| Shared-spec component | SHA-256 |
| --- | --- |
| Ordered users | `05502bd75876c72d52ea40aa5a21dfded773a9b2d65816213d4e3cb6b7538acf` |
| Ordered candidates | `d6295b8bde7007edbf92371af6b140f7354bb340b6d4e4bbe3faeec8e2e7cb77` |
| Ordered six-decimal features | `cbb99109af57cf76064649eb4942e7a4808bb6a976864e1f9c5f9a55ea748094` |

All three match locally; all 100 per-user candidate and feature digests match.
This establishes local content equality, **not** Windows/Mac equality. The
published Mac raw-context/manifest hashes are not corresponding same-spec input
digests and do not prove content differences. No Mac digest comparison result is
invented, and no frozen inputs or protocol hashes are substituted.

### Required report/checks from Chen

Run the new read-only digest mode against the **existing frozen Mac manifest**
and its matching genuine seed-0 baseline; do not rebuild or replace them:

```text
python3 individual/xiayuqi/hw2/feature_interface_v2.py digests --manifest <existing-frozen-Mac-manifest> --expected-manifest-sha256 <its-recorded-real-SHA256> --baseline-dir <its-matching-seed0-baseline> --output-dir <fresh-ignored-digest-directory>
```

Share only the safe aggregate `comparison-digests.json`: exact specification ID,
100/50/5,000 counts, the three component digests, own raw manifest SHA-256 and
genuine local protocol hash. Also identify the frozen producer's Python/runtime,
`PYTHONHASHSEED=0` provenance and confirmed policy/tie-break version. These
provenance fields are checked separately, not normalized into identical protocol
hashes. Hashing an existing file does not itself establish its generation seed.

Check specification/counts first, then user order, candidate order and feature
values in that order. If any global digest differs, compare the private per-user
audits by frozen index to locate the first mismatched users/candidates/values;
do not publish those records or transfer labels in a PR. Matching all three
identifies the encoded feature inputs, not model settings, inference output,
availability provenance or evaluation labels; those still need their own checks.

The new mode and `comparison_digests()` work on legacy schema-1 or additive-v2
metadata, so no Mac frozen-manifest metadata migration is required for this check.
The export accepts optional expected raw SHA validation; use it for this handoff.

### Publication test result

```powershell
python -B -m unittest discover -s individual/xiayuqi/hw2 -p "test_feature*.py" -v
```

**45 tests passed in 10.557 seconds:** 17 configurable-interface/digest tests,
13 legacy feature tests and 15 prompt/parser tests. Added coverage checks domain
separation/UTF-8/LF bytes, sensitivity to user/candidate order and numerical
changes, metadata/numeric-spelling invariance, rejection rather than rounding
of excess precision, read-only artifact export without raw data, private audits,
baseline-order validation and output preservation. The prior 39-test result
below is historical; no inference or new cohort nDCG was run for either suite.

```powershell
python -B -m unittest discover -s individual/xiayuqi/hw2 -p "test_feature*.py" -v
```

**39 tests passed in 8.288 seconds:** 11 new configurable-interface tests,
13 legacy feature tests and 15 prompt/parser tests. Coverage includes custom
paths, genuine local source/protocol checks, source mismatch rejection,
LF/CRLF portability, new metadata without legacy mutation, reader tamper/order/
precision rejection, no truth/metric loader calls, old-drift rejection, existing
output protection, actual fresh seed-0 subprocess equality, and shared reader/
prompt numerical parity.

The four feature policies and tie-breaking are confirmed, not reopened. Still
requiring teammate coordination: stable API promotion/location; the reviewed
PR #10 wrapper update and source pins; canonical comparison with the already
frozen Mac inputs; private evaluation handoff/authorization; and explicit
confirmation/revision of the broader responsibility proposal. New API metadata
must not be substituted mid-run into already-authorized frozen Mac inference.

Only authored source/tests and this aggregate documentation/report are published
under the individual directory. Existing frozen artifacts/source and teammate
branches are unchanged. No models, baseline scoring or new nDCG were run. This
publication commits/pushes the five reviewed interface files and updates only
own draft PR #9; it does not modify or merge teammates' PRs. All checks were
AI-executed; personal verification is separate.
