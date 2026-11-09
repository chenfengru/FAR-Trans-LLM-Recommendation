# FAR-Trans Session 1 data audit

## Historical audit scope

**Refine and retain provisionally.** FAR-Trans supports a matched-history feasibility study. The strongest coverage comes from defining category mix using snapshots dated strictly before the prediction cutoff, provided the release's update timestamps are a defensible proxy for availability. Matching is nearly universal among the observed sparse cohort under that rule at all three audit dates. The count of eligible users with future purchase labels is still unknown.

The provisional question asks whether a zero-shot LLM reranker achieves higher nDCG@10 for sparse-history investors with their own transaction history versus another investor's activity- and asset-category-matched history, holding candidates and other available information fixed. The directional hypothesis is higher nDCG@10 with the investor's own history. The comparison would measure whether investor-specific transaction information helps rank observed purchases under the chosen control. No reranking, training, or evaluation was run.

This audit was completed in the course workspace and copied here as shared evidence. Its matched-history feasibility question is now an optional follow-up. The [current research plan](research-plan.md) defines the primary comparison. [Session 1 instructions v1.2](../session/s1/session1_research_question_instructions.md) specify Top-10 output and nDCG@10 on future purchases. The separate homework guidelines were not located. Official split, eligibility and label rules are pending.

## Source and reproduction

Sanz-Cruzado Puig, Droukas and McCreadie (2024), *FAR-Trans: An Investment Dataset for Financial Asset Recommendation*, University of Glasgow, DOI 10.5525/gla.researchdata.1658. The deposit lists the public CC BY 4.0 ZIP and a separate README. The audit used the official ZIP, verified every member's CRC and computed its SHA-256. [Deposit](https://researchdata.gla.ac.uk/1658/) · [ZIP](https://researchdata.gla.ac.uk/1658/1/FAR-Trans.zip) · [Depositor README](https://researchdata.gla.ac.uk/1658/2/README.txt)

Run from the repository root with Python 3.10 or later. The script uses only the standard library and is deterministic. It reads the ZIP directly.

```sh
audit_dir=/private/tmp/far-trans-session1
mkdir -p "$audit_dir"
curl -fL https://researchdata.gla.ac.uk/1658/1/FAR-Trans.zip -o "$audit_dir/FAR-Trans.zip"
shasum -a 256 "$audit_dir/FAR-Trans.zip"
unzip -t "$audit_dir/FAR-Trans.zip"
python3 shared/data_processing/audit_far_trans.py "$audit_dir/FAR-Trans.zip" > "$audit_dir/audit.json"
unzip -p "$audit_dir/FAR-Trans.zip" FAR-Trans/transactions.csv | sed -n '1,2p;3q'
```

Observed ZIP size was 9,800,079 bytes. SHA-256 was `d0d6cfe027732bab45fdcf9af80eff4fefddc789aedae9bdce0d3d6cfd05cfb6`. If curl fails, open the deposit in a browser, click **FAR-Trans.zip** under **Data**, and save or move the ZIP to `/private/tmp/far-trans-session1/FAR-Trans.zip`. Keep the original ZIP if the browser auto-extracts it. Resume at the hash command. The tracked dataset CSVs match the audited official archive byte for byte. The repository’s data README differs from the ZIP’s embedded README and is preserved as received. The reproduction command uses the original ZIP.

A second run produced byte-identical JSON. An independent count on the extracted transaction file reproduced the total row count and the 2022 active and 1–3-row investor counts.

## Observed inventory

All members are under `FAR-Trans/`. Counts exclude CSV headers. Missing counts include blank cells and case-insensitive `Not_Available`, `NaN`, `NULL`, `N/A`, `None`, and `NaT`; all columns omitted from the missing column have zero such values. The audit parses dates as ISO dates and preserves other fields as strings, including leading zeroes in identifiers.

| File | Rows | Header in file order | Inclusive observed date ranges | Missing cells |
| --- | ---: | --- | --- | --- |
| `transactions.csv` | 388,048 | `customerID,ISIN,transactionID,transactionType,timestamp,totalValue,units,channel,marketID` | `timestamp` 2018-01-02 to 2022-11-30 | 0 |
| `customer_information.csv` | 32,468 | `customerID,customerType,riskLevel,investmentCapacity,lastQuestionnaireDate,timestamp` | `lastQuestionnaireDate` 2000-01-01 to 2022-11-23. `timestamp` 2000-01-01 to 2022-11-30 | `riskLevel` 344, `investmentCapacity` 347 |
| `asset_information.csv` | 836 | `ISIN,assetName,assetShortName,assetCategory,assetSubCategory,marketID,sector,industry,timestamp` | `timestamp` 2018-01-01 to 2022-10-31 | `assetName` 24, `assetShortName` 1, `assetSubCategory` 269, `sector` 388, `industry` 439 |
| `close_prices.csv` | 703,303 | `ISIN,timestamp,closePrice` | `timestamp` 2018-01-01 to 2022-11-29 | 0 |
| `limit_prices.csv` | 807 | `ISIN,minDate,maxDate,priceMinDate,priceMaxDate,profitability` | `minDate` 2018-01-01 to 2022-10-31. `maxDate` 2018-01-19 to 2022-11-29 | 0 |
| `markets.csv` | 38 | `exchangeID,marketID,name,description,country,tradingDays,tradingHours,marketClass` | Undated | `tradingHours` 1 |

`README.txt` has 162 text lines. `questionnaires.csv` has 177 text lines and is a questionnaire template with prompts and response options, without investor responses or a CSV header. The transaction table has 228,913 buys and 159,135 sells. The asset table has 318 MTF, 293 Stock, and 225 Bond snapshot rows.

- All 29,090 transacting customers occur in the customer table, and every customer in that table has at least one transaction over the full archive. There are 2,263 customers with multiple snapshots. The customer ID and snapshot date pair is unique.
- The 388,048 transaction rows are distinct. There are 359,128 distinct transaction IDs. All 23,388 reused IDs cross customers. The pair `customerID,transactionID` is unique.
- The 320 traded ISINs all have asset metadata, close-price histories and limit-price entries. All transaction and asset market IDs map to one of 38 unique `marketID` values. The 806 metadata ISINs include 486 with no trades. The price and limit tables cover 807 ISINs, including one with no asset metadata and one close row for that ISIN. Daily close keys `ISIN,timestamp` are unique. There are 327 trade rows without a same-date close.
- Twenty-eight ISINs have multiple asset snapshots, with three duplicated `ISIN,timestamp` keys. Three ISINs have more than one recorded category across their snapshots. A point-in-time category lookup requires one unambiguous category on the latest strictly earlier date. Using all snapshot fields would require resolving same-date duplicates explicitly.

## Activity and matching feasibility

Cutoffs are exploratory calendar boundaries chosen to test sensitivity. A history contains every buy and sell row with `timestamp < cutoff`. Counts are over the observed archive history, which can miss pre-2018 transactions. Sparse means 1–3 rows here, with 1–5 as a sensitivity check. Zero-history investors cannot receive their own nonempty history. The script separately counts customer IDs with a profile dated before the cutoff but no earlier transaction. These counts are 41, 20 and 3 in cutoff order, subject to profile provenance limitations.

| Cutoff | Rows | Active investors | 1 | 2 | 3 | 4–5 | 6–10 | 11–20 | 21–50 | 51–100 | 101+ | Max |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2020-01-01 | 83,468 | 20,103 | 9,752 | 4,787 | 1,439 | 1,822 | 1,272 | 575 | 282 | 96 | 78 | 3,029 |
| 2021-01-01 | 196,479 | 23,203 | 7,507 | 6,076 | 1,595 | 2,600 | 2,364 | 1,424 | 998 | 381 | 258 | 4,294 |
| 2022-01-01 | 303,899 | 27,732 | 5,909 | 8,882 | 2,066 | 3,547 | 3,026 | 1,845 | 1,430 | 546 | 481 | 5,076 |
| Full archive | 388,048 | 29,090 | 3,298 | 10,697 | 2,127 | 4,259 | 3,703 | 2,017 | 1,671 | 671 | 647 | 6,288 |

A donor is another investor at the same cutoff with exactly the same transaction count and counts by asset category. A distinct donor must also have a different multiset of traded ISINs, including repeated ISINs. The audit compares categories from the latest snapshot strictly before each historical trade versus the latest snapshot strictly before the prediction cutoff. The latter describes historical assets using information dated before prediction and can include updates made after the trade. A history with any unknown category is excluded under that lookup rule.

| Cutoff | Sparse rows | Sparse investors | Category-complete before trade | Distinct donor before trade | Category-complete before cutoff | Distinct donor before cutoff |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 2020-01-01 | 1–3 | 15,978 | 572 | 571 | 15,978 | 15,977 |
| 2020-01-01 | 1–5 | 17,800 | 685 | 681 | 17,800 | 17,792 |
| 2021-01-01 | 1–3 | 15,178 | 2,406 | 2,406 | 15,178 | 15,178 |
| 2021-01-01 | 1–5 | 17,778 | 2,912 | 2,901 | 17,778 | 17,773 |
| 2022-01-01 | 1–3 | 16,857 | 5,981 | 5,981 | 16,857 | 16,857 |
| 2022-01-01 | 1–5 | 20,404 | 6,880 | 6,871 | 20,404 | 20,401 |

At the 2022 cutoff, 16,852 of the 16,857 users with 1–3 rows had at least five distinct donor choices under the pre-cutoff rule. A donor may serve multiple recipients. These are per-user existence counts before eligibility filters, without a one-to-one assignment or any future-label screening. Exact category and activity matching still leaves recency, buy/sell mix, asset popularity, and transaction amounts free to differ. If those features appear in the prompt, predefine which to match and check how much overlap remains. Keep the model, prompt template, candidate list and order, and permitted nonhistory inputs fixed for each paired comparison. Personalization already present in candidate generation limits the resulting claim to the added value of history in the reranker.

## Point-in-time exclusions and caveats

| Source | Rule for a prediction at date T |
| --- | --- |
| Transactions | Exclude all T-or-later rows from both histories and any history-derived feature, including `ISIN`, `transactionType`, `totalValue`, `units`, `channel`, `marketID`, and event identifiers or dates. Day-level timestamps do not establish intraday order. Future purchases belong only in labels once the protocol is confirmed. Do not infer holdings from an archive that starts midstream. |
| Customer snapshots | Exclude profiles dated T or later, any questionnaire date unavailable before prediction, and fields derived from such questionnaires. `customerType` is recorded. `riskLevel` has 24,850 unprefixed recorded, 7,274 predicted, and 344 missing values. `investmentCapacity` has 24,667 recorded, 7,454 predicted, and 347 missing. Recorded status alone does not establish historical provenance. Keep profile fields out of the initial design pending clarification of snapshot and estimation timing. |
| Asset snapshots | Exclude every metadata field from T-or-later snapshots. Use date-valid metadata only, resolving conflicts without consulting later rows. Asset presence in the full archive cannot establish eligibility at T. |
| Daily close and limits | Exclude T-or-later closing prices and features derived from them, including future volatility, returns and availability flags. Exclude the archive-wide limit table from inputs, including `minDate`, `maxDate`, `priceMinDate`, `priceMaxDate`, and `profitability`. Build any needed price statistics from strictly earlier closes. |
| Markets and questionnaire | Market rows have no validity dates. Leave market names, descriptions, country, trading schedules, exchange mapping and class out unless their validity at T is established. The questionnaire provides no individual answers. |

There are 12,501 profile rows with `lastQuestionnaireDate > timestamp` and 53,096 trade rows without a strictly earlier profile. The date `2000-01-01` appears in 130 profile timestamps and 7,275 questionnaire dates. Its semantics are unverified. There are 38,325 trade rows without an unambiguous strictly earlier category. Snapshot dates are the available proxy for when data became knowable. Actual publication and feature-generation times are unverified. Candidate construction and donor selection must avoid future activity, prices, labels and full-period asset survival. Asset names and recognizable identifiers can also expose later events through model pretraining. A prompt using opaque asset labels would reduce that exposure if the approved design permits it.

The main decision after instructor confirmation is whether the eligible matched cohort stays large enough and representative enough to support a paired comparison. Fix the sparse definition, timestamp convention, prompt fields and matching rule before examining ranking outcomes. Observed purchases measure historical behavior. They cannot establish profitability, suitability or benefit from deploying a recommender.

## One public source record for personal verification

ZIP member `FAR-Trans/transactions.csv`, physical line 2, first data row, `transactionID` `7590224`. Timestamp `2020-03-27`. This row is history under the illustrative 2021-01-01 and 2022-01-01 cutoffs, and is after the illustrative 2020-01-01 cutoff. Official split assignment is pending.

```csv
customerID,ISIN,transactionID,transactionType,timestamp,totalValue,units,channel,marketID
00017496858921195E5A,GRS434003000,7590224,Buy,2020-03-27,11000.0,5000.0,Internet Banking,XATH
```
