# Three anonymized cases and candidate coverage

The prior read-only analysis selected all and only the three users with absolute paired nDCG difference greater than 1e-12, in frozen protocol order. A/B/C are local report aliases, not customer IDs or published cohort positions. All three had valid raw LLM outputs. This is exhaustive error description, not a development set for tuning.

| Case | Relevant movement | Control DCG@10 | Qwen DCG@10 | Control nDCG@10 | Qwen nDCG@10 | Difference |
|---|---|---:|---:|---:|---:|---:|
| A | Rank 3 → not returned | 0.500000 | 0 | 0.500000 | 0 | −0.500000 |
| B | Rank 2 → not returned | 0.630930 | 0 | 0.630930 | 0 | −0.630930 |
| C | Rank 4 → rank 2 | 0.430677 | 0.630930 | 0.130324 | 0.190921 | +0.060597 |

A and B each have one relevant asset, present at original CBF position 3. Their losses come from excluding that asset from the returned ten; no complete Qwen Top-50 ranking exists to assign an exact omitted position. C has six distinct relevant assets, only one in the pool; moving it upward increases DCG by 0.20025319549806447. Its IDCG is 3.304666305987414, so five unreachable relevant assets limit normalized performance. No case exhibits a relevant asset moving downward while remaining within both Top-10 lists.

The shared historical category-affinity feature is constant within each of these three candidate pools and cannot distinguish candidates within those pools. Exact feature tuples, full candidate rank tables, relevance vectors and identity mappings remain private to avoid publishing record-level labels or linkable feature records. These summaries cannot establish why the model chose a particular asset.

All 77 valid outputs changed Top-10 membership. Of the 74 changed rankings with equal nDCG, 68 have empty truth and six have nonempty truth but both methods score zero. Five of those six have no relevant candidate in the pool; one has an in-pool relevant asset missed by both. The 23 fallbacks exactly match Control. Thus different rankings and identical nDCG must not be interpreted as identical predictions.

Across the cohort there are 18 relevant user–asset pairs, six covered by the frozen pools and 12 absent. Five of 11 nonempty users have no covered relevant asset; seven have at least one missing relevant asset and four have all truth covered. Control omits one covered relevant asset from its Top-10, while Qwen omits three.

The previously recomputed fixed-candidate oracle mean nDCG@10 is **0.04915749606264272** across 100 and **0.4468863278422065** across 11 nonempty users. With D(m) = Σ from r=1 to m of 1/log2(r+1), its per-user value is D(min(10, covered relevant count)) / D(min(10, total relevant count)), or zero for empty truth. It is a label-aware evaluation upper bound, not a deployable method or ranking input. A constructive oracle ranking was checked for all 100 in the saved analysis.

Future method selection must use a separate historical development window, never these evaluated users/outcomes. A prior proposal uses a March 1 cutoff with March truth and excludes HW2 customers, with an untouched April holdout. It is a proposal, not an executed experiment or selected improved method. No HW2 methodology is changed here.
