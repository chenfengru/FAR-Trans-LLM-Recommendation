# July200 weak-fusion exploratory results - 12 December 2026

Exactly one authorized six-cell batch completed at source `dbe1c51e454ec9de46f613e89b4d412905f2f42f`. This report packages saved results; it does not rerun scoring. The actual twelve-artifact loader, permit, worker and supervisor completed successfully for this batch on Windows/Python 3.13.14. Linux remains untested and Mac unsupported.

Authorization: [Chen execution approval](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/55#issuecomment-7653670755); [targeted source review](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/55#issuecomment-7653565155).

## Complete results

Fixed July200 cohort: all 200 users, including 162 empty-truth zeros; 38 nonempty users are secondary. Full eligible-universe IDCG is used. Cached CPU mean = 0.08354799588045124; cached H3 mean = 0.08338273878019246.

| Cell | All 200 nDCG@10 | Nonempty 38 | Delta CPU [95% CI] | Delta H3 [95% CI] |
|---|---:|---:|---|---|
| K3_A1_10 | 0.084984800235 | 0.447288422287 | 0.001436804354 [0.000169385913, 0.003223923805] | 0.001602061454 [-0.003775240794, 0.007359136153] |
| K3_A1_4 | 0.084434047044 | 0.444389721286 | 0.000886051164 [-0.001029498047, 0.003015483646] | 0.001051308264 [-0.003889433356, 0.006062325271] |
| K5_A1_4 | 0.084524394021 | 0.444865231692 | 0.000976398141 [-0.000954795022, 0.003302568711] | 0.001141655241 [-0.004012641154, 0.006603899870] |
| K5_A1_2 | 0.085207176206 | 0.448458822135 | 0.001659180325 [-0.002740131309, 0.006398104567] | 0.001824437425 [-0.000672711681, 0.006017178236] |
| K7_A1_4 | 0.084396826375 | 0.444193823025 | 0.000848830494 [-0.001020973951, 0.003137626972] | 0.001014087595 [-0.004184360599, 0.006484133029] |
| K7_A1_2 | 0.083576152616 | 0.439874487455 | 0.000028156736 [-0.003670447611, 0.003335436931] | 0.000193413836 [-0.004517819283, 0.005282403792] |

All six observed means exceed the cached CPU mean. Only the K3/alpha=1/10 CPU interval excludes zero; the other CPU intervals and all H3 intervals include zero. These are pointwise, unadjusted exploratory intervals on previously exposed development data, using one shared 10,000-draw user bootstrap (seed 20261209) for 12 contrasts. No significance, equivalence, winner-selection or final-method claim follows. Full-precision results are in the linked REPORT.json.

CPU comparisons are primary exploratory. H3 comparisons are secondary: Chen explicitly accepted the currently pinned cache with limited provenance, not retroactive historical per-user authentication. No reference rankings were rebuilt to fill that gap.

## Saved-list attribution and independent checks

| Cell | Order changes | Membership changes | New members | Mean CPU overlap | CPU + / - / tie | H3 + / - / tie |
|---|---:|---:|---:|---:|---|---|
| K3_A1_10 | 185 | 100 | 103 | 9.485 | 7 / 0 / 193 | 6 / 6 / 188 |
| K3_A1_4 | 196 | 161 | 244 | 8.78 | 8 / 3 / 189 | 5 / 4 / 191 |
| K5_A1_4 | 190 | 161 | 244 | 8.78 | 6 / 2 / 192 | 4 / 7 / 189 |
| K5_A1_2 | 197 | 191 | 467 | 7.665 | 9 / 3 / 188 | 2 / 5 / 193 |
| K7_A1_4 | 176 | 159 | 232 | 8.84 | 6 / 2 / 192 | 4 / 8 / 188 |
| K7_A1_2 | 196 | 189 | 350 | 8.25 | 7 / 3 / 190 | 2 / 8 / 190 |

Every cell preserved its CPU protected prefix for 200/200 users and had zero fallbacks. Independent saved-list audit reconciled order/membership changes, new members, overlaps, protected prefixes, saved-score means and paired directions. All 648 cached empty-user values and all 972 new empty-user values are exactly zero. Saved evidence verification passed. This audit made zero additional fusion/scoring/bootstrap calls; bootstrap intervals were not independently reconstructed.

## Execution and scope

One batch produced 1,200 Top10 lists and 1,200 nDCG evaluations, six score vectors and one shared bootstrap. Supervisor elapsed 2.5976263000047766 seconds; peak observed child RSS 85,676,032 bytes (not total process-tree memory); child exit 0 with termination confirmed and no termination actions. Parent elapsed 3.422884100000374 seconds. All four stages completed under the agreed 60/30/120/30-second phase caps, 240-second wall cap, one-thread and 1 GiB child-RSS budget. No retries, resume, cap relaxation or repair occurred. STAGES.json and SUPERVISION.json retain exact measurements.

No model fitting/prediction, LLM/tokenizer execution, Official433 labels or official evaluator calls occurred. The complete existing Official433 audit seal is unchanged. Frozen final CSV SHA-256 remains `847c202a71e7270baa0fd2fb8b30cd78b38cdf73f3c55eb507f49686b2bd6eac`; its previously scored result is not replaced. No merge or teacher submission is performed here.

## Reproducibility and provenance

The executed launcher and post-audit source are preserved in [the evidence directory](scoring-provenance/july200-weak-fusion-results-20261212/). Private absolute commands, input bindings, predictions, truth, native records and user-level scores remain local. The reviewed package provides execution CLI documentation; the one-use launcher must not be rerun. Original implementation evidence remains 18/18 synthetic tests; this batch adds one successful real twelve-artifact pipeline execution, not cross-platform validation.

| Binding | SHA-256 |
|---|---|
| Source digest | `304310498b04863eddbf9a42ae987cba25fab225b17a97422f8361491073e01a` |
| Protocol JSON | `d876c542cdc93a332000b6ef1fa5fe223dd81ea688e70ab01f7e12d5c22332a9` |
| Private input bindings | `02b8311558e7224e4107b4603be6c6b45d5bb00ce62fb3093826581aa997db3f` |
| Accepted current cache | `412dbf8f572a97904fd83013b876ddff563bfdbd76e4b45b9c5ba04e521a542c` |
| Cache consistency receipt | `d8285ada6b30e838bbdb485b62380abb8b675b0680d8312e5e90586a5f55be3c` |
| Run inventory | `5073248d3e4178350b4bc9ee2d5ebdfdb6aacc4a8759aefa8628d7b05ceafb7a` |
| Aggregate report | `d2f516b8d38fb7ee9d9d98350fcca8576ebeff4e14856a9669d4fc29b1743e8f` |
| Private results | `aa16f9ad4069a70a6db5dfce8ed6ac3c07c68f63401dfd9354b6c3364e6b2faa` |
| Permit | `38aa07f0bd9c7f5b3b00c0c98af4b1e187a55622e9355d6f02aef6310b80a56d` |
| Supervision | `c8ba3834a6a0c2c95fce6208f84eb25f88cee52d15a8ed08a3d6d05eb579af05` |
| Stages | `19f7a87675ad3da2d1317a5489a413e39dc0df7966d45edea7ae8e41b9e7b1c1` |
| Independent post-audit | `a3253e2e8ea15ec4a42921de0ee6ce608035e34cca5b0a786afe6db196a039ef` |

The material inventory seals shareable evidence bytes, separate from the private run inventory. AI assistance was used for implementation, execution, audit and reporting; the listed sources, receipts and limitations describe the evidence boundary.
