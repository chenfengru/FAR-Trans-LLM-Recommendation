# Seed-0 deterministic control: actual execution

14 November 2026. AI-executed checks; student personal verification pending.
This continues the earlier review in hw2-codex-review.md. Its original-baseline
blocker is resolved for the separately frozen chen_baseline_seed0_a baseline.
The original baseline and seed0_b are preserved byte-for-byte, as is Starter.
No LLM inference, commit, push or merge occurred.

## Measured result

100 users, 11 nonempty-truth users, 89 empty-truth users.
Custom nDCG@10 (all): 0.026481063267163697.
Custom nDCG@10 (nonempty): 0.24073693879239724.
Measured Starter subprocess whole-run runtime: 3.999945000046864 seconds.
Preparation (including repeat build and physical future removal):
7.788376790937036 seconds. These are not separate method timings.
Failures: 0; repairs: 0; fallbacks: 0. Strict --on-invalid error used.

| Method | All 100 | Nonempty 11 |
| --- | ---: | ---: |
| Popularity | 0.0286 | 0.2599 |
| CBF | 0.0201 | 0.1827 |
| Latest buy | 0.0277 | 0.2520 |
| Latest buy or sell | 0.0271 | 0.2464 |
| Deterministic control | 0.0265 | 0.2407 |

The control exceeds CBF on these measurements and trails the other three
baselines. This is one teaching cohort, not evidence of investment suitability.
The four official baseline predictions and full-precision aggregate metrics
match the selected frozen baseline exactly. All control rankings and per-user
nDCG were independently recomputed using rational scores and binary DCG.

Protocol: 50efd4aeb415ba6f0c66dd0793a7c2033cdc32a42b86b58eebbca3e81eaf3417.
Baseline/control contexts SHA-256:
dec2d41c4ff52072b4f548102c102f0aacc743466204ccdf627f58f90e75427d.
Manifest SHA-256:
fa5649afdf938ebb3a68447cc7e9fe4027c11df3ee1c3fb9b41cca25b7901be6.
All 100 ordered CBF top-50 pools and 5,000 schema-validated feature rows match.
Repeated feature construction and physical future-row removal matched exactly.
No protocol hashes were edited. PR #9 policy remains proposed; execution does
not assert team agreement. Builder source revision is 71c4a59b371293918a2119f50231166eb7bf5ebc.

## Commands actually executed

```sh
PYTHONHASHSEED=0 python3 hw2/ranking/prepare_local_manifest.py --baseline outputs/hw2/chen_baseline_seed0_a --builder-dir outputs/hw2/pr9-source-71c4a59 --output-dir outputs/hw2/chen_manifest_seed0_pr9
PYTHONHASHSEED=0 python3 hw2/ranking/run_control.py --baseline outputs/hw2/chen_baseline_seed0_a --manifest outputs/hw2/chen_manifest_seed0_pr9/manifest.json --output-dir outputs/hw2/chen_control_seed0_pr9
PYTHONHASHSEED=0 python3 hw2/ranking/verify_control.py --baseline outputs/hw2/chen_baseline_seed0_a --manifest outputs/hw2/chen_manifest_seed0_pr9/manifest.json --run outputs/hw2/chen_control_seed0_pr9
```

Use new output-directory names for another preparation/control run; existing
outputs are intentionally not overwritten. Launch seed 0 in the process
environment, not by setting it after Python starts. Python version: 3.10.11.

## Regression tests

After changes, all passed: HW2 23 (0.078 s), unchanged instructor suite 58
(0.612 s), existing individual suite 28 (0.139 s), PR manifest tests 13 (0.022 s).
Commands used PYTHONHASHSEED=0 and unittest discover with -v in hw2/tests,
third_party/teacher_far_trans, individual/xiayuqi/hw2, and
outputs/hw2/pr9-source-71c4a59 (the latter with -p test_feature_manifest.py and
PYTHONPATH=individual/xiayuqi/hw2). git diff --check passed.

## Personal verification steps (not yet performed by the student)

1. Independently run shasum -a 256 on the manifest and seed0_a/seed0_b/control
   contexts.jsonl; compare with hashes above. Re-run verify_control.py and inspect
   its assertions and the saved verification-summary.json yourself.
2. Open outputs/hw2/chen_control_seed0_pr9/verification-example.json locally.
   It contains one real nonempty user, all 50 candidate feature rows, ranked IDs,
   eligible future truth, DCG terms and IDCG. Do not commit this private file.
3. Compute min(b,3)/3 + affinity + popularity from those rows. Rank descending,
   breaking ties by the original row position, and compare the ten IDs with
   predictions.csv. Confirm IDs lie in that user's frozen baseline candidates.
4. Independently inspect the raw transaction rows for that user: full-row dedup,
   nonnegative transaction IDs, Buy only, eligible assets, and dates in
   [2021-06-01, 2021-07-01). Compare distinct IDs with relevant_ids.
5. For each relevant rank r, add 1/log2(r+1). Divide by the ideal sum through
   min(10, number of relevant IDs). Compare the result with per_user.csv.
   Confirm empty-truth users remain zero in the denominator of 100.
6. Write your actual check, calculation and outcome in your own report; do not
   describe these AI checks as your personal verification.

## Review package and remaining limits

The code-only patch is relative to existing commit a440c8f and includes six
Python source/test files. It excludes every dataset, manifest, prediction,
private log, copied PR source and instructor file. Apply to that revision with
git apply --check followed by git apply in a suitable review checkout.
It depends on the existing audit_coverage.py and pinned PR #9 builder modules;
the latter are local ignored dependencies, not silently merged into this branch.
Review notes are separate from the code-only patch.

This deterministic control does not fulfill the required real open-weight LLM
intervention. Personal verification and team agreement on feature policy remain
pending. The native Codex conversation preserves actual tool calls/results for
submission; this Markdown is a summary, not a fabricated session export.
