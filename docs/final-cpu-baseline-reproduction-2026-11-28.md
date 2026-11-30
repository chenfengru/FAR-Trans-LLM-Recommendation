# Official Final CPU baselines — reproduction report

**28 November 2026 — all four fixed comparisons PASS.** Previously completed under explicit authorization: one unmodified official starter run, followed by four official evaluator calls on single-method extracted prediction files. This publication reuses that evidence; it does not rerun generation or scoring. Only shareable aggregates, commands and file checksums are reported.

## Results

| Method | nDCG@10, all 500 | nDCG@10, nonempty 71 | Official evaluator | Delta to each reference, both means |
| --- | ---: | ---: | --- | --- |
| Popularity | 0.020069146890932102 | 0.14133202035867679 | PASS, exit 0 | 0.0 / 0.0 |
| CBF | 0.03514069545467427 | 0.24746968630052305 | PASS, exit 0 | 0.0 / 0.0 |
| Latest Buy | 0.06422460274011026 | 0.45228593478950885 | PASS, exit 0 | 0.0 / 0.0 |
| Latest Buy or Sell | 0.06188902166385887 | 0.4358381807314005 | PASS, exit 0 | 0.0 / 0.0 |

For every method, the **complete** official evaluator metrics object equals the starter metrics and the corresponding object in **both** supplied `reference_metrics/encoder.json` and `reference_metrics/ranker.json`, including population counts. Numeric equality was checked without rounding or tolerance. No discrepancy or rule adjustment occurred.

Validated **500** exact official users, **785** eligible assets, **71** nonempty-truth and **429** empty-truth users. The saved input contexts have 50 unique eligible candidates/user. Each single-method file has 5,000 rows, exact header, ranks 1–10 and ten distinct eligible string ISINs/user. The combined four-method file has 20,000 rows; no custom method/failure was generated. Repeats were retained. The evaluator reports 38,019 excluded reconstructed initial-position rows; no exact-duplicate counter was emitted.

No prior qualifying run was found in the original workspace before execution, so one fresh ignored run was required. All five commands exited zero with empty stderr. Subsequent byte-only checks verified all 25 inventoried artifacts and unchanged package/original/verified data without rescoring. Predictions, labels, user-level counts, contexts, responses and private receipts remain local and are not included in this PR.

This establishes official scorer consistency, **not an independently implemented metric audit**: starter and evaluator share supplied nDCG/aggregation code. Reference aggregates do not prove byte-identical instructor prediction lists. No final-method selection follows from these official outcomes.

## Source, commands and environment

Reviewed source: `8658e30e887c25e2a33ad3a989cf468988de4f0b`; original execution worktree HEAD: `d34ce2734f4811c8d59f8abd6cad6ee8278653b3`. The official package was supplied locally, absent from repository main, and remained unchanged. Official starter/extensions match main's vendored bytes; tests/README differ and were not substituted. The unchanged teaching marker in the generated protocol does not override explicit options and official evaluator gates.

Environment: **CPython 3.13.14**, MSC v.1944, 64-bit AMD64, Windows `10.0.19045`, 16 logical CPUs. Standard library only; no installation. Child processes used `-B`, `PYTHONHASHSEED=0` and `PYTHONDONTWRITEBYTECODE=1`.

Exact argv, interpreter path, working directory and environment were recorded in private execution receipts. Below is their repository-relative command equivalent with `python` denoting the recorded interpreter. These are completed-run commands, **not a request to rerun into existing output paths**:

```powershell
$env:PYTHONHASHSEED = '0'
$env:PYTHONDONTWRITEBYTECODE = '1'
python -B session/s4/FAR_Trans_FKN_Final/far_trans_starter/starter.py run --data-dir data/final-official-lf-20261128 --output-dir outputs/final-cpu-baselines-20261128/classical --users-file session/s4/FAR_Trans_FKN_Final/users.txt --cutoff 2021-09-01 --horizon-days 60 --cohort warm --candidate-count 50
python -B session/s4/FAR_Trans_FKN_Final/fkn_final_evaluate.py --data-dir data/final-official-lf-20261128 --predictions outputs/final-cpu-baselines-20261128/popularity.predictions.csv
python -B session/s4/FAR_Trans_FKN_Final/fkn_final_evaluate.py --data-dir data/final-official-lf-20261128 --predictions outputs/final-cpu-baselines-20261128/cbf.predictions.csv
python -B session/s4/FAR_Trans_FKN_Final/fkn_final_evaluate.py --data-dir data/final-official-lf-20261128 --predictions outputs/final-cpu-baselines-20261128/latest_buy.predictions.csv
python -B session/s4/FAR_Trans_FKN_Final/fkn_final_evaluate.py --data-dir data/final-official-lf-20261128 --predictions outputs/final-cpu-baselines-20261128/latest_buy_or_sell.predictions.csv
```

Single-method files were extracted by exact method-label filtering with `csv.DictReader`/`DictWriter`, preserving user/rank/ISIN order. No ranking was edited or regenerated. `--users-file` overrides the teaching limit; no `--exclude-seen`, plugin or response input was supplied.

| Process | Monotonic wall seconds |
| --- | ---: |
| Starter, all four together | 8.919553599999972 |
| Evaluator: Popularity | 3.4391877000000477 |
| Evaluator: CBF | 3.4810560999999325 |
| Evaluator: Latest Buy | 3.5337580999998863 |
| Evaluator: Latest Buy or Sell | 3.4331591999998636 |

Baseline UTC interval: `2026-11-28T20:26:52.771364+00:00` to `2026-11-28T20:27:01.691038+00:00`. Starter elapsed includes startup, reads, preparation, all rankings, scoring and serialization; evaluator time is separate rescoring/validation. No per-method generation timers were measured, OS filesystem cache was uncontrolled, and these are not common-condition benchmark tie-break measurements. No training or model/cache operation occurred.

## Provenance pins

The [checklist](final-package-compatibility-checklist-2026-11-28.md) records all four official data digests plus users/protocol hashes. The original CRLF copies were preserved; the separate LF copies pass the official raw-byte gate.

| Artifact | Raw SHA-256 |
| --- | --- |
| Official starter | `c19b21adeb824737d09835fb5b8818e2d310fee83e5af909eaf8897ea1705b24` |
| Official evaluator | `f1d0db35c230da6630ed66a3005d1c8efd47f5bc0c5c2a2b41cbace205f76e1e` |
| Official protocol file | `350165674ae34fbc8cad25051ee86eeae5930690bd96b4f6c65b6ef0af8e629d` |
| Reference `encoder.json` | `1803d32eea27dfd684378088195d72325a00b4ce61ba28a2d051797624926337` |
| Reference `ranker.json` | `a492415adc1e61197c7b6c28e4647f39700f47505a4e4aadba0ec5c897dcb7b0` |
| Generated starter protocol file | `7735e2733b53e98708b96a724cc53a9a7bb3f71397034a392cd7af3b1a9a0828` |
| Private run receipt, checksum only | `8eea681b36831ba0c08cfb302d049cfb9981e073afbee45eeccde95e71224b67` |
| Private run inventory, checksum only | `34c2c6ba5593344f93c168630a5c2b0c9b770a93f7b0a5e4251700bd4933adf6` |

Generated starter semantic `protocol_hash`: `26dcdc2dd055f396edce7ba8619e5024038e5573baf60c3a9f95b6ec307ef9ba`. It is not a protocol file-byte hash. Complete source/prediction inventories remain private.

## Review request

See the [handoff proposal](final-inference-handoff-draft-2026-11-28.md) for the two execution paths and outstanding candidate/information, model/policy, evidence and delivery decisions. No baselines were rerun for publication, no models/scientific extensions executed and no pending configuration independently selected. This Draft PR requests interface agreement only, not execution or final method selection.
