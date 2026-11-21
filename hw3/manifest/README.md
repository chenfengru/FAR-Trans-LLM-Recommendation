# HW3 generalized historical manifest — review-only implementation

**Status:** first implementation for review. The March100/April300 split is still proposed; no real CSV/Windows/Mac cross-runtime parity or model inference was run as part of this PR. This does **not** replace frozen HW2 manifests or claim official benchmark validity.

## Design

- Uses `hw2._yuqi_interfaces.load_implementation('feature_interface_v2')` and its existing confirmed feature-building arithmetic; does **not** independently rewrite category affinity, popularity or six-decimal quantization.
- Uses unchanged teacher `contexts_for` for fixed, ordered CBF Top-50 candidates; no sorting or resorting of the selected 50 rows.
- Users are chosen from **pre-cutoff warm eligibility only**, with deterministic SHA256(`seed:user_id`) ordering; the April run may exclude the exact selected March users through a hash-verified earlier private manifest.
- Explicit `cutoff` and `end_exclusive` dates; March evaluation is `[2021-03-01,2021-04-01)`, April is `[2021-04-01,2021-05-01)`. End date is protocol metadata here; this builder **does not load future relevance or score nDCG**.
- Emits unique private `protocol.json`, `manifest.json`, `contexts.jsonl` and `provenance.json`, with hashes/digests. Only use Git-ignored new output directories. Complete source CSV SHA256s are provenance, never features.

## Suggested commands (after protocol review)

From the repository root, in a fresh interpreter with `PYTHONHASHSEED=0`:

```sh
PYTHONHASHSEED=0 python -B -m unittest discover -s hw3/tests -p 'test_manifest_contract.py' -v

PYTHONHASHSEED=0 python -B -m hw3.manifest.build \
  --data-dir data --cutoff 2021-03-01 --end-exclusive 2021-04-01 \
  --size 100 --selection-seed 42 --output-dir outputs/hw3/march-dev100

shasum -a 256 outputs/hw3/march-dev100/manifest.json

PYTHONHASHSEED=0 python -B -m hw3.manifest.build \
  --data-dir data --cutoff 2021-04-01 --end-exclusive 2021-05-01 \
  --size 300 --selection-seed 42 \
  --exclude-manifest outputs/hw3/march-dev100/manifest.json \
  --exclude-manifest-sha256 <paste-the-exact-sha256-from-above> \
  --output-dir outputs/hw3/april-reserved300
```

Do not run the April command with an invented checksum. Different runs must use **fresh** output directories. Private full manifests may contain real customer and asset IDs and must not be committed, posted to issues or pasted into public summaries.

## Verification and next gates

- Five pure synthetic selection/protocol tests pass in an isolated Python 3.13.5 workspace; remote source/test Git blob hashes match those tested locally.
- The **full builder cannot yet be claimed integrated**: actual repo dependencies, true historical data and the two proposed windows have not been run here.
- Yuqi independently compares Windows ordered Top-50/serialized three-feature payload hashes against the Mac-created outputs for every selected user. Compare **ordered lists**, not only memberships; historical HW2 saw runtime-sensitive CBF order.
- Baselines and deterministic Control must be freshly generated against each approved new-window protocol. This builder only prepares historical inputs; it does not implement the evaluator or Qwen runner.
- The March/April cohort and model budget must be agreed and frozen before later-label access or full A0/A1 inference. No protocol changes based on nDCG or observed output validity.
