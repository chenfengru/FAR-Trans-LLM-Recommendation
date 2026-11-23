# Session 3 exceptional status and interruption/recovery audit

**22 November 2026 — proposed policies; Mac Journal integration UNEXECUTED here.**

**23 November independent review:** PR #23 now publishes a separate 12-test patch.
See the [individual 12-to-15 crosswalk and policy/authorization review](session3-independent-acceptance-review.md).
It does not replace a receipt for this original 15-method driver. No original
Mac driver receipt was accessible during that review; execution acceptance remains pending.

## Evidence boundary and pinned sources

Read latest `main` runner, worker, journal, existing tests and runner documentation
at **`b268b8fa992795485dc4144a126ac2ca1587b350`**, plus PR #18's latest comments:
[engineering evidence](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/18#issuecomment-7069230417),
[Chen's support/remaining decisions](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/18#issuecomment-7069317726),
and [native-status audit](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/18#issuecomment-7069390959).
The independent evaluator core remains byte/content-unmodified from
**`9a29335f909beaa9f93e5751957097928de7c2e0`**. This follow-up adds readers/tests/docs
without merging main or editing native runner/journal/Session 2 sources.

`native_status_support.source_pins` verifies native HEAD, the runner's source-list
blob before parsing that list, every declared transitive Git blob, clean tracked
source paths, and the evaluator core's pinned blobs. It records **raw SHA-256s**
as well. Git checkout/filter-aware blob identity is not a substitute for raw-byte
identity: raw hashes are retained, never normalized/replaced to make evidence match.
The Mac harness checks actual imported shared-source bytes against that host's
pinned native files, and checks pins again after the suite.

**What actually ran:** native Windows CPython **3.10.11** and **3.13.14**, AMD64.
On each: **58 scheduled, 43 passed, 15 skipped**. Passing methods comprise the
existing 34 core/statistical tests and 9 new portable checks. The 15 actual-Journal
Mac methods were explicitly **skipped/unexecuted**, not counted as passes. The
portable status fixtures are fabricated normalized documents, **not exports from
a Windows Journal**. There is no claim here of actual POSIX/native Journal validation.

Before the user's revised environment instruction, compatibility setup/probing
was attempted; no Journal suite ran there. Those attempts were stopped. Subsequent
verification used only native Windows executables, and installed environments
were left intact. No Docker/WSL/Cygwin commands are needed or proposed below.

Chen's previously reported host smoke covered normal returned/EOS outputs only;
it does not supply exceptional-status/recovery results for this new suite.

## Three distinct concepts

1. **`native_complete`:** source-defined terminal observation: no worker/parent
   error, `finish_reason="stop"`, and pinned terminal EOS. It says nothing about
   strict JSON shape or candidate membership.
2. **`raw_valid`:** independent strict JSON array of exactly ten distinct presented
   aliases, subject to operational failure precedence. A complete parseable array
   with a length/stop-without-EOS observation may remain valid; an explicit error
   or timeout cannot become valid merely because its retained text looks valid.
3. **Fallback:** whenever raw-invalid/unusable, use the **original Control asset-ID
   ranking** directly. It is not an alias list. Never inverse-map it a second time.

These policies match the inspected source and are still proposed for joint
confirmation. Supporting a definition with synthetic tests does not freeze the
research protocol, certify native MLX finish semantics, or authorize real scoring.

## Proposed policy matrix: expected versus observed

In the table, **native status/completion are source-derived expectations**. Windows
observed only the independent evaluator's behavior on the stated **normalized**
status; actual Journal production of every row remains **Mac pending**.

| Synthetic observation | Expected native status | Expected native_complete | Raw-valid / ranking; Windows normalized check |
| --- | --- | --- | --- |
| stop + EOS, strict complete JSON | returned | true | true / inverse map — matched |
| stop + EOS, malformed JSON | returned | true | false / Control — matched |
| stop + EOS, out-of-pool alias | returned | true | false / Control — matched |
| stop + EOS, duplicate alias | returned | true | false / Control — matched |
| stop + EOS, empty text (observed EOS token) | returned | true | false / Control — matched |
| length, complete JSON, no EOS | truncated | false | true / inverse map — matched |
| stop without EOS, complete JSON | truncated | false | true / inverse map — matched |
| length coincides with EOS, complete JSON | truncated | false | true / inverse map — matched |
| length, partial JSON | truncated | false | false / Control — matched |
| stop without EOS, partial JSON | truncated | false | false / Control — matched |
| no output tokens, no terminal finish | error | false | false / Control — matched |
| unknown finish, valid-looking text | error | false | false / Control — matched |
| explicit worker error, valid-looking text | error | false | false / Control — matched |
| hard timeout, valid-looking saved text | error | false | false / Control — matched |
| transport/process loss, valid-looking saved text | error | false | false / Control — matched |

Windows exercises each case against a four-user fabricated normalized fixture.
It does not emit a native 15-user run. **Expected Mac matrix**, not an observation:
one synthetic user/case, both A0/A1, **15 users / 30 records**, 10 native-complete
records, 8 raw-valid records, 22 Control fallbacks. The native matrix uses actual
asset strings C01..C50 deliberately to expose double inverse-mapping bugs.

A task with **no reservation** is absent, not a native `missing` record. The native
exporter currently emits no fabricated missing rows. Windows negative tests verify
that absent/duplicate normalized user-arm pairs abort **before truth validation or
nDCG** and do not alter the supplied records. Unknown native-status names are not
silently converted into synthetic missing rows.

## New code and what is still unexecuted

- `hw3/tests/test_exceptional_status_windows.py`: 9 portable methods. Independent
  parsing, complete-truncated behavior, error/timeout fallback, complete denominators,
  missing/duplicate rejection before labels/metrics, source pin verification,
  incomplete-reader refusal and a Windows driver-refusal check. **Passed here.**
- `hw3/tests/test_native_journal_recovery.py`: 15 **Mac-only** methods using the
  actual native `assemble_inputs`, `make_bundles`, `Journal`, `Spool`, `drive`,
  `finish` and `execute`. **All unexecuted here.** Success paths use real native
  publication, locks and fsync; no replacement fcntl/fsync/publication success stubs.
  Deliberate exceptions before/after actual publication inject crash boundaries.
- `hw3/evaluation/audit_saved_native.py`: source-specific read-only independent
  reader of native/normalized exports, bundle identities, raw spool and event
  hash chains, token/EOS bindings, statuses, strict validity and fallback. It does
  not import the Journal and calculates no recommendation metrics. Negative
  incomplete/inventory checks ran on Windows; positive auditing of actual Journal
  artifacts is **pending Mac generation**.
- `hw3/tests/run_native_status_audit.py`: a retained-artifact Mac driver that
  refuses Windows **before native imports or artifact creation**. It requires a
  clean pinned native worktree and a fresh ignored output directory. A successful
  receipt requires actual Mac test execution, zero failures/errors/skips and no
  loaded model frameworks. A failure/skip cannot be presented as a verified suite.

The harness supplies a **stub tokenizer and synthetic callbacks**, never real
model generation. Model-framework imports are blocked during native tests.
Settings/contracts are fabricated test contracts, **not production preflight or
model inventory attestation**. Timeouts are injected as the actual `WorkerFailure`
class at the native driver boundary. This does not certify production watchdog
timing, process-kill behavior, hardware durability or actual exceptional MLX events.

## Recovery expectations and acceptance checks for Chen

The following are **test expectations, not observed Mac results**:

| Injected boundary / state | Expected safe action / assertion |
| --- | --- |
| Startup failure | Save startup evidence; zero reserved slots; no pair export. Explicit later resume may dispatch all still-unreserved routes. |
| Failure before reservation publication | No dispatch and no durable reservation. Reopen confirms all tasks unreserved before any new synthetic dispatch. |
| Durable reservation, no dispatch/spool | Consume the reserved slot as uncertain/error, no retry; no empty raw spool is invented. Resume only later unreserved routes. |
| Complete terminal spool but no durable seal | Preserve text but force uncertain-completion error/Control; never regenerate or credit the uncertain reserved result as raw-valid. |
| Partial/torn spool | Preserve every original byte/hash, including torn tail; no repair/retry. Seal uncertain reservation as error, then only unreserved routes may resume. |
| Seal durably published before parent memory update | Replay the existing seal unchanged; never dispatch that user-arm again. |
| Worker/transport/timeout failure with valid-looking text | Seal one forced error/Control and stop; remaining tasks are untouched/unreserved until explicit resume. |
| Unstopped producer / active producer lock | No spool read/seal and no further dispatch. Remain pending until the producer is confirmed stopped; active-lock recovery must refuse. |
| Interrupted final normalized export | Reuse finalized attempts/native export; finish export/completion without generation or altering prior bytes. |
| Completed run resume | No worker construction or generator calls; all saved artifact bytes unchanged. |
| Duplicate reservation / old attempt identity | Reject without adding events; exactly one reservation/attempt_number=1 per user-arm. |
| Missing/duplicate saved pair copy | Reject formal evaluation before any truth access/score; original saved exports remain unchanged. |

Every complete native test run must pass the independent saved-file audit. Existing
files' SHA-256s must remain unchanged across recovery; new events/exports may be
appended/published as appropriate, so the test does not incorrectly demand that an
unfinished run's whole directory remain identical. Completed replay demands exact
whole-run byte identity. Negative tamper tests modify only separate synthetic
copies, never repair the original evidence.

### Proposed operator procedure for a later approved run

1. Stop on startup/worker/transport/interruption failure. Do not rerun a callback,
   delete reservations or manufacture `missing` rows to make the denominator pass.
2. Confirm the producer is stopped and its lock can be acquired. If process death
   or ownership is uncertain, keep the run pending; do not inspect/seal a moving spool.
3. Preserve byte/checksum evidence and verify source, contract, bundles and route
   identity. Integrity conflict means stop for review, not rebuild/retag evidence.
4. Only an **explicit authorized resume** of the same owned run may recover durable
   state. Existing sealed slots are never regenerated. Uncertain reserved slots
   become one failure with original Control; only confirmed unreserved slots can
   be dispatched. The all-user denominator remains the frozen cohort.
5. If not every A0/A1 pair can be legitimately completed/accounted for, abort the
   formal analysis and retain evidence. Do not shrink the population. Any future
   explicit-missing adapter/whole-run-abort rule requires joint provenance review.
6. Export and independently audit only after every slot is sealed and the completion
   event is valid. Actual analysis still requires the separate protocol/parity gates.

This is a procedure proposal, not permission to run real models or resume a real
experiment now. The commands below exercise synthetic callbacks only.

## Commands for Chen — macOS only, no model packages required

Keep this PR's checkout separate from a clean detached native checkout:

```sh
# From a repository containing the pinned native commit:
git worktree add --detach /private/tmp/pr18-native-b268b8f b268b8fa992795485dc4144a126ac2ca1587b350

# Run from this updated PR #18 checkout, with a fresh ignored destination:
env PYTHONHASHSEED=0 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
  /absolute/path/to/python3.10 -B -m hw3.tests.run_native_status_audit \
  --native-root /private/tmp/pr18-native-b268b8f \
  --output-dir outputs/pr18-native-status-mac-v1
shasum -a 256 outputs/pr18-native-status-mac-v1/receipt.json
```

Use the exact available Mac interpreter version and report it (prefer existing
3.10.11 or 3.12.12); do not install compatibility environments for these checks.
No `--model-dir`, native `--execute`, CSV or label input is used. `NoModels`
blocks MLX/Transformers/Torch imports. The receipt records Python/OS, Git blobs,
raw source hashes and all retained artifact hashes (excluding its own self-hash),
test counts and limits. Generated per-case inputs, bundles, spools, native and
normalized exports and negative-case evidence remain under ignored outputs.

Return the complete private folder plus separately communicated receipt checksum;
publish only sanitized counts/status. If any test errors or skips, report those
as failures/unexecuted checks, preserve the directory, and use a fresh output name
for later verification. Do not replace hashes or repair evidence to obtain a pass.

Native Windows command actually executed on each interpreter:

```powershell
$env:HW3_NATIVE_ROOT='PATH/TO/CLEAN/b268b8f-WORKTREE'
python -B -m unittest discover -s hw3/tests -p 'test_*.py' -v
```

Expected/observed here: **58 scheduled; 43 passed; 15 skipped with an explicit
UNEXECUTED Mac/POSIX reason**, on both Python 3.10.11 and 3.13.14. No compatibility
runtime or filesystem mock supplied an actual-Journal pass.

## Open decisions and limits

Chen supports the earlier McNemar/alpha/bootstrap plan as a basis; this does not
close native-status, incomplete-run, input-parity or instructor gates. Review
complete-truncated validity, error precedence, length+EOS/no-token semantics and
the stop/resume/whole-run-abort procedure jointly. The prepared Mac suite needs
actual execution and independent saved-file receipt verification. Real MLX
anomalous finish observations are not measured by synthetic callbacks.

Native Mac results, real March/April scores and experimental freeze remain absent
from this follow-up. No teammates' sources were edited, model loaded, real label
read, real score computed or PR merged. AI assistance covered code and documentation;
Windows results and unexecuted checks are distinguished explicitly.
