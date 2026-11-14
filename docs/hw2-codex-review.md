# Homework 2: actual Codex review, 14 November 2026

Existing implementation provenance: the student says the scoring code was
initially developed with ChatGPT, tested and committed by the student. Codex
reviewed commit a440c8f on feature/chenfengru-hw2-deterministic in this session.
No earlier execution history is reconstructed. No commit or push was performed.

## Review and changes

The formula is correct: integer score = min(b,3)*1,000,000 +
3*(a_units+p_units), equal to 3,000,000*S. Six-decimal features are validated,
not re-rounded. Exact ties retain original CBF positions. Strict candidate and
four-field row validation rejects duplicates, reordered rows, extra labels,
booleans, nonfinite/out-of-range and unquantized features.

The plugin now rechecks file integrity on each call instead of trusting a
path/environment-only cache. It rejects boolean schema versions, malformed user
entries and duplicate/invalid cohort IDs. Regression tests cover post-load
manifest/protocol tampering and malformed entries.

The runner preflights the contract, local CSV hashes and fixed teaching settings
before creating output. Successful runs record source hashes, manifest hash,
command, Python version and provisional manifest status. It retains strict
--on-invalid error; no CBF fallback is silently accepted.

The new prepare_local_manifest.py wrapper uses Yuqi's existing functions with
explicit local baseline/source/output paths. It checks source hashes, protocol,
regenerated contexts, repeat builds and physical future-row removal before
accepting a manifest. This is provisional integration, not team policy approval.

Instructor starter.py and scoring.py remain unchanged. Integrity hashes establish
artifact identity, not proof of historical feature provenance. No real manifest
was accepted, so real-data feature future-removal verification was not reached.

## PR dependency and local reproduction

PR #9 was open, draft, unmerged at inspection, head
71c4a59b371293918a2119f50231166eb7bf5ebc. Its proposed category, denominator,
pool-normalization and half-even precision rules remain pending team agreement.
The real Windows manifest is not committed and must not be relabeled with a Mac
hash. Two source modules and its manifest tests were read from the PR patch and
saved under ignored outputs/hw2/pr9-source-71c4a59, preserving Yuqi's authorship.
The wrapper pins the exact source bytes used here.

The unchanged Mac baseline protocol is internally valid:
50efd4aeb415ba6f0c66dd0793a7c2033cdc32a42b86b58eebbca3e81eaf3417.
Its four source CSV hashes match local bytes. No protocol or CSV was edited.

Actual preparation command:

```sh
python3 hw2/ranking/prepare_local_manifest.py \
  --baseline outputs/hw2/chen_baseline \
  --builder-dir outputs/hw2/pr9-source-71c4a59 \
  --output-dir outputs/hw2/chen_manifest_pr9_proposed
```

Exited 2: History-only contexts differ from local baseline. No manifest or
deterministic run was produced. Historical-only and full Starter loaders produce
identical contexts within one process. Separate process seeds change CBF order:

| PYTHONHASHSEED | Users whose candidate order differs from saved baseline | Ordered-pool SHA-256 |
| --- | ---: | --- |
| 0 | 6 | 0b65869e74191a1e59db1edf954e27c1bf29ead8718349b61188629fe86b8637 |
| 1 | 7 | e0e1a57644f522280b4eaee3dbf9cd421349b61dd95bff8ec3c91102f8c690f8 |

These hashes are diagnostic hashes of json.dumps(list-of-ordered-pools), not
protocol hashes. Starter content_scores creates dictionaries from sets and sums
floating-point values in their iteration order. Hash randomization is a supported
explanation for the observed ordering instability. The protocol does not include
this runtime setting; matching it alone does not prove candidate parity.

Next steps: recover the original baseline's hash seed/runtime if available, or
preserve chen_baseline and establish a separately named baseline with an explicit
fixed PYTHONHASHSEED and Python version. Verify repeat-process pool identity,
then prepare the proposed manifest and run the control under those same settings.
Do not silently substitute frozen candidates into Starter or edit its source.
Once a matching manifest exists, use run_control.py with --baseline, --manifest,
and a fresh --output-dir. Record PYTHONHASHSEED alongside the run artifacts.

## Actual tests and limits

Python 3.10.11. Initial HW2 suite: 17 passed (0.009 s). Instructor suite:
58 passed (0.623 s). After edits: HW2 21 passed (0.013 s); existing individual
suite 28 passed (0.182 s); proposed manifest suite 13 passed (0.019 s).
The first individual-suite attempt had 18 PermissionErrors because the project
was outside the writable workspace; its authorized rerun passed all 28.
An additional runner preflight regression was added afterward; final outcomes
are recorded in the session tool results. Final HW2 suite: 22 distinct tests
passed; instructor suite: 58 passed again. A prior check collected the imported
plugin fixture tests twice (33 executions); the import was corrected before the
final run.

Commands:

```sh
python3 -m unittest discover -s hw2/tests -v
python3 -m unittest discover -s third_party/teacher_far_trans -v
python3 -m unittest discover -s individual/xiayuqi/hw2 -v
PYTHONPATH=individual/xiayuqi/hw2 python3 -m unittest discover \
  -s outputs/hw2/pr9-source-71c4a59 -p test_feature_manifest.py -v
git diff --check
```

No new recommendation metric, model inference or personal verification is
claimed. Native tool calls/results remain in this chat for the individual AI
session export. This note is a summary, not a replacement native export.
Private data, copied PR source and user-level artifacts remain ignored.
