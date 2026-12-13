# Source-only native integration handoff — approval proposal

7 December 2026. **Prepared locally; no commit, push, PR update or merge.**
Synthetic engineering remains closed. Review source/interfaces and invented
arithmetic only; no model calls, real data/labels, official scoring or training.

## Compared revisions and complete history

- Local current HEAD: `d6ac447dd489fed24412d4409d6954c3b77e7baf`.
- Current remote Draft PR #44 HEAD: `f682ccf155748a90b83cc9be3624adb20a5bb108`.
  It is an ancestor of local HEAD. Its eight-file V1/proposal tree is byte-exact
  locally. Three additional commits add 18 files, with no deletion/modification
  of those eight historical files.
- Current remote Draft PR #43 HEAD: `4f24637ab9ce45d14526eb31a39869bea795aa67`.
  It diverges from #44 at `f81872eeb0ef89c5d3c2f4c7fd5e8ea84f3baa46`:
  four CPU commits versus 13 existing #44 commits. Local HEAD adds three further
  commits on the #44 side. The CPU and Chen additions have no overlapping paths.
  No CPU commits are merged/copied into this handoff. Exact two-file dependency
  blobs were retrieved independently, Git-blob verified, and tested outside Git.

All 16 local commits since that shared base were inspected for changed paths,
source behavior, invented fixtures and publication scope, including the complete
4,565-line historical patch and all 31 changed file versions, not just HEAD.
Every changed blob is UTF-8 Python/Markdown or the invented fixture manifest;
Python AST/manifest checks and machine-private-path/credential/plausible-ISIN
scans found no matches. Source review covers aliases, fixture construction,
strict parser/mapping and worker/report paths. Scanner results alone are not a
guarantee that arbitrary content is safe. No restricted material was identified.

| Commit | Scope |
|---|---|
| 477ba814ca55ab54b5137d16eb06716ff3dd6592 | V1 prompt/source contract |
| 8531af293d5c31fddf4464824d8949238dea1acb | Synthetic-only module marker |
| 08c8a71f0bd1ded8000d3c27f3ecdc2b61db907b | Invented prompt tests |
| da5dc6fc846483401d902ac1216332ce9a4d41ed | Prompt protocol proposal |
| fee6bb5e87ec5306f4922651d4919daedf14936f | Offline synthetic preflight |
| 4de4bb4ca2722a6e5640fa62333b86e99115435d | Preflight tests |
| 0d5b74ca93dfa74588b6cd6842f7f3e55cfa4a9b | Synthetic runbook |
| f10888f60a43f010f3192bd9f5add0bedfb3d71a | Token shape compatibility |
| 3318705ad2db5bddcd1a0def109ec1daf5b61711 | Compatibility tests |
| 4042c527fd2ec25e151e975333a85fa7fc025fa9 | Pinned four-bit trial runbook |
| ecafbb6237a0f0151a3fb245614135abc0b0af78 | Eight-case synthetic worker |
| d6baa748bb948c75b69270c562f2f6f064a132fb | Invented stress tests |
| f682ccf155748a90b83cc9be3624adb20a5bb108 | Stress telemetry/runbook; current #44 |
| 99751ed6e405a0ee48e6ae6cee2e4642d564499c | Isolated historical V2 negative intervention |
| 1edf6022f98562ab05d7d6fcbb7e3f7cb92fd1fd | Frozen constrained prototype |
| d6ac447dd489fed24412d4409d6954c3b77e7baf | Frozen independent synthetic suite |

Complete historical patch SHA-256:
`e21e99916a894d19de7d5c879187a50ef2694654fbdadf3a105e389aed107292`.
This hash uses git log --reverse --format=fuller -p --no-ext-diff on the exact
shared-base..d6ac447 range. No private records were included or read in this audit.

## Exact publication allowlist and exclusions

The companion `final-source-handoff-allowlist-2026-12-07.json` enumerates **37 exact
paths**, every payload file's SHA-256 and the proposed 11 new additions. It includes
26 frozen historical source/test/runbook/manifest files and 11 new handoff/native
integration files. No wildcard staging is proposed. The manifest lists itself
but omits its own recursive hash explicitly.

Included: V1/V2/constrained/independent Python sources and invented-only tests;
the 32-case invented fixture hash manifest; historical runbooks; reviewed method
freeze and pending evaluation proposal; sanitized aggregate synthetic summary;
native acceptance/status-scoring proposal, source dependency pins and tests.
The historical V2 source remains necessary for shared supervisor/provenance helpers
and records the failed intervention; it is not selected for real inference.

Excluded: every private receipt/report directory and original aggregate JSON;
raw/user-level model outputs except explicit invented regression literals in tests;
real identifiers/transactions/input bundles, labels/truth, per-user real metrics,
official 500-user predictions, model weights/checkpoints, tokenizer/cache files,
credentials, machine-private absolute paths and unrelated work. Existing HW2/HW3,
April300, A0, G0/G1 source/data/evidence and Yuqi files are not changed/staged.
The base's existing strict parser is a read-only dependency, not a new outgoing file.
User-relative example paths in frozen runbooks are templates, not uploaded files.

Old runbooks retain their dated NOT RUN language and commands byte-for-byte.
They are archival: the new freeze/aggregate summary supersedes their execution
status, and no archived inference/download command is authorized for this task.
No additional synthetic experiment or method search is proposed.

## Proposed commit and push plan — explicit approval required

1. Recheck both PR heads, current worktree/index and every allowlist hash; stop on
   unexpected change. Create `codex/final-native-evaluation-handoff` from d6ac447
   without moving/deleting existing branches/worktrees or changing frozen files.
2. Keep the three already audited local experiment commits unchanged. Add one
   source-only commit containing **only the 11 listed new files**, proposed message:
   `Prepare native acceptance and pending matched-evaluation source handoff`.
   Stage explicit paths from the manifest, review the entire staged diff, rerun
   the 106 model-free tests and recheck all outgoing commits/content before push.
3. Only after owner approval, push that unique branch normally, without force.
   Open a **new stacked Draft PR targeting #44's branch**
   `feature/chen-final-historyaware-prompt-v1`, link #39/#43/#44 and request Uuu-7
   review. The proposed diff is 29 added files relative to current #44: the 18
   existing local additions plus 11 new files. Do not update either existing PR,
   merge main, merge a PR, upload private artifacts or execute the archived runners.
4. Request Yuqi's review of native schema/attestation, frozen source/config/alias
   bindings, EOS provenance, complete cohort accounting and pending zero utility.
   Repository publication approval is separate from all real data/model/scoring
   authorizations. No future approval or acceptance is presumed.

No new commit hash exists yet; local HEAD remains d6ac447. If a reviewed blob or
an outgoing historical version becomes restricted, stop and propose a clean
source-only branch from an appropriate reviewed base rather than publish then
remove it. No such content blocker was found in the current audited range.

## Native integration and actual tests

`individual/chenfengru/final_native_v1/README.md` specifies the source-only seams.
The adapter authenticates externally pinned bytes/records/profiles, preserves
the unchanged V1 input/policy, independently checks raw syntax, inverse mapping,
native last-token/EOS/finish, constrained state and operational/termination status,
and rejects fallback/retry/repair, missing routes and inconsistent claims.
All planned users/arms remain accounted, including not-started slots with null
generation metadata. This is a new normalized evidence proposal; old receipts
are neither rewritten nor retroactively supplemented.

The status wrapper preserves the exact strict scorer. It validates complete
baseline and each accepted LLM subset through that interface, then assigns zero
to invalid/unserved routes outside it and retains the fixed denominator. Common
valid is secondary with explicit size/null when empty. Complete eligible truth
and empty-truth semantics remain unchanged. The policy is explicitly pending
team approval and the implementation refuses real identifiers/truth.

**Actual combined test result: 106/106 PASS in 5.685s.** The 83 frozen regressions
and 23 new integration tests ran offline with no model weights, real source CSVs,
labels or official evaluator main. CPU tokenizer checks and fake workers are
included. The new tests use actual byte-pinned PR #43 bridge reconstruction and
scorer over invented in-memory historical records/relevance. Argument-rejection
messages and the tokenizer's PyTorch warning are expected, not failures.

```sh
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1
export FAR_TRANS_REVIEWED_TRACK_A_SOURCE="<reviewed-source-root>/individual/xiayuqi/cpu_track_a"
python -B -m unittest \
 individual.chenfengru.final_llm_v1.test_prompt_contract \
 individual.chenfengru.final_llm_v1.test_preflight \
 individual.chenfengru.final_llm_v1.test_synthetic_stress \
 individual.chenfengru.final_llm_v2.test_paired_stress \
 individual.chenfengru.final_llm_constrained_v1.test_constraint \
 individual.chenfengru.final_llm_constrained_v1.test_worker \
 individual.chenfengru.final_llm_independent_v1.test_suite \
 individual.chenfengru.final_native_v1.test_integration -q
```

## Proposed authorization checklist — no execution now

- [ ] Team independently reviews the 37-file source allowlist and exact PR heads.
- [ ] Owner approves source-only commit/push/Draft-PR plan separately.
- [ ] Jointly approve native evidence/reconstruction schemas and the proposed
  zero-utility full-cohort estimand; retain common-valid only as secondary.
- [ ] Identify actual authorized May source files, users/population and local
  access scope. Full raw CSV hashing/decoding can physically read future bytes;
  explicitly authorize that behavior or supply authenticated pre-cutoff exports.
- [ ] Authenticate sources, historical preprocessing/cohort/universe, newly sealed
  per-user Recent-Buy50/features/history, reference sidecar and selected-user pins.
  Do not invent historical per-user pool seals absent from G0/G1.
- [ ] Freeze the pending 200-user V1 hash sample (seed20261208), with its first20
  users as nested pilot, before outcomes or model calls. No outcome/success-based
  replacement. Both methods get identical users/pools/prompts; distinct aliases
  and display order retain the frozen seeds/namespace.
- [ ] Separately authorize the **20-user, at most40-call** operational pilot:
  one Free/one Constrained per user, no fallback/retry/repair, 8192/256 limits,
  supervised600s worker, pre-start/failure receipt persistence and confirmed exit.
- [ ] If later approved, the **200-user fixed evaluation has at most400 total
  calls**, including the pilot40. Reuse sealed pilot attempts when contracts
  match; do not make 440 calls or rerun failed/unfavorable users. Ten sequential
  batches of20, at most6000 worker seconds, remain a budget proposal.
- [ ] Build/review the actual real-input executor and independent token/native
  producer, without changing frozen inference semantics or bypassing guards.
  This source package has no real execution command yet.
- [ ] Seal every prediction/status/native artifact and byte inventory before
  labels. Yuqi independently accepts outputs. Establish separate truth/scoring
  authorization and the confirmed60-day window before any label read.

Remaining blockers are joint interface/estimand acceptance, actual data and
execution permissions, authenticated real-input artifacts and producer/executor
implementation/review. Repository write access or synthetic success supplies none
of these permissions. No recommendation-quality conclusion is claimed.
