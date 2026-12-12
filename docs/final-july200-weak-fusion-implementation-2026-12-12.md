# July200 weak-fusion implementation and synthetic handoff

Implements only the helper/runner/supervisor and invented-test scope approved by [Chen7652752991](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/55#issuecomment-7652752991). **No real weak-fusion execution is authorized or performed.** Original six-cell protocol JSON d876c542…32a9 remains byte-identical; original preparation receipts remain historical. This update records Chen's limited present-cache acceptance and CPU-primary/H3-secondary interpretation without rewriting prior evidence.

## Cached-value comparison before implementation readiness

Original146454-byte cache412dbf8f…542c and authenticated historical summary777d215b…ad0db verified. Existing vectors were aggregated directly, without new scoring, truth decoding, fusion or bootstrap:

| Existing cache | all200 mean | nonempty38 mean |
|---|---:|---:|
| Latest Buy |0.07854076807482631|0.4133724635517174|
| Original March+May CPU |0.08354799588045124|0.4397262941076381|
| Constrained LLM |0.06754637051545365|0.3555072132392297|
| Original protected H3 |0.08338273878019246|0.43885651989574975|

Every mean equals its authenticated historical value exactly; predeclared absolute comparison tolerance1e-12, measured differences all0. Saved vector length/roster count200. The38 nonempty denominator is taken from the authenticated historical aggregate, not newly inferred from scores or parsed truth; secondary mean uses saved total/38. Existing paired H3-minus-CPU mean-0.0001652571002587682 also matches exactly. Saved rankings reproduce historical200 ordered-list changes/195 membership changes; cached mean CPU overlap7.555 newly summarized, with no prior overlap aggregate claimed. Receipt `d8285ada6b30e838bbdb485b62380abb8b675b0680d8312e5e90586a5f55be3c`.

This establishes current cached-value consistency only, **not retrospective per-user authentication**. Chen explicitly accepted that limitation. CPU contrasts remain primary exploratory, H3 contrasts secondary exploratory with weaker historical provenance; pointwise/unadjusted intervals and no winner/significance/equivalence claim. The actual old cache, inputs, truth and rankings remain local and unmodified.

## Implemented code and boundaries

New standalone `individual/xiayuqi/july_weak_fusion_v1/` contains exact-rational six-cell fusion, same full-universe nDCG10/all200 denominator, shared10k user bootstrap seed20261209, complete reporting/private paired directions and measured stage/cell costs. No modification of original `fusion.py`, CPU fitting/prediction code or native inference. Actual historical CPU/H3 references are consumed from cache, never regenerated/re-scored.

Runner authenticates source/protocol/cache-review and external permit before experiment-input discovery or output creation. Twelve fixed input byte bindings reject other data, cohorts, pools or cache contents before July truth decode. Exact reference-only URLs do not establish consent by themselves: operator must authenticate actual owner/source-review/execution authorization out of band. The known implementation-only comment is rejected as execution authority; a distinct execution reference and external permit byte pin are required. No real permit is created here.

One-use canonical output directory, parent lock/PID claim/request scope, single child supervision, phase/total timers, RSS checks, stop/terminate/kill, strict serialized-output validation and external final inventory are implemented. Refuses failed/incomplete, wrong-pin, changed-source or reordered/modified outputs; saved verification performs no fusion/truth/scoring/bootstrap. Source fingerprints include all package `.py` files and tests; scoped byte-preserving attributes avoid silent CRLF drift. Private input binding inventory has been prepared by hashing unchanged saved files only; its paths are not in Git.

Resource semantics for review:1 worker thread, child sampled/OS-peak RSS1GiB (not combined process-tree memory),60s integrity/30s all fusion-validation-scoring/120s bootstrap/30s serialization and240s total observed worker wall including cleanup. Child independently checks stage/total time. Parent can miss fast phase transitions between25ms samples; exact saved worker stage durations are also required. Windows memory/process path tested. Linux `/proc` path implemented but not tested here; Mac explicitly unsupported. No cap relaxation or automatic retry/recovery. Persistence failure may prevent JSON creation if storage itself fails; a created one-use directory still prevents reuse and writable partial evidence is retained.

## Synthetic validation and source pins

Final matching-source **18/18 unittest methods PASS**,0 failures/errors,4.191s on Windows/Python3.13.14. Command: `python -B -m unittest individual.xiayuqi.july_weak_fusion_v1.test_weak -v`. Tested50 invented permutations against existing H3, alpha0 CPU identity, six protected-prefix/nonmutation cases, exact rational tie, full-IDCG/out-of-pool relevance, bad inputs, source/permit/provenance rejection before data/output creation, initialization persistence failure, full invented200-user six-cell score/shared-bootstrap flow, altered serialized-output refusal, actual invented child RSS observation, wall/phase/memory termination and ambiguous-launch honesty. The historical H3 helper bytes remain6109c16a…f50e.

This is unit/component synthetic coverage, **not** a successful live twelve-artifact loader→one-use-permit→parent/child end-to-end run, Mac verification or measured real-data experiment feasibility. Synthetic tests generated synthetic rankings/scores/bootstrap only; no real user data was supplied to the new helper/runner. Final suite result was observed in the tool invocation; no separate raw-log file was captured, so the receipt does not fabricate one.

- Runtime source digest: `304310498b04863eddbf9a42ae987cba25fab225b17a97422f8361491073e01a`.
- Test/source receipt: `a556debc23ecc47eb3e4c0ae23976926834a1eec93c9ebb2d4d1e4b196237909`.
- Private input bindings: `02b8311558e7224e4107b4603be6c6b45d5bb00ce62fb3093826581aa997db3f` (only hash shared).
- Unchanged protocol: `d876c542cdc93a332000b6ef1fa5fe223dd81ea688e70ab01f7e12d5c22332a9`.

See package README for future scoped command and permit/binding schemas. Standard library only, no dependencies installed. No real fusion/prediction/new score/bootstrap, model/tokenizer/fit, raw dataset or Official433 label access. Final433 CSV847c202a…6eac and score0.5075583081105258 unchanged; frozen #47/#49/#53/#54 and historical files preserved. Only code, aggregate receipts and hashes in this PR. Return exact head/source/cache/protocol/test pins for Chen source review; real execution still needs distinct explicit approval. This optional diagnostic must not delay final paper/submission. AI-assisted implementation, cached-value consistency check and synthetic validation disclosed.
