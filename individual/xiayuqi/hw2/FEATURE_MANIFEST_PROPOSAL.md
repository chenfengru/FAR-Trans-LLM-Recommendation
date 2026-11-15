# Historical feature manifest — proposal for Chen Fengru's review

**Status: proposed, pending team agreement.** This implements explicit rules so
their historical impact is inspectable. It does not turn them into final team
decisions or select them using future-purchase outcomes. No ranking method or
LLM experiment was executed.

## Already-fixed inputs and filters

The frozen local `baseline/protocol.json`, Starter, and current working plan
(`docs/hw2-implementation-plan.md`, §§2–5) specify:

- The same ordered 100 warm users, the same eligible universe, and each user's
  existing ordered CBF top-50 pool. Keep every user; repeat purchases are allowed.
- Prediction cutoff `2021-06-01`: transactions, metadata snapshots and positive
  prices must be strictly earlier. No cutoff-day intraday ordering is assumed.
- Asset eligibility requires as-of metadata and a positive historical close price.
- Buy rows build these features; Sell is neither a negative preference nor a Buy.
- Exclude negative transaction IDs (reconstructed initial positions). Remove only
  exact full-row duplicates; reused IDs across customers remain separate records.
- Repeated Buy rows count repeatedly in history. Popularity counts distinct
  historical buying customers per eligible asset, not transaction volume.
- The plan requires the same feature information for the deterministic and LLM
  ranking arms, with no extra profiles, names, raw histories, dates or labels in
  the feature-only prompt. Numerical/missing-data conventions still need agreement.

The plan itself retains a proposed-status header. It is a design reference;
this document does not claim that every suggested numerical choice was approved.
The feature builder never calls `Starter.load_data()` or constructs its truth
mapping. It uses the historical-only loader and checks saved contexts only to
establish the frozen cohort and candidates. Existing predictions/metrics are
hashed for preservation, not parsed to build or choose feature values.

## Concrete proposals, reasons, and measured historical impact

There are **5,000 user–candidate rows**, 100 users, and 767 eligible assets.
Affected counts below refer to those 5,000 rows unless otherwise stated.

### 1. `prior_asset_buys` representation proposal

Retained strictly earlier Buy-row count for this user and candidate. Preserve the
exact integer, without capping or rounding. The planned control's cap of three
is a later scoring operation, not a feature-loader transformation.

- 228 candidate rows have a nonzero prior count.
- 49 candidate rows have counts greater than three.
- The 100 users have 1,064 retained eligible Buy rows; 49 users have repeated buys.

### 2. Missing/ambiguous category proposal

Use the latest snapshot timestamp strictly before the cutoff for each eligible
asset. Strip whitespace and casefold categories. Treat blank, `Not_Available`,
`nan`, `null`, `none`, `n/a`, or no snapshot as unknown. If rows at that latest
timestamp disagree after this normalization (including known versus missing),
treat the category as ambiguous/unknown. Matching duplicate category values are
unambiguous. Do not fall back to older or future category information.

An unknown candidate category gives affinity zero. Historical buys of unknown
categories contribute to the total Buy denominator but no category numerator.

**Reason:** preserves the fixed pool, avoids hindsight and arbitrary duplicate-row
selection, and does not inflate affinities by renormalizing incomplete history.
This is a feature-category proposal; it does not change Starter CBF retrieval.

**Counts:** 0 candidate rows / 0 selected users need missing-category fallback;
0 selected historical Buy rows have unknown categories. Across the full eligible
universe, 3 assets have missing/ambiguous categories under this stricter lookup,
but none is in these candidate pools or selected histories. Synthetic tests cover
the currently untriggered fallback and duplicate-conflict cases.

### 3. Category-affinity denominator proposal

For a known candidate category, divide the number of this user's retained Buy
rows in that as-of category by **all retained eligible historical Buy rows** for
the user, including repeated buys and unknown-category buys. Include history
outside the 50 candidates. Zero denominator gives affinity zero.

**Reason:** measures the share of observed eligible buying activity in that
category, retains repeat-purchase evidence, and keeps the value independent of
shortlist-specific history truncation.

**Counts:** denominator applies to 100 users / 5,000 rows, using 1,064 Buy rows.
Excluding unknown-category buys instead would change 0 rows / 0 users here.
No user has a zero denominator or no categorized history. All 5,000 rows have
positive affinity. Separately, 30 users have historical buys outside their pool;
this is a history-scope count, not a claim that an alternative denominator would
necessarily change all 30 users' numerical affinities.

### 4. Popularity normalization proposal

Count distinct customers buying each eligible asset across **all retained
historical customers**, not just the selected 100, with the same temporal and
row exclusions. Divide by the largest such count among that user's fixed 50
candidates. An all-zero pool maximum gives zero for every candidate.

**Reason:** preserves the Starter's historical-buyer notion of popularity, avoids
sample-selection dependence in the counts, and gives within-list [0,1] scale
consistent with the working plan's proposed scoring rule.

**Counts:** 10,457 historical buying customers contribute. The global eligible
maximum is 3,662 buyers. Pool versus global-maximum normalization changes
**828 rows / 36 users**, both as exact ratios and after proposed rounding.
There are 0 all-zero pool denominators / 0 rows needing that fallback.

This comparison uses only historical counts; it is not outcome-based tuning.

### 5. Numerical precision proposal

Keep prior counts as integers. Compute affinity/popularity ratios using exact
integer fractions, then round each once to **six decimal places, half even**.
Serialize finite JSON numbers in canonical UTF-8 JSON with sorted object keys,
fixed compact separators, and one terminal newline. Preserve user/list order.
JSON need not display trailing zeroes: `0.5` and `0.500000` represent the same
chosen numerical value. Both consumers load these numbers; neither re-rounds or
recomputes them from source data.

**Reason:** makes rounding explicit, avoids binary-float decisions at ties, bounds
quantization error by 0.0000005, and provides a stable manifest artifact hash.
The scale and rounding mode remain proposals requiring confirmation.

**Counts:** 150 affinity values across 3 users change from their exact rational
value; 3,822 popularity values across all 100 users change. Their union is
**3,830 rows / 100 users**. Counts above refer to actual quantization, not just
cosmetic JSON formatting. Prior counts are unchanged.

## One serialized input for both future ranking methods

`feature_manifest.py` exposes:

```python
read_shared_manifest(path, expected_hash, protocol, pools)
shared_rows(document, user_id)              # future control reads these values
prompt_from_manifest(document, user_id)     # future LLM prompt uses these same values
```

The reader requires the exact manifest SHA-256 and checks protocol, user order,
candidate order, the proposal-rule description, and `feature_prompt.py`'s strict
four-field schema. Neither consumer has a raw-data argument. The check loads
the serialized file independently for each consumer and verifies all 100 prompt
payloads contain exactly the control-facing row values. This is an input-parity
check, not a deterministic-control ranking or LLM run.

The real manifest and per-user diagnostics remain ignored:

```text
individual/xiayuqi/hw2/local/proposed-feature-manifest/manifest.json
individual/xiayuqi/hw2/local/proposed-feature-manifest/per-user-audit.json
```

Manifest SHA-256, identical across three separate command-line runs:

```text
57f5bb35982add551980a11031578c4011eeebf4a03f2417ec5a1327ff02d89c
```

Frozen protocol SHA-256:

```text
7d4a2c42b747dbb058afcfdc62d8339f19242a4c2c72c433f4926684df93ad3f
```

Every manifest explicitly says `proposed_pending_team_agreement` and records the
proposal definitions. If these rules change, preserve this version and use a
new manifest path/hash; do not silently relabel it as a final specification.

## Reproduction and verification results

For draft-PR packaging, the **complete individual test suite was run once**:

```powershell
python -m unittest discover -s individual/xiayuqi/hw2 -p "test_*.py" -v
```

**56 tests passed in 1.501 seconds** (10 coverage, 18 evaluator, 13 manifest,
15 feature-prompt/parser). This run used synthetic fixtures only, did not run
either ranking method, and did not calculate a new nDCG on the real cohort.
The already-generated local manifest was hash-checked without rebuilding it
during PR packaging. Reference source, prompts containing real IDs, the real
manifest, per-user diagnostics and backups are excluded from the commit.

From the current `feature/xiayuqi-session2-feature-manifest` worktree root:

```powershell
python -m unittest discover -s individual/xiayuqi/hw2 -p "test_feature*.py" -v
python individual/xiayuqi/hw2/feature_manifest.py
```

- **28 focused tests passed in 1.124 seconds**: 13 new manifest tests and 15
  feature-prompt/parser tests. This is distinct from the prior 28 coverage/
  evaluator tests; those earlier tests were not relabeled as manifest tests.
- Three separate manifest CLI runs produced the same hash. Last complete run:
  **17.475867 seconds**, including all regeneration and verification steps.
- Each invocation also independently rebuilds the document twice and checks
  canonical bytes and diagnostics match.
- All 100 ordered pools / 5,000 candidate positions match frozen CBF contexts.
- Physical removal of all cutoff-day/later transaction, metadata, profile and
  price rows leaves the manifest bytes/hash, cohort, eligibility and pools unchanged.
- Synthetic tests cover cutoff-day buys and metadata, missing categories,
  conflicting snapshots, repeated/exact-duplicate buys, cross-user transaction IDs,
  negative IDs, Sells, missing metadata/prices, zero denominators, distinct-buyer
  popularity, half-even ties, serialization hashes, and changed candidate order.
- All feature rows pass `feature_prompt.py`, and both serialized consumer views
  expose the same numerical values. No baseline output was modified.

Full-source hashes are checked only as provenance. Data scans discard records
at/after the cutoff before extracting their Buy/asset/customer information for
features. No future-purchase truth mapping is ever constructed, no nDCG is
computed, and no existing future-label results select these proposals.

## Concise decision request to Chen Fengru

Please confirm or revise before a real comparison:

1. **Category gaps/conflicts:** unknown category -> zero candidate affinity, no
   backfill, unknown history stays in denominator; no selected-row effect here.
2. **Affinity denominator:** all retained eligible Buy rows including repeats and
   off-shortlist history, not just known-category rows or shortlisted buys.
3. **Popularity:** all-customer distinct buyers, normalized by the fixed pool's
   maximum, with zero for an all-zero pool; affects 828 rows versus global scaling.
4. **Precision:** exact integer counts; six-decimal half-even ratio quantization
   once before serialization; changes 3,830 rows. Both rankers must load this
   shared file/hash without independent recomputation.

The AI agent performed the builds and tests. Personal verification and team
approval remain pending. No deterministic-control or LLM run, and no new nDCG
calculation on the real cohort, occurred in this feature-policy work. Synthetic
arithmetic/parser tests are not recommendation experiments.
