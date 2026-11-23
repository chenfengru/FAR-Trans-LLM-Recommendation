# April300 authorization-only amendment

**Review candidate. NO-GO until Chen records separate execution authorization
and the launch checks pass.** This is a
dependent amendment to [Draft PR #24](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/24)
at `2537e81d2939c26d49d4e39e110c228badd2dd0f`. Its protocol SHA-256 remains
`e7fc91710a4fb889490847b9573927492a43ac274fa1b12f1b914a81f0bd132f`.
Its original launcher and private preflight packet remain unchanged. This v2
amendment replaces the launch authorization workflow only.

## Scope and provenance

The [course project brief](../session/project_FKN.md) and
[Session 1](../session/s1/session1_research_question_instructions.md) and
[Session 2](../session/s2/session2_implementation_instructions.md) instructions
govern the common benchmark and individual coursework. The reviewed materials
contain no requirement for team or instructor approval of this separate local
historical experiment. Chen reported that the instructor had no objection to
historical course data use provided official final-evaluation data and hidden
outcomes are neither accessed nor disclosed. That record is user-reported
scope guidance. Establish the allowed source scope from metadata alone. Stop
if that scope cannot be established or an applicable course rule requires
further approval. [Guidance record](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/24#issuecomment-7085925184)

Chen accepted that the original Windows CPython 3.10.11 run envelope and
complete 12-file source hash map remain unavailable for this **historical
April300 experiment only**. All four published Windows aggregate
fingerprints match. The strict comparator has no passing receipt and the
known raw source-byte LF/CRLF differences remain disclosed. Yuqi's review is
welcome and optional for execution. [Chen's decision](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/24#issuecomment-7085956834)

## What changes

Chen is the sole execution authorizer for historical April300 on her Mac.
The launcher verifies the [v2 authorization policy](april300-authorization-policy.json),
the recorded guidance and provenance comment, and a later, standalone
execution comment from Chen. That comment confirms the historical scope,
exclusion of the official final evaluation, and absence of an applicable
course approval requirement. Team and Yuqi references are no longer required.
The launcher verifies the three distinct PR #24 comments through authenticated
GitHub CLI access before starting the offline runner. It checks account
identity, the guidance and provenance comment hashes, exact execution text
and protocol/policy digests. The authorization record and destination must
be private, owned, ignored, and fresh. The launcher verifies the original
private packet, native sources and snapshot file bytes before the unchanged
offline runner recomputes its pinned preflight contract.

The new launcher and validator have their own SHA-256s in the authorization
policy. The policy digest changes with either program or any policy
field. The authorization record digest will change upon real completion.
Input, settings, cohort, arms, A1 seed 3101, model, source, endpoints and
prediction or truth rules are unchanged. The existing journal owns the
one-reservation-per-user-arm limit, failure accounting and explicit resume.
After interruption, retain the original run, confirm producer shutdown and
verify seals. Separately authorize resume on that same run. This fresh-run
launcher refuses a prior run directory.

## Decision and release checklist

1. Chen verifies historical scope using only source/split metadata and
   confirms that the official final-evaluation data is excluded and no
   applicable course rule requires additional approval. If the scope cannot
   be established or a rule applies, stop.
2. When Chen decides to launch, she posts a standalone v2 comment on PR #24
   explicitly authorizing exactly 600 planned historical April inference
   slots against both digests. Authority to authorize is separate from the
   actual execution decision.
3. Use the [blank v2 template](april300-authorization-record.template.json)
   to make a permission-0600 `authorization.json` under a new
   permission-0700, Git-ignored `outputs/april300-authorized` directory
   in the amendment worktree. Fill `execution_authorization_reference`
   with the URL of Chen's actual execution comment, then set `authorization`
   to `APRIL300_600_CORE_CALLS_APPROVED`. Leave the original artifacts
   in their original directory. An incomplete template always fails.
4. From the local Metal-capable Mac session, run the reviewed launcher
   with the original private packet, exact CPython 3.12.12 executable,
   pinned model directory and the private authorization path. Checks
   are repeated at launch. The model run uses the existing offline
   imports/network/data guard, generation configuration and journal.
5. Seal and verify all 600 prediction slots and save export and journal
   digests before separately authorizing access to historical April truth.
   Keep March development, April historical evaluation and the official
   final evaluation separate. Official final inputs and hidden outcomes
   stay outside this workflow.

The following command prints the exact line for Chen to post only when
she decides to authorize execution. It neither records nor posts a decision.

```sh
python3 -B - <<'PY'
from pathlib import Path
from hw3.authorization import april300 as gate

policy = gate.sha_file(Path("docs/april300-authorization-policy.json"))
print(gate.execution_statement(policy))
PY
```

The synthetic truth fixtures exercise Starter's date, transaction and
cohort rules and the pinned PR #18 nDCG function. They require the
`b8482abff60492c0104164309efed70e91349e43` Git object locally. All
transactions and assets in the tests are invented.

## Verified in the isolated worktree

- CPython 3.10.11 and 3.12.12 with `PYTHONHASHSEED=0`. Each passed all
  28 amendment tests (23 authorization/integrity and 5 invented truth
  fixtures) and the full 122-test HW3 suite.
- All 12 private preflight artifacts, 21 native sources, four pinned
  evaluator sources and 10 model files matched. The runtime build and
  all 39 installed package versions matched. Model bytes were hashed.
- The private receipt reports 300 users, 600 prompts, 15,000 ordered
  feature rows, zero model loads and zero generations. This review
  performed no inference or real truth access.
