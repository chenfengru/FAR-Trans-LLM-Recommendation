# Bounded CPU Track A: item-based CF implementation

Status: source and synthetic tests only. Proposed algorithm choice, ready for Chen's review; shared real-data protocol is not yet frozen. No dependency on unmerged G0/G1 source, GPU, MLX, pandas or scikit-learn. Python 3.10+ standard library.

## Fixed algorithm (v1)

Binary user/item Buy incidence over the authorized full historical population and the as-of eligible universe. Each user contributes once per asset irrespective of purchase count. Similarity is distinct co-buyers divided by the square root of the two distinct-buyer counts; self-similarity is zero. A user's candidate score is the sum of similarities to their distinct historically purchased eligible assets. Previously purchased candidates remain allowed. No neighbor-count search, smoothing, count weighting, fitted parameters or score rounding.

Rank descending by score, then distinct historical buyers, then ascending original asset string. Cold users and all-zero scores therefore receive a popularity ranking. Tie handling does not inherit input row order. Similarities and sums have deterministic sorted traversal; presentation permutations leave original-asset recommendations unchanged within the tested Python runtime. Cross-platform floating point identity is not claimed.

Fit rejects every event on/after cutoff before ignoring ineligible assets. Canonical binary-history SHA-256 binds cutoff, eligible universe and incidence. It does NOT replace raw source hashes, transaction preprocessing receipts, candidate inventories or execution provenance. Model dictionaries are read-only.

## API and verification

```powershell
python -B -m unittest individual.xiayuqi.cpu_track_a.test_item_cf -v
```

`fit(Purchase records, eligible_assets, cutoff=...)` requires an upstream audited Buy-only reader: exact-row deduplication, negative transaction-ID exclusion, canonical IDs, as-of metadata/positive-price eligibility, and chronological cohort/history must match the agreed protocol. This module does not load source CSVs or labels, or assert that those upstream checks happened.

`model.rank(user_id, ordered_candidates)` requires exactly 50 unique eligible original assets and returns ten scored assets. Smaller explicit sizes are supported for unit tests. Do not mix candidate generators or claim a same-pool comparison if any pool member differs.

Complexity is proportional to the sum of squared distinct per-user history lengths for pair construction, with at most U(U-1)/2 eligible-asset pair keys. No real-data runtime or peak-memory claim has been measured.

See `docs/cpu-track-a-matched-protocol-proposal.md` before connecting real data. Scores, buyer counts and original IDs are private user-level features; never publish them in this PR.

## Input-only bridge follow-up

Proposed input bridge and manifest validation now exist in `input_bridge.py`, with invented-only tests in `test_input_bridge.py`. See `docs/cpu-track-a-input-manifest-contract.md` for source gates, exact field/sequence/hash rules and limitations. The whole CPU suite passes 32/32 synthetic tests. This is a preparation API, not a real-data scoring or inference runner. No real dataset has been processed by it. The original algorithm above is unchanged.

## CPU reference preparation (6 December)

`cpu_references.py` prepares restricted Latest Buy (primary), Item-CF and existing Control (exploratory) on the same sealed pools. Control categories/features and reference rankings are kept out of the prompt payload. Full synthetic suite: 40/40 PASS. `synthetic_compatibility.py` additionally compares pinned G0/G1 pure functions on 12 invented cases (84 user/pool pairs; 360 checks PASS). It has no dependency on unmerged sources in normal unit tests; the optional compatibility probe requires a separately supplied exact source snapshot. Real-May processing remains gated on joint prompt/selection/feature freeze. See `docs/cpu-track-a-may-source-readiness-2026-12-06.md`.

## Matched ranking/metric preparation

`matched_scoring.py` checks complete same-user/same-pool accepted rankings and computes all/nonempty binary nDCG using full eligible truth. It is not a native-response/mapping/EOS acceptance adapter and has no truth-file or raw CSV reader. Current full suite: 52/52 invented-only tests; `synthetic_metric_crosscheck.py` additionally passes 2,000 checks across 200 cases against the pinned supplied pure scoring functions. See `docs/cpu-track-a-matched-acceptance-checklist.md` for the pending prompt, presentation/alias shortcut, native contract and real-use gates. No real truth or experiment was processed.
