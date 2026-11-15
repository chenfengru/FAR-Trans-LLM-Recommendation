# Session 2 review handoff — 14 November 2026

This is Xia Yuqi's individual review record, based on fetched Git references and
GitHub PR bodies, comments, formal-review lists, inline comments, and check/run
metadata. It records observed status without approving or modifying teammates'
branches or inferring experiment completion from an engineering review.

## Verified repository/PR snapshot

| PR | State/head at inspection | What is evidenced |
| --- | --- | --- |
| [#9](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/9) | Open draft, own branch; initial head `71c4a59` before this publication | Historical feature proposal, prompt contract, local reproducibility evidence; now also CPU feasibility records. Four policies explicitly confirmed by Chen in discussion. |
| [#10](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/10) | Open draft, head `80f81170376fb7e588baa2cac569b005a465eff7`, base main | Chen's deterministic control, fixed-seed pipeline, reported completed 100-user Mac run and documented pre/post-push integrity review. |
| [#11](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/11) | Open draft, head `9b44c078ce60a524440ed9d66753e6eb30625ba6`, base PR #10's branch | Reviewed 21-file MLX engineering. Final refresh found the persistent canary reported/reviewed successful; Phase 2B inference authorized, but no full-cohort completion/evaluation result posted. |
| #6, #7, #8 | Merged into main | Homework 2 plan, pinned Starter/scaffold, and Yuqi's four-baseline/evaluation contribution respectively. No need to re-import them. |

Fetched `origin/main` is `d319bb8ce09720b80dd93a33627267a62ac6f4f2`.
PR #9's previously pushed feature contribution was already present, so it is not
recommitted or duplicated. The current publication adds the previously untracked
CPU code, tests, notes and aggregate results on that same branch/PR.

All three open PRs reported clean merge-state metadata, **no formal GitHub
reviews**, **no inline review comments**, and **no status checks** at inspection.
The repository reported **zero Actions workflows and zero Actions runs**. Thus
there is no green CI result to claim. "Reviewed" in PR titles/discussion refers
to described local/AI-assisted source and integrity reviews, not a GitHub CI pass
or an independent rerun by this agent.

## Feature policies: confirmation is already recorded

Chen's [14 Nov confirmation](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/9#issuecomment-6878368693)
explicitly accepts all four choices: zero affinity for missing/ambiguous latest
categories without backfill; all retained eligible historical Buy rows in the
affinity denominator; all-customer distinct buyers normalized by each fixed
pool's maximum; and integer counts plus six-decimal half-even ratio quantization.
He also specifies score ties by original ordered CBF position.

These four questions should **not be sent back as unanswered**. Existing local
artifacts retain their original `proposed_pending_team_agreement` status and
SHA-256 for provenance. A subsequent reviewed shared-interface update should
record the confirmation and explicit policy version rather than manually editing
old manifests/protocol hashes. No metadata migration is performed by this
publication-only task.

### Actionable shared-interface work

- Expose the existing builder/validation/prompt API with configurable data,
  baseline and output paths; avoid collaborators needing Yuqi's ignored local
  files or hardcoded Windows protocol/manifest hashes.
- Reproduce from each collaborator's own frozen baseline and preserve its full,
  genuine local protocol hash. Windows CRLF and Mac LF CSVs have different byte
  hashes; Chen reports verified content equality after line-ending conversion.
  Do not hand-edit a protocol hash or assume it identifies candidate order.
- Incorporate the explicit `PYTHONHASHSEED=0` reproducibility requirement for the
  next shared/main experiment. Chen's PR #10 reports six users' CBF order changed
  between old unseeded and new seed-0 baselines despite the same local protocol
  hash. Preserve the old Windows manifest/pools; do not silently substitute them
  for the frozen Mac seed-0 inputs. Verify separate-process ordered pool parity
  and canonical feature payloads before combining results.
- For independent evaluation, accept the same frozen saved predictions, matched
  ordered candidate/feature manifests and legitimate local source/protocol
  provenance. Extend the six-method handoff and failure/repair/fallback accounting
  as needed for Chen's saved output schema. Tokenizer-only preparation is not
  model execution, and accepted fence parsing must remain explicitly logged.

## Work covered elsewhere — avoid duplicate implementation/execution

- **Four supplied baselines and prior coverage/evaluator work:** already merged
  through #8; existing Windows measurements are unchanged.
- **Deterministic-control implementation and execution:** covered by #10. Its
  reported Mac seed-0 scores are all-user nDCG@10 `0.026481063267163697` and
  nonempty-user `0.24073693879239724`, 100/11 users, zero failures/repairs/fallbacks.
  These are Chen's documented local results, **not this agent's newly measured
  results**. The PR records independently rerun 23 student tests during its
  review and nine-file post-push blob parity; other test/data-run evidence was
  reviewed from supplied logs rather than rerun in the review container.
- **MLX inference engineering:** covered by #11, stacked on #10. Its earlier
  separate Phase 1B three-user test is reported as 3/3 valid EOS outputs. That does
  not validate the new persistent worker. Phase 2A reports 73 local synthetic
  tests; its review independently reran 72, with the final Starter-dependent
  integration case supported by Mac logs. At the initial review snapshot its
  persistent worker had not been exercised; the later comment below supersedes
  that blocker. No completed full 100-user inference result is posted yet.
- **Latest instructor baseline update:** upstream `dryjins/RecSys-LLMs` main is
  still `f6850861ea20a51e1fb018ee4e5f840c2ac759e0`, the already-inspected optional
  Encoder/Ranker update. The vendored classical Starter remains pinned to
  `51337032503c56e3a28ef646a24aa016782e1bd3`. No new instructor update requiring
  another import was found, and instructor code is unchanged here.

## Still actionable before main comparison

1. Complete/configure the shared API above and align the seed-0 frozen inputs.
2. Track Chen's now-authorized Phase 2B full inference and review its sealed
   output/provenance when available. **Do not repeat the completed persistent
   canary.** Its separate harness is not in PR #11; no additional source push,
   merge or evaluation was authorized by that execution-only comment.
3. After the relevant review/authorization, obtain the frozen full-cohort saved
   predictions and matching evaluation inputs through controlled private transfer;
   no real user IDs, labels or responses in Git. Independently validate six-method
   aggregates and paired per-user differences without rerunning the same LLM.
4. Each student must perform and document their own important-result check and
   individual PDF/session export. AI checks are not personal verification.
5. CI is absent; the applicable local tests need to remain documented. PR #10's
   minor six-versus-nine-file handoff wording cleanup is a separate reviewed
   documentation task on its owner's branch, not a reason to change it here.

## Pending decisions, distinct from completed policy confirmation

Chen's [later responsibility proposal](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/9#issuecomment-6880703107)
assigns Chen real LLM inference and Yuqi independent saved-prediction evaluation,
alongside the already-completed baseline/manifest work. It explicitly awaits
Yuqi's confirmation/revision. This agent has not posted consent on her behalf.

Still to confirm: that updated ownership split; the reusable module's location
and stable cross-platform API; the review/transfer handoff for independent
evaluation and its later authorization. The latest canary decision already
authorizes Phase 2B with PR #11's frozen configuration; do not restart
model/prompt selection or treat that execution-only authorization as permission
for independent evaluation, code pushes or merging.
The confirmed four feature policies do not imply those choices were finalized.
Chen's Windows CUDA wording should not be interpreted as observed hardware:
Yuqi's measured environment is CPU-only. Saved-output evaluation does not need
the model's inference hardware.

## Local CPU evidence being published

Two genuine **synthetic-only** CPU generations used pinned Qwen3-0.6B:
the first reached its 128-token cap with invalid/truncated output and an explicit
memory-observer failure; the second ended at EOS after 87 tokens in 27.555 seconds,
accepted by the instructor parser after fence extraction, with 4.378-GiB worker
peak RSS and 16.594-MiB minimum system available RAM. All raw logs stay local.

All 100 Windows frozen-cohort prompts were tokenized only: 1,342–1,812 input
tokens; 256 output tokens are sufficient for expected ten-ID JSON forms. The
7.25-GiB RAM gate failed; no real-user generation or new cohort nDCG was run.
These resource findings do not block Chen's Mac inference work or CPU-only
independent evaluation and should not trigger more duplicate synthetic trials.

The historical CPU notes retain their original-stage findings. Current parser
policy accepts the instructor's fence extraction with raw-format/repair logging;
the raw compact-JSON limitation is recorded, not hidden or treated as a reason
to take the first ten IDs from an invalid response.

This publication runs only non-inference checks. No PR is merged, no teammate
branch is modified, and no private artifacts, caches, environments, backups or
credentials are committed. New PR publication and its verified commit/CI status
are reported separately after the actions complete.

### Final-refresh update: completed canary and bounded Phase 2B authorization

After the code publication, [a newer PR #11 comment](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/11#issuecomment-6882101844)
was found (18:18:48 UTC). It reviews an uploaded sanitized canary report and
separate harness source, and records 3/3 genuine valid EOS outputs, one model
load, three fresh 28-layer KV caches, successful journal/envelope checks, and
zero reported invalid outputs/fallbacks/retries. Reported 73 regression tests
passed. These are supplied local execution records, not private-data inspection
or another inference run by this agent/reviewer.

The comment records exact patch/harness hash checks and authorizes exactly the
unchanged frozen 100-user Phase 2B inference, preceded by `--check-only`, in a
fresh ignored directory. It explicitly excludes evaluation, commit, push and
merge, and requires stopping for review on crash/timeout rather than automatic
replay. The canary harness is untracked on Chen's machine, outside PR #11;
production head stays `9b44c07`. No completed 100-user result was posted at the
final refresh. This resolves the earlier canary blocker without resolving the
shared API, private evaluation handoff or personal verification tasks.

### Verification executed for this publication

```powershell
python -B -m unittest discover -s individual/xiayuqi/hw2 -p "test_*.py" -v
```

**61 tests passed in 1.886 seconds**: 10 coverage, 18 evaluator, 13 manifest,
15 feature-prompt/parser and 5 CPU-preflight budget tests. All three CPU entrypoint
modules also imported successfully without executing their roles. This did not
rerun inference, model/tokenizer preflight, baseline generation, or real-cohort
evaluation. Model/cache/environment inventories were not rehashed. Any nDCG
arithmetic in the tests is on synthetic fixtures only.
