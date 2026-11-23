# April300 authorization-only amendment

**Review candidate. NO-GO until the decisions below are recorded.** This is a
dependent amendment to [Draft PR #24](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/24)
at `2537e81d2939c26d49d4e39e110c228badd2dd0f`. Its protocol SHA-256 remains
`e7fc91710a4fb889490847b9573927492a43ac274fa1b12f1b914a81f0bd132f`.
Its original launcher and private preflight packet remain unchanged.

## Scope and provenance

The reviewed repository course materials describe a common official
benchmark but do not require instructor sign-off on each technical
parameter of this separate historical experiment. Chen reported that
the instructor had no objection to historical course data use if the team
neither accesses nor leaks official final-evaluation data or hidden outcomes.
That record is user-reported scope guidance. If an applicable rule is found
that requires instructor approval for this historical use, this amendment
cannot authorize a launch. Establish the allowed source scope from metadata
alone. [Guidance record](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/24#issuecomment-7085925184)

Chen accepted that the original Windows CPython 3.10.11 run envelope and
complete 12-file source hash map remain unavailable for this **historical
April300 experiment only**. All four published Windows aggregate
fingerprints match. The strict comparator has no passing receipt and the
known raw source-byte LF/CRLF differences remain disclosed. Yuqi's
acceptance is pending. [Chen's decision](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/24#issuecomment-7085956834)

## What changes

The new launcher verifies the [authorization policy](april300-authorization-policy.json),
the recorded guidance and Chen provenance comment, separate team scope
confirmation, Yuqi's decisions and Chen's subsequent execution authorization.
It queries only those PR #24 comments using authenticated GitHub CLI access
before starting the offline runner. It checks reference identity, author,
exact decision text and policy/protocol digests. One comment cannot serve
multiple roles. The authorization record and destination must be private,
owned, ignored, and fresh. The launcher verifies the original private
packet, native sources and snapshot file bytes before the unchanged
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

1. The team confirms historical scope using only source/split metadata,
   records that no applicable instructor approval rule applies, and
   accepts this amendment.
2. Yuqi accepts the pinned evaluator semantics (strict validity, abnormal
   statuses, original asset-ID fallback, pairing and denominators, primary
   and exploratory endpoints) and the disclosed aggregate-only limitation.
   If Yuqi requires strict parity, stop and obtain the missing evidence.
3. After steps 1 and 2, Chen explicitly authorizes exactly 600 planned
   historical April inference slots, tied to both digests.
4. Use the [blank template](april300-authorization-record.template.json)
   to make a permission-0600 `authorization.json` under a new
   permission-0700, Git-ignored `outputs/april300-authorized` directory
   in the amendment worktree. Fill the three missing references with
   the URLs of the actual recorded decisions, then set `authorization`
   to `APRIL300_600_CORE_CALLS_APPROVED`. Leave the original artifacts
   in their original directory. An incomplete template always fails.
5. From the local Metal-capable Mac session, run the reviewed launcher
   with the original private packet, exact CPython 3.12.12 executable,
   pinned model directory and the private authorization path. Checks
   are repeated at launch. The model run uses the existing offline
   imports/network/data guard, generation configuration and journal.
6. Seal and verify all 600 prediction slots and save export and journal
   digests before separately authorizing access to historical April truth.
   Keep March development, April historical evaluation and the official
   final evaluation separate. Official final inputs and hidden outcomes
   stay outside this workflow.

Post the corresponding standalone line on PR #24 only when the named
person makes that decision. The following command prints the exact lines
for the reviewed policy. It does not make a decision or publish anything.

```sh
python3 -B - <<'PY'
from pathlib import Path
from hw3.authorization import april300 as gate

policy = gate.sha_file(Path("docs/april300-authorization-policy.json"))
for author, role, decision in gate.ROLE_DECISIONS.values():
    print(author)
    print(gate.statement(role, decision, policy))
PY
```

The synthetic truth fixtures exercise Starter's date, transaction and
cohort rules and the pinned PR #18 nDCG function. They require the
`b8482abff60492c0104164309efed70e91349e43` Git object locally. All
transactions and assets in the tests are invented.

## Verified in the isolated worktree

- CPython 3.10.11 and 3.12.12 with `PYTHONHASHSEED=0`. Each passed all
  25 new tests (20 authorization/integrity and 5 invented truth fixtures)
  and the full 119-test HW3 suite.
- All 12 private preflight artifacts, 21 native sources, four pinned
  evaluator sources and 10 model files matched. The runtime build and
  all 39 installed package versions matched. Model bytes were hashed.
- The private receipt reports 300 users, 600 prompts, 15,000 ordered
  feature rows, zero model loads and zero generations. This review
  performed no inference or real truth access.
