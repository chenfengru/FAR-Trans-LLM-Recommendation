# Session 3 independent builder and cross-runtime validation

**Review-only evidence, 21 November 2026. Windows cross-runtime parity fails;
Mac cross-platform parity is pending. No protocol or accepted pools frozen.**

**23 November handoff update:** the complete original Windows 3.10.11 envelope
was located, privately released and round-trip byte-verified without regeneration.
See [the dated receipt and evidence classification](session3-provenance-handoff-20261123.md).
Recipient confirmation and strict source/full cross-platform comparison remain
pending; the earlier dated findings below are retained as historical evidence.

## Outcome

The separate independent historical builder agrees with PR #16 for **all 400
users within each tested runtime**, including exact ordered pools and canonical
serialized features. Selection and retained historical data agree with PR #15.
Python 3.10.11 and 3.13.14 are **not interchangeable** for candidate generation:

| Exact equality across Python versions | March100 | April300 |
| --- | ---: | ---: |
| Selected users and their order | 100/100 | 300/300 |
| Eligible asset universe | 757/757 | 763/763 |
| Per-user candidate membership | 100/100 | 300/300 |
| Complete ordered Top-50 pool | **95/100** | **290/300** |
| Serialized feature rows in original candidate order | **95/100** | **290/300** |
| Feature values after asset-keyed diagnostic alignment | 100/100 | 300/300 |
| Ordering-only mismatches | 5 | 10 |
| Candidate-membership mismatches | 0 | 0 |
| Common-asset numerical feature differences | 0 | 0 |

All 20,000 candidate rows per runtime were compared, not a sample of prefixes.
The feature arrays differ only where the candidate order differs; equality of
asset-keyed diagnostic views does **not** establish serialized payload parity.
The comparator exits **1** for this measured mismatch, rather than converting it
to a pass. No pools were sorted, substituted, or assigned replacement hashes.

Full sanitized counts, environment versions and **complete cohort hashes**:
[`session3-runtime-parity.json`](session3-runtime-parity.json).
Numerical investigation: [`session3-numerical-diagnosis.json`](session3-numerical-diagnosis.json).
Per-user hashes, binary64 retrieval values, token iterations and first-difference
IDs/positions/feature rows are retained privately in ignored outputs.

## Sources and isolation

Read latest bodies, discussions, reviews and inline-comment endpoints for
[PR #14](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/14),
[PR #15](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/15), and
[PR #16](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/16).
Review lists/inline comments were empty. PR #15's two follow-ups request these
two engineering gates. PR #14's updated alias and prompt adapter code and tests
were read/tested separately. The builder source and README in PR #16 were read
and tested in their own unmodified detached worktree.

| Source | Pinned revision |
| --- | --- |
| Latest main / independent branch base | `70a323e` |
| PR #14 adapter/scaffold | `9674fdef6b9de62d5cc561f628b83a076eb91a26` |
| PR #15 audit | `dbc45b0e1fac22927114b8aee1d98ba265c21772` |
| PR #16 generalized builder | `ef63dd5e9a5d11fba93cc163f8a7cde9ebbde03e` |

The branch adds only `individual/xiayuqi/hw3/` and sanitized documents. Session 2
sources, manifests, results, course files and existing local changes/reports are
preserved. Existing PRs were not merged or edited. Reference worktrees remained
unmodified; runtime artifacts go under ignored `outputs/`.

Both runs used the same four local CSV files, byte for byte:

| CSV | SHA-256 |
| --- | --- |
| transactions.csv | `49e88efa8845bb8d486622eac8f12c701f83dc4602e9d240cc5af14a8290264b` |
| asset_information.csv | `0eaceaa9611d97b87d1d43b57fbce94aedc523f43097280275d86bcd1cf80965` |
| customer_information.csv | `24ac856b665cf8ff46d86aee8ae7acf2a93636975be68b8fa63efa59e6adcc23` |
| close_prices.csv | `246a680d0b48c3c61267e80c602bb4214626540d520eea5b21a75135d769ef3c` |

Unchanged Starter source-byte SHA-256:
`c543ff1278cc232bdc815786f56086cb27d15a0b10c7a0335b011554c55eac2a`.
PR #16 builder source-byte SHA-256:
`1cc17b62cb363525472ceea67c52ff521d3c0736b5da66aea34a6e119f3baca4`.
Private run summaries record byte hashes for the audit, interface loader, feature
dependencies and all four new runtime tools as well. The runner requires clean,
exact pinned reference/audit revisions; the comparator requires identical source
hash maps before making any numerical claim. A different checkout's line endings
can produce different source-byte hashes: resolve that preflight difference with
an explicit byte-identical source export, never relabel it as payload parity or
silently normalize source/artifact hashes.

## Independent construction and PR #15/#16 comparison

`independent_builder.py` independently implements historical eligibility,
deduplication, user selection, category ambiguity and feature arithmetic. Only
the unchanged teacher CBF retrieval/token/order helpers are shared. It does not
call the existing feature arithmetic or `Starter.load_data` (which also builds
future truth). PR #16 is separately executed using its existing confirmed-policy
feature interface. Sharing the candidate retrieval implementation is intentional;
this checks integration/runtime effects, not a second CBF mathematical derivation.

- Latest metadata/profile snapshot and positive closes must be strictly before T.
  Eligible assets have metadata plus an earlier positive close. Negative initial
  position IDs, exact duplicate rows, Sells and ineligible assets do not enter Buy
  history. Future transaction fields are skipped before ID/type interpretation.
- PR #15 and the independent builder produce exactly the same as-of asset/profile
  rows, retained Buy counters and eligible warm user sets in each runtime.
- March100 = first 100 seed-42 SHA256(`42:user_id`) users at March 1.
  April300 = first 300 April 1 users after excluding **only** the selected March100.
  No future user eligibility, labels, scores or LLM validity determine membership.
- The **same pinned private PR #15 selection file** was supplied to both runs,
  SHA-256 `c6fa0038734963832fece14d122fef9a170442c2161e98494362c3cf062c2aa1`.
  Each independent build and PR #16's independently regenerated selection must
  equal its exact ordered lists, or the run fails. PR #16 lacks a user-list CLI;
  its deterministic selection is asserted equal, never monkeypatched/replaced.
- Windows are exactly March `[2021-03-01,2021-04-01)` (31 days) and April
  `[2021-04-01,2021-05-01)` (30 days). April excludes 100 March users; selected
  user overlap is zero. End dates are metadata only at this historical stage.
- Uncapped prior Buy counts; category affinity uses all retained Buys in its
  denominator, including unknown categories/repeats; latest conflicting/missing
  categories have zero affinity, without older/future backfill. Distinct buyers
  across all historical users determine popularity, normalized by each pool max.
- Independent ratios use high-precision Decimal/ROUND_HALF_EVEN to six decimals;
  PR #16 reuses exact rational rounding. Canonical JSON is UTF-8, sorted keys,
  compact separators, finite JSON numbers, and one LF. Exact per-user entries,
  not formatted/display-rounded tables, were compared. Every feature value matched.
- Audit-owned `NaT` missing-string handling differs from the confirmed feature
  policy's missing-token list in principle; this dataset's compared histories and
  pools have no affected category values. The independent builder follows the
  confirmed feature policy, not an expanded unapproved missing-token convention.

The reference builder's June-only **HW2 load gates were not bypassed or modified**.
Its new `build_window` path legitimately calls generic feature arithmetic and
validation. Entire manifest files need not hash alike between independent and
reference formats: their metadata schemas differ. Shared ordered feature entries
and candidate/user digests match exactly within each runtime.

## Why Python versions differ

Both are 64-bit CPython on Windows 10 build 19045, `PYTHONHASHSEED=0`, fresh processes:

- 3.10.11: MSC v.1929, hash algorithm **siphash24**.
- 3.13.14: MSC v.1944, hash algorithm **siphash13**.

Seed 0 fixes hash randomization within a runtime; it does not fix hash algorithms
across Python versions. Teacher `content_scores` iterates `set(values)` when
building sparse vectors. Token iteration differs for **753/757 March assets** and
**759/763 April assets**. That changes floating addition order and profile insertion
order. Float `sum` also changed: the recorded cancellation probe is 0.0 in 3.10
versus 1.0 in 3.13. Thus nominally tied/near-tied CBF similarities can change their
binary64 ordering before teacher's unchanged `(-value, asset_id)` ordering rule.

Intermediate retrieval values differ for 43 March users (5,493 asset values) and
124 April users (12,673 asset values). These are candidate-generation numerical
diagnostics, **not recommendation outcome scores** or a model/alias effect.

The investigation copied only the function object and its global lookup table
for a **diagnostic counterfactual** on 3.13, leaving teacher source/module globals
and all saved artifacts untouched:

| Diagnostic behavior on 3.13 | March users: all 3.10 values / pools match | April users: all 3.10 values / pools match |
| --- | ---: | ---: |
| Sequential sum only | 62 / 95 | 215 / 288 |
| Saved 3.10 token iteration only | 57 / 95 | 176 / 290 |
| Both sequential sum + saved 3.10 token iteration | **100 / 100** | **300 / 300** |

Both substitutions reproduce every old retrieval value bit-for-bit, not merely
the 15 differing pool orders. Repeating the unchanged 3.13 path matches all saved
3.13 values as well. The diagnostic does **not** generate accepted replacement
pools, manifests or hashes. Tests separately demonstrate a synthetic near-tie
order reversal from summation, token-iteration sensitivity, and comparator
non-mutation. The mismatch is fully explained for these inputs; it is not a proof
of invariance for every runtime, platform or future dataset.

**Proposed resolution, not a freeze:** use unmodified instructor retrieval under
explicit **CPython 3.10.11 + `PYTHONHASHSEED=0`** as the candidate authority, consistent with
the historical Mac HW2 runtime. First compare Chen's actual Mac 3.10 artifacts,
then agree and seal one ordered input set for both A0/A1 arms. Keep 3.13 outputs
and their original mismatch hashes as audit evidence. Do not sort near ties,
round CBF similarities, switch to a different summation in production, or weaken
pool validation to membership equality. Any future algorithm change needs its own
reviewed protocol; none is made here.

The three seed settings have different roles and are not interchangeable:

| Setting | Role | Status |
| --- | --- | --- |
| `PYTHONHASHSEED=0` | Interpreter hash randomization, set iteration and numerical retrieval reproducibility; set before launching Python | Used in both completed Windows runs; request the same for Mac |
| Selection seed **42** | Explicit SHA256(`42:user_id`) cohort ordering; April excludes the selected March users | Used for the checksum-pinned March100/April300 lists |
| A1 seed **3101** | Alias-to-asset label permutation after candidate rows/features are fixed | Proposed for later A0/A1 work; not used in this input comparison |

No generation seed or model setting is decided by these input-audit seeds.

## Private-output policy clarification

PR #16 correctly rejects existing output directories and unignored destinations
inside its repository. Its inherited `preflight_private_paths` **intentionally
permits explicitly selected external targets**: its docstring states “Explicit
external selections remain allowed,” and its path checks distinguish an explicit
external destination from a repository path escaping through a link. PR #16 calls
that helper unchanged. The existing synthetic integration test confirms this
documented allowance, not an output-guard defect. An external destination's lack
of a Git-ignore rule alone is not evidence of a bug or unsafe publication.

The independent runner requires resolved output paths to stay inside its own
worktree, be Git-ignored and untracked, and be absent; exclusive writes prevent
overwriting prior artifacts. Reference outputs in the real validation were also
placed beneath this guarded ignored directory. No real artifact used the external
allowance. This is a deliberately stricter boundary for this audit, not a required
change to PR #16. Its README's ignored-output guidance could mention the inherited
explicit-external option for clarity; that wording difference is not a demonstrated
functional defect or a blocking acceptance finding. The original report/PR body
overstated this behavior as a gap; this update corrects that classification.
Its exclusion checksum/earlier-cutoff guards pass synthetic CLI tests, including a
successful exact-user exclusion. A hash authenticates bytes against a provided
pin; it alone does not prove the prior manifest came from an approved selection.
The independent runner additionally checks the pinned selected lists and sources.

## Verification and executable tools

All tests are standard-library synthetic tests; no dependencies/model packages needed.

| Suite | 3.10.11 | 3.13.14 |
| --- | ---: | ---: |
| New independent + PR #16 source-backed integration tests | **17 passed** | **17 passed** |
| PR #16 original contract tests, unmodified detached checkout | **5 passed** | **5 passed** |
| PR #14 original alias/prompt-adapter tests, separate detached checkout | **16 passed** | **16 passed** |

The 17 tests cover full source-backed feature/pool agreement, future-row physical
absence/mutation (including malformed future fields), duplicate/negative-ID/Sell
handling, uncapped counts, unknown-category denominator/no backfill, half-even
rounding, selection exclusions/insufficient users, source and summary pin refusal,
ordered-versus-membership/feature differences, private guards and both numerical
regressions. PR #14's deterministic-control test uses synthetic inputs only.

Runtime artifacts are under ignored `outputs/pinned310/`, `outputs/pinned313/`
and `outputs/comparison-final/` in the separate validation worktree. Earlier trials
were preserved under different output names. Final private summary SHA-256s:

- 3.10: `ca8a57ec3689f1e34f3f67132246b7ec242c65c37af9e6fd1702bc532a57ff91`
- 3.13: `d0868917ec3d9b1702ace66bca66d71f19f7e5fb7b7cf983ae2ca382d958dc1c`

See [`individual/xiayuqi/hw3/README.md`](../individual/xiayuqi/hw3/README.md)
for reproducible commands and private artifact schema. The comparator verifies
pinned summaries, actual bundle/fingerprint bytes, reference file seals and
protocol hashes before comparing. Exit 0 = exact parity, 1 = measured mismatch,
2 = refused/incomplete inputs. First differences are never printed publicly.

## Chen's Mac handoff — pending, not claimed

No March/April Mac manifests, private selected-list handoff or Mac run summaries
were supplied with PR #16 or found in the available workspace. Existing HW2
publications are historical evidence, not substitutes for new-window Mac outputs.
Windows 3.10 versus Windows 3.13 **cannot establish Mac versus Windows parity**.

### Follow-up status (21 November 2026)

Re-read PR #15's two comments and the current bodies, review lists and inline-comment
endpoints for PRs #15–#17. At the start of this follow-up, PRs #16 and #17 had no
discussion/review/inline handoff; their heads were `ef63dd5` and `a1055d2` at this recheck. There is no new
joint runtime decision. Available ignored outputs contain only the previously
recorded Windows trials/comparison. The original workspace has no supplied
March/April Mac artifact directory. This checks available handoff locations; it
does not claim access to Chen's machine or private channels.

One specific [handoff request was posted on PR #17](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/17#issuecomment-7051751064)
with the required private files, fresh-process command and exact known
input/checksum pins. No previous
synthetic suite, full Windows build or numerical comparison was repeated for this
documentation-only follow-up. The measured results and saved artifacts above are
unchanged. **Mac–Windows parity remains pending**, not failed or confirmed.

Required private handoff from Chen:

1. Exact approved source commits plus Git blob IDs/raw source-byte hashes for
   Starter, PR #16 builder, interface loader and feature dependencies. Resolve any
   CRLF/LF source mismatch before numerical comparison; never replace a saved hash.
2. All four CSV SHA-256s above, same exact seed-42 ordered March100/April300 lists
   and exclusion set, with the original selected-list checksum (transferred via a
   private channel, not an issue/PR attachment).
3. Full CPython version/build, OS, CPU architecture, `sys.hash_info.algorithm`,
   seed-0 fresh-process command, stdlib/math/runtime details and source pin map.
4. Per-window **protocol.json, manifest.json, contexts.jsonl, provenance.json** with
   independent byte checksums; cutoff and exact exclusive end; unchanged ordered
   pools and six-decimal feature rows. No future labels or scores in this handoff.
5. Canonical per-user and cohort ordered-pool/feature fingerprints. For the supplied
   comparison CLI, run `validate_builders.py` on Mac with byte-identical sources
   and the pinned private selection file; send its complete private output plus
   an independently communicated `summary.json` checksum. This also captures the
   token-order/hex evidence needed to diagnose discrepancies.

After checksum/source preflight, `compare_environments.py` can compare that Mac
run against Windows 3.10 with the same strict ordered-payload checks. If only the
four PR #16 files are supplied initially, independently validate their checksums
and compare the extracted protocol/manifest via `independent_builder.compare`;
request the complete wrapper envelope before claiming complete reproducibility.
Do not fabricate missing provenance or recalculate a pin to make it pass.

## Remaining decisions

- Agree authoritative runtime and Mac ordered-pool parity; the cross-runtime
  candidate reproducibility gate has a documented mismatch, not a zero-mismatch exit.
- Jointly confirm the proposed CPython 3.10.11 / `PYTHONHASHSEED=0` input authority
  after the Mac handoff; retain selection seed 42 separately from proposed A1 seed 3101.
- Approve the handoff contract. Explicit external output is intentional in the
  inherited PR #16 checker and is not a defect solely because it is outside Git-ignore.
- Team/instructor approval of split, sample sizes, seeds and call budget remains
  outstanding. This adds input-audit artifacts, not a frozen experimental protocol.
- April retains the limited historical-holdout interpretation documented in PR #15;
  it is not certified pristine of all Session 2 exposure. Official final data remain
  reserved. Positive counts, relevance recall and all outcome metrics remain unmeasured.

AI assisted code, synthetic tests, numerical investigation and drafting. These are
actual executed input-reproducibility checks, not model experiments. No real future
truth was materialized/inspected, no new recommendation scores calculated, no model
run and no PR merged.
