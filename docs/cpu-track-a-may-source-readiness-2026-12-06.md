# May CPU/input source readiness — 6 December 2026

**Completed: source and synthetic preparation. Not completed: real-May bridge validation or scoring.**

Chen confirmed in PR #43 that the original window is **[2021-05-01, 2021-06-30)**, 60 days, June 30 excluded. The July 1 endpoint was a typo and is superseded. No need to ask the same date question again.

The same comment explicitly requires the bridge to remain **source/synthetic-only** until the full prompt, selection and feature contract is jointly approved and applicable execution gates are checked. This follow-up respects that scope; it does not claim that actual May records were loaded.

## CPU references ready in source

`individual/xiayuqi/cpu_track_a/cpu_references.py` prepares:

1. **Primary: restricted Latest Buy** on the exact sealed Recent-Buy50.
2. **Exploratory: binary Item-CF**, using the full authorized pre-cutoff population even when evaluation users are a subset.
3. **Exploratory: existing three-feature Control**, with exact G1 category handling, rational half-even six-decimal quantization, pool-relative popularity normalization and original candidate-index tie handling.

Control category rows have a separate source-pinned, date-gated reader. Same-time conflicting categories become unknown. Unknown categories remain in the full historical count denominator. The adapter calls the existing main-branch integer scorer, verifying its source after explicitly normalizing CRLF to LF against bd530100271e4f7f3f46f8646b0e2f2fe068fff6c895b278a5d02e00700fde0b; actual raw source hash is recorded separately.

Reference outputs and their Control feature rows are a sealed **sidecar**, never added to the LLM prompt payload. Category information and Item-CF population information are not claimed to be present in Chen's minimal LLM feature view. No new baseline is added beyond the three already assigned.

The preparation API requires reconstruction validation of the input bundle with an externally trusted manifest pin. Its result binds input manifest, raw source pins, category-row hash, CF binary-history hash, scorer/raw/LF source hashes, implementation hashes, per-user ordered-pool hashes, Control feature hashes and all three original-asset Top10s. It accepts no label/evaluation-window argument. These are preparation functions, not a real-data execution CLI or an automatic scoring pipeline.

## Evidence obtained

- **40/40 invented-only unit tests PASS**, Windows/Python 3.13.14, 0.285 seconds: eight new CPU-reference tests plus the prior 32 bridge/CF tests.
- New tests cover hand-calculated Control features/rank, exact half-even cases, unknown/conflicting metadata, source/category cutoff gates, same-pool Top10 coverage, subset-invariant population CF, input immutability and rejection of changed scorer or manifest pins.
- **12 additional deterministic synthetic compatibility cases**, 84 synthetic user/pool pairs, **360 checks PASS** against the exact previously reviewed G0/G1 source bytes.
- Compatibility checks compare population popularity, category resolution, ordered Recent-Buy50, restricted Latest Buy, canonical three-feature bytes and Control Top10. Only named pure functions are compiled from the pin-verified source; no legacy snapshot, truth/evaluator, data reader or main routine is executed.
- `synthetic_compatibility.py` is the reusable source-only probe. It reads four fixed .py files from a separately supplied source snapshot; no ignored source snapshot or private material is uploaded. Pin mismatch fails closed.

### Pure-function reference pins

| File | Raw SHA-256 |
| --- | --- |
| G0 audit.py | d08a07faf3314df49df559096c86b76162fa8f2c4325e951abde3919e175cc8c |
| G1 audit.py | 348cc8154f6480f9024f1c55ca1df676110246189a508d9b8d4ffbb765e56c85 |
| Supplied starter.py | c19b21adeb824737d09835fb5b8818e2d310fee83e5af909eaf8897ea1705b24 |
| Existing Control scoring.py | bd530100271e4f7f3f46f8646b0e2f2fe068fff6c895b278a5d02e00700fde0b |

```powershell
python -B -m unittest individual.xiayuqi.cpu_track_a.test_cpu_references individual.xiayuqi.cpu_track_a.test_input_bridge individual.xiayuqi.cpu_track_a.test_item_cf -v
```

Source compatibility probe: import `run` from `individual.xiayuqi.cpu_track_a.synthetic_compatibility` and supply a directory containing those four exact relative source paths. It only creates temporary invented CSVs through the synthetic fixture helpers.

## What this does not establish

No real CSV, May user/cohort/pool/feature manifest, real reference predictions or labels were read/generated. Therefore the original expected 10,178 warm users/764 assets and historical source/cohort/universe hashes have NOT been newly reproduced from real records. Original G0/G1 aggregates contain no per-user pool seal. Synthetic function equality is not a real-May manifest acceptance or historical metric replay.

No new nDCG, model training/inference, official Final rerun or sampling occurred. Frozen A0/April300/G0/G1 and the original source proposals remain unchanged.

## Next ownership

Chen: exact prompt feature serialization, sequence view/cap/ties, alias/presentation mapping, outcome-blind sample, Qwen3-4B model/template/decoding and call/token/time budget; synthetic-only timing preflight.

Yuqi: review those contracts, then after joint freeze execute the authorized real input-only bridge and compare source/cohort/universe/ordered-pool/features, prepare the same-user CPU outputs, and later independently accept/score new LLM outputs under the frozen protocol. Full-May CPU and subset LLM results stay separate unless evaluated on identical users.

No request for repeat permission or deadline clarification is made. AI-assisted implementation and checking disclosed.
