# Historical features and deterministic ranking

**Xia Yuqi:** historical three-feature builder, strict serialized feature contract,
feature-only prompt, ordered comparison digests and private-output safeguards.
**Chen:** deterministic scoring, Starter plugin and frozen control execution.

## Reusable team API and CLI

`features.py` delegates to the unchanged
[`feature_interface_v2.py`](../../individual/xiayuqi/hw2/feature_interface_v2.py).
It preserves the original API signatures, CLI options, errors and serialization.
The original individual entry point remains usable. No feature arithmetic lives
in the team wrapper.

From the repository root, for a **new** local feature build (not a replacement
for any frozen experiment input):

```powershell
$env:PYTHONHASHSEED = "0"
python -B -m hw2.ranking.features build --data-dir <matching-data> --baseline-dir <genuine-seed0-baseline> --output-dir outputs/hw2/new-feature-build
```

`build` consumes a genuine seed-0 baseline. `freeze` independently regenerates
historical contexts against that protocol. Both require a fresh process with
`PYTHONHASHSEED=0` and preserve the 100-user/ordered-50-candidate teaching settings.
Use `digests` to inspect existing original/v2 inputs without rebuilding features:

```powershell
python -B -m hw2.ranking.features digests --manifest <frozen-manifest> --expected-manifest-sha256 <recorded-sha256> --baseline-dir <matching-baseline> --output-dir outputs/hw2/new-digest-audit
```

Python consumers can use:

```python
from hw2.ranking.features import load_manifest, rows_for_user, prompt_for_user

document = load_manifest(manifest_path, recorded_sha256, baseline_dir)
rows = rows_for_user(document, user_id)
prompt = prompt_for_user(document, user_id)
```

`load_manifest` is the **confirmed-v2 metadata** loader, with wire schema 1.
`comparison_digests` / `export_comparison_digests` support original and v2
metadata; the saved-run evaluator and frozen plugin retain their existing legacy
manifest support. Pure `validate_feature_rows` and `build_feature_prompt` are
also exposed, along with `load_baseline`, `validate_document`, policy/digest
constants and `preflight_private_paths`. See
[FEATURE_INTERFACE_V2.md](../../individual/xiayuqi/hw2/FEATURE_INTERFACE_V2.md)
for exact policies and the `fkn-ordered-feature-digest-v1` encoding.

Private in-repository targets, including nonexistent children, must be untracked
and Git-ignored before any writes. Explicit external destinations remain allowed;
existing outputs are refused. Aggregate reports and private per-user audits stay
distinct. The wrappers use the original guards unchanged.

## Existing frozen control integration

`scoring.py` applies `min(prior_buys, 3)/3 + category_affinity + normalized_popularity`
with original-CBF-position tie-breaking. `deterministic_plugin.py` reads the
pinned manifest and exposes `rerank(context, candidate_ids)`. `run_control.py`
and `verify_control.py` implement the existing execution/verification route.
`prepare_local_manifest.py` retains its historical `71c4a59` builder/source pins;
it is not silently redirected to the new team interface.

Preserve the actual frozen Mac manifest, protocol, source hashes, candidate order
and feature values for evaluation. A new build's metadata/hash must not be
substituted into completed inference. Frozen results are published in
[docs/hw2-results/](../../docs/hw2-results/). [Independent Windows saved-run scoring](../../docs/hw2-independent-verification.md)
is complete using the handed-off Mac inputs and Python 3.10.11, with exact
agreement on all six means and published paired statistics. Raw-output replay,
bootstrap recomputation and personal arithmetic verification are not claimed.
See [team evaluation](../evaluation/README.md).
