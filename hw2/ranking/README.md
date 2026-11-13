# Ranking module — planned work

Proposed lead: Chen; reviewer: Yuqi.

Future files: `features.py`, `deterministic_plugin.py`. These do **not** exist yet.

- Freeze the teacher Starter's 50 ordered CBF candidate IDs per user.
- Compute prior Buy count, history-category affinity and distinct pre-cutoff buyer popularity (normalised within the frozen candidate list).
- Respect as-of metadata, eligible assets, exclusions and repeat buys from the Starter.
- Use the Session 1 provisional score: `min(prior_buys, 3)/3 + category_affinity + normalized_popularity`.
- Implement `rerank(context, candidate_ids)` returning exactly 10 valid unique IDs; tie-break deterministically.
- Share **identical point-in-time feature rows** with the LLM, without future truth.

No ranking implementation or result has been produced by this scaffold.
