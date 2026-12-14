# Valid Lists, Unstable Choices
## Testing Constrained LLM Reranking on FAR-Trans

**Fengru Chen and Yuqi Xia · HSE University · LLM4Rec**

Can a financial recommender produce a valid top-ten list on every request and still change its choices when the same assets receive different names? We tested this with Qwen3-4B on FAR-Trans and separately measured whether adding its rankings to LightGBM improved purchase prediction.

**Constrained decoding produced 210 valid lists in 210 diagnostic calls.** After we reassigned identifiers, the lists shared only 4.23 of 10 assets on average. In a separate evaluation of 433 active buyers, adding the LLM lowered observed nDCG@10 by 2.73%.

[Run the demo](#quickstart) · [Evaluation protocol](docs/scoring-provenance/official433-20261211/protocol.json) · [Reproduction guide](reproduction/QUICKSTART.md) · [Project history](PROJECT_HISTORY.md)

![May validity rose from 52.38% to 100%, with about four shared assets out of ten under perturbations. September H3 nDCG@10 fell 2.73% relative to LightGBM.](docs/figures/far-trans-results.svg)

## Quickstart

From the repository root, use Python 3.10+ for the synthetic demo and its tests. Neither command needs private rankings, a model download or access to the evaluator.

```bash
python -B -m reproduction.run demo
python -B -m unittest reproduction.test_run -v
```

The demo combines invented rankings for one user and produces ten recommendations. For the broader test suite, install the [CPU dependencies](reproduction/requirements-cpu.txt) in a separate environment and run `python -B -m reproduction.check_cpu`. The [platform guide](reproduction/QUICKSTART.md) explains the macOS and Windows/Linux test profiles.

## How the recommender works

![Recent-Buy50 supplies both LightGBM and Qwen3-4B. H3 preserves the first three LightGBM positions and fuses ranks for positions 4–10.](docs/figures/h3-pipeline.svg)

1. **Retrieve 50 assets.** Recent-Buy50 takes distinct recent purchases first and fills remaining positions by historical buyer popularity. Repeat purchases are eligible.
2. **Rank the same candidates twice.** LightGBM LambdaRank uses ten historical features. Qwen3-4B (4-bit MLX) receives user history and anonymized candidates without the learned LightGBM order.
3. **Build the final list.** [H3 fusion](individual/xiayuqi/cpu_track_a/fusion.py) preserves the first three LightGBM choices. It fills seven positions with weighted reciprocal rank fusion using offset 10, LightGBM weight 1 and LLM weight 0.5. Only assets in the LLM top ten receive an LLM contribution.

## Does the LLM improve purchase prediction?

The [Official433 protocol](docs/scoring-provenance/official433-20261211/protocol.json) uses 785 eligible assets. Features precede 1 September 2021. Targets cover 1 September through 30 October inclusive. Both systems use the same users and candidate pools. Purchases outside the retrieved pool still count toward ideal DCG.

| Method | Mean nDCG@10 | Difference from LightGBM |
| --- | ---: | ---: |
| LightGBM alone | 0.5218147153 | — |
| **H3 · final team method** | **0.5075583081** | **−0.0142564072** |

All 433 LLM responses passed validation without fallback. H3 changed top-ten membership for 390 buyers and changed only the order for 37. Six lists stayed identical. The score difference is descriptive. We did not evaluate a standalone LLM on this cohort.

The supplied Latest Buy reference scored 0.5017324973. Both systems exceeded it, so that comparison alone cannot establish an incremental LLM benefit. [All supplied reference scores](PROJECT_HISTORY.md#reference-scores) are reported separately.

**Scope.** The benchmark selects active buyers retrospectively, requiring at least three distinct eligible purchases in the target window. All 433 have targets. The September LightGBM result was known before H3 was confirmed. These scores describe observed purchases in that cohort and do not measure profitability or suitability.

## Do valid lists stay stable?

In a separate label-free diagnostic, 50 users each received four presentations of the same candidate information. We varied identifier assignments and row order independently. Each decoder also received ten repeat requests.

| [Presentation diagnostic](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/51) | Free generation | Constrained decoding |
| --- | ---: | ---: |
| Valid calls including repeats | 110/210 (52.38%) | 210/210 (100%) |
| Users with four valid presentations | 5/50 | 50/50 |

Under constraints, two lists shared 4.23 assets on average after identifier reassignment and 4.16 after row permutation. Only five users supported a complete paired comparison between decoders. This diagnostic cannot establish that constraints improve stability or explain the September score loss.

[Complete July200 results, intervals and limitations](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/blob/10f280f40e6877f45062f2061a1ad4f4ddf06999/docs/final-july200-weak-fusion-results-2026-12-12.md). Only 38 of the 200 July users had targets. This exploratory analysis did not change H3.

## What has been reproduced?

| Check | Evidence |
| --- | --- |
| [Mac environment](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/65#issuecomment-7678529159) | 158 original tests plus four separate synthetic checks. Native July supervision remains unsupported on macOS. |
| [Windows and H3 replay](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/65#issuecomment-7680247751) | All 162 original tests passed. Replaying saved rankings reproduced the final CSV byte for byte with zero model or evaluator calls. |
| [Recipient verification](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/53#issuecomment-7678528649) | 433 users, 4,330 rows, 268,918 bytes. |

The replay verifies fusion and CSV export. A fresh end-to-end run from raw transactions through training and native inference remains unverified.

- [Pinned official result and reproduction record](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/blob/1fbec0bf78b68e82bfadcfb7ba05fc30efd0374e/docs/final-official433-h3-result-2026-12-12.md).
- [Recorded settings](reproduction/experiment_settings.json) · [Authorized artifact requirements](reproduction/INSTRUCTOR_HANDOFF.md) · [Delivery checklist](docs/final-team-delivery-checklist-2026-12-12.md)
- [Development experiments, homework and PR index](PROJECT_HISTORY.md) · [Integration](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/63) · [Reproduction updates](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/65)

Keep private rankings, predictions, evaluation labels, credentials and review tokens out of Git. Access to this repository does not authorize running the official evaluator.

## Contributors and data

- **Fengru Chen** ran LLM inference and the presentation robustness experiments.
- **Yuqi Xia** implemented the temporal ranker, verified model outputs, assembled and evaluated H3, and analyzed July fusion sensitivity.
- Both authors designed the experiments and interpreted the results.

[Dataset audit](docs/dataset-audit.md) · Javier Sanz-Cruzado Puig, Nikolaos Droukas and Richard McCreadie, *FAR-Trans: An Investment Dataset for Financial Asset Recommendation*, University of Glasgow, 2024, DOI 10.5525/gla.researchdata.1658, CC BY 4.0. [Official deposit](https://researchdata.gla.ac.uk/1658/)
