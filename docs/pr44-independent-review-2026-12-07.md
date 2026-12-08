# Independent PR #44 source, interface and protocol review

7 December 2026. Reviewed **b249dee00f3a9ef7e988faf232a699bdd58080a0**, against PR #43 **4f24637ab9ce45d14526eb31a39869bea795aa67**. Source/synthetic review only. **Keep Draft; no real-input pilot or merge acceptance yet.**

## Findings, severity ordered

### P1 — Global stop-on-operational-failure is not established by native acceptance (integration/protocol gate)

Source: individual/chenfengru/final_native_v1/native.py:247-325, especially 263-267 and 310-325. The proposed real protocol requires stopping after an operational failure without retries/replacement. Current acceptance validates each slot and worker, but does not check the chronological stop invariant across later attempts/batches.

**Reproduced synthetically:** using the shipped four-user/eight-attempt invented ledger, mark the FIRST attempt generation_error and its worker error/exitcode=1/termination_confirmed=true. Give each later attempt a start time strictly after that first failure ended. The unchanged validator returns successfully and accepts all **seven later attempts**. Earlier valid output preservation is a distinct positive control: failing the LAST attempt correctly preserves the seven earlier accepted outputs.

The README already assigns actual stopping to the future executor; that executor is not delivered. Thus this is a demonstrated missing integration/acceptance guarantee, not an allegation that Chen's synthetic model runs continued after failures.

Before a real pilot, freeze exactly where stopping applies (current worker and subsequent batches) and either reject impossible post-failure execution at independent ledger acceptance or supply an independently auditable producer/executor stop check. Retain prior completed outputs, require a not_started suffix after the first operational failure, and add regressions including a later batch and unconfirmed termination. Ordinary completed invalid free-form output is not itself an operational failure and must not be conflated with this stop rule.

### P2 — Completed accepted attempts permit zero generated tokens (evidence consistency defect)

Source: native.py:276-278,292-295,310-311.

**Reproduced synthetically:** change only output_tokens to 0 in a valid completed fixture containing a nonempty strict Top10 and observed EOS. The validator accepts it with eos_complete=true. Such a native generation count contradicts nonempty generated text and an observed terminal token.

Require a strictly positive native generation count for completed outputs with actual content/EOS, according to the frozen producer's exact counting semantics. Preserve zero/unknown counts where truthful for not-started/operational failures, without allowing them to establish accepted completion. Add a targeted contradiction regression. No actual historical token-count mismatch is alleged.

### Verification limitation — Full 106-test independence is not established on Windows

The exact, unmodified native integration and prompt suites pass **37/37** (23 + 14) on Windows/Python 3.13.14 in 2.560 seconds. The complete suite contains 106 test methods, but six other test modules fail at import because Unix resource is unavailable. The complete-suite command, with the correct pinned dependency directory, reports 37 passing test bodies plus six loader errors; 69 published test bodies are not executed. No module shim, skipped-result relabeling, dependency installation or code modification was used. This is a platform verification limit, not a Mac runtime failure.

Chen's 106/106 remains owner-reported at this head. Current-head Mac logs/source/environment pins remain relevant evidence; this Windows run cannot be described as reproducing them.

## Source and functional evidence obtained

- All **37** PR paths match the allowlist and Git blob identities; all **36** non-self-listed sizes/SHA-256 values match. Allowlist byte hash: 2df097a7890430ace4ab1824c9e15fc40c3dd70175871059637bade5352753c9.
- Exact dependency pins pass: input_bridge.py bc7b0de4f2f8ce02516c35055029656be70b0227ed8067b0598d376c4dcb5b04; matched_scoring.py 985aa9d24cc2bb02954c92798227a9e1dc22bd78884bc2458f035dff9bf6b4ad; strict parser 908afceba0b419ee8c090bf405194ced50243fe28158eda9ad2caaf6848d6510.
- Snapshot bytes remain unchanged after testing. No applicable AGENTS.md appears in the reviewed repository tree.
- The 37 executed regressions cover real pinned Track A APIs with invented inputs, trust/profile/config drift, strict parsing/inverse mapping, EOS vs syntax, operational non-service, all-route accounting, pending policy, full-truth IDCG, missing/empty truth and nested sample planning.
- Additional pure State/Vocabulary/Processor probe: **100** random distinct-alias sequences, **6,400** checks pass, covering per-character reachable masks, premature EOS exclusion, absorbing EOS and duplicate rejection. No MLX/resource shim or weights used.
- An inconsistent incomplete constrained completed-state claim is rejected. This is not reported as a natural max-256 truncation defect: the frozen ASCII language has exactly 61 content characters and guarantees completion within 62 single-character/EOS steps. Operational interruptions must be represented truthfully as failures, not fabricated successful completion.
- The two findings above are from fake ledger mutations, not real model/user outputs. Private synthetic model receipts, full weight hashes and original Mac execution were not independently replayed or attested.

## Design decisions accepted for coordination

These are design-level dispositions, **not blanket real-data/model/scoring permission or acceptance of an unimplemented executor**.

1. Accept the fixed V1 System+User message contract, last 20 candidate-only Buy events with repeats/ties, independent hash-domain display/alias assignment and one-time original-asset inverse projection for the proposed comparison. Freeze the reviewed source and given Qwen3-4B-MLX-4bit/runtime pins; do not reopen prompt/decoder optimization. The source addresses the canonical Recent-Buy50 ordering shortcut.
2. Accept **Constrained minus restricted Latest Buy** as the prespecified primary contrast; Free-form minus Latest Buy and Constrained minus Free-form are secondary. Item-CF/three-feature Control remain exploratory. Same users, candidate pools and paired prompt/token profiles are required. This is not a causal isolation of sequence value or a matched-information CF claim.
3. Accept the proposed **zero system/ranking utility for invalid or unserved slots**, with all fixed users retained, as a prespecified system-performance estimand. Keep it outside the unchanged strict scorer. It is not nDCG of an invalid list and not an official valid submission. Use an explicit estimand/status label when exporting metrics; plain ndcg_at_10 fields alone should not obscure the failure convention.
4. Accept common-valid analysis only as a secondary, success-selected diagnostic with exact intersection/denominators; no-valid is null. Keep explicit full truth for every user, empty truth zero, full eligible truth in IDCG, and nonempty means/counts separately labelled. Publish status/operational/not-started counts and coverage so early abortion and failure effects remain visible.
5. Accept the proposed fixed **200-user outcome-blind hash sample**, seed **20261208**, with the **first 20** as nested operational pilot; no outcome/prompt-success replacement. The 40 pilot calls are **included in the maximum 400 calls**, not additional. Accept ten batches of 20 users/40 calls, up to 600s load+generation per worker and at most 6000s worker budget, subject to reviewed stop/termination/persistence wiring. Seal and reuse pilot outputs only under the unchanged approved contract. This is a design ceiling, not a measured real-cohort runtime or approval to launch.
6. No objection to prespecified 10,000 paired fixed-cohort bootstrap resamples, seed 20261209, for primary paired differences, with all methods/users/status-zero values resampled together. Secondary/segment analyses remain descriptive on exposed May development. Degenerate nonempty-only resamples need an explicit null convention before scoring.

## Remaining real-execution gates

- Correct/resolve the two findings and add targeted regressions. Confirm stop/continuation rules and preserve the original frozen model-method source while versioning integration corrections.
- Deliver a reviewable real-input producer/executor: authentic pinned source/cohort reconstruction; separate attestation and rendered profiles; exact actual worker token/config bindings; atomic pre-start and failure persistence; global stopping/confirmed termination; native stream/process receipts and independently sealed output inventory. Do not remove invented-only guards or reuse the September/A0 executor as a shortcut.
- New reconstruction attestation remains a proposal. A valid:true/digest cannot replace the actual pinned validate_bundle call against independently trusted historical sources or human/source verification. Existing retrospective receipts must not be populated with invented missing metadata.
- Follow the agreed data/execution scope: authorized input preparation first, score-free operational pilot next, continuation only under the frozen rule, sealed predictions and independent native acceptance before separately authorized labels/scoring. No repetition of permission already given for this source/synthetic review is requested.
- Keep full-May CPU summaries and the matched 200-user analysis separate; keep per-user data, truth and differences private. Confirmed window remains [2021-05-01,2021-06-30), 60 days.

## Local review receipts and reproducibility

Private/local audit root: outputs/pr44-independent-review-20261207/. Contains exact source/dependency snapshot, source-verification.json, github-source-metadata.json, native-and-prompt-tests.log, full-offline-suite-attempt.log, targeted_diagnostics.py, targeted-diagnostics.json and review-evidence.json. These files are not uploaded by this review.

Source-verification receipt SHA-256: 1592e621d1c97fa2575889bf2a8d280f47e6bed65534c160eb03f4ff26d43fe6.
Targeted diagnostic script SHA-256: 2c526ddb7c3625ab9e00cee1e2271fd947f7e0baa912569da9ce0de56ea86f2f.

To reproduce the first failure probe with the published fixture helpers, use the exact #44 source plus the exact two #43 files, then create fixture(team), ledger(context), set attempt 0 through terminal_failure(), mark its worker error/exitcode1/termination confirmed, and set later started_at values after that failure ended. Reseal bytes and call accept_evidence(). Current result: seven later accepted outcomes. Positive control: place the failure last, retaining seven prior accepted outcomes.

For the token probe, create a fresh valid ledger, set only attempts[0].output_tokens=0, reseal and accept. Current result: accepted=true. These diagnostic reseals intentionally test semantic validation, not bypass an independently authenticated real run.

No real inputs/truth, model generation, historical metric rerun, package installation, source fixes, approval/merge or private-record publication occurred. AI-assisted implementation of diagnostics and review drafting disclosed.
