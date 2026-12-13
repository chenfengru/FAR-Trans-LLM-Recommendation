# Official433 fixed H3 final result and handoff

**Fixed final method `lgbm_qwen3_constrained_h3`: official mean binary nDCG@10 =0.5075583081105258.** All433 official users are included and all433 have nonempty truth, so the nonempty mean is identical. The method is retained as agreed, although it underperforms the CPU ablation. This result is not a claim that adding the LLM improves CPU ranking quality.

| Method | Official433 nDCG@10 | H3 minus reference | Relative difference |
|---|---:|---:|---:|
| Fixed H3 final |0.5075583081105258|—|—|
| Frozen CPU ablation |0.5218147153259222|-0.014256407215396338|-2.7320822500170153%|
| Supplied Latest Buy |0.5017324973355878|+0.005825810774938045|+1.1611388151805135%|
| Supplied Latest Buy or Sell |0.4875304836369749|+0.020027824473550948|+4.108014810508562%|
| Supplied Encoder |0.3536965659266998|+0.15386174218382603|+43.50105627423943%|
| Supplied original-text CBF |0.34986846531765775|+0.15768984279286807|+45.071179150054574%|
| Supplied Popularity |0.21638089490466908|+0.29117741320585677|+134.56706209397127%|
| Supplied CBF |0.19189156453440592|+0.3156667435761199|+164.5026681303238%|

CPU comes from the earlier single frozen official evaluation. Teacher methods are same433 package-supplied reference aggregates, not newly reproduced model runs or reference scores. All differences are descriptive, with no paired significance/equivalence claim. The previous teacher Latest Buy Top10 audit matches the initial candidate Top10 for every433 user; no assertion that all teacher methods use the same50-item pool. No standalone LLM score was computed.

## Native acceptance and actual LLM contribution

Independent full recorded-native acceptance at exact #54 `a2f7af3008d7e6794b1a28ba72deb9af91731e5d`: **2982 checks PASS**. Verified external684407-byte ZIP/617 members, complete external inventory, original accepted preflight, actual one-use permit and its independent acceptance hash/reference,22 worker request/PID/claim/runtime/binding/supervision/budget outcomes,910 serial events, all433 raw/EOS/finite-state/constraint/callback receipts and one-time original-asset projections.433 completed/accepted/EOS, zero operational failures/unserved. This is consistency of delivered recorded actual-native evidence, not independent historical execution or installed-runtime/weights attestation. No models or tokenizer run by Yuqi.

Frozen March+May CPU Full50 and original Booster are unchanged. Exact official roster/order and canonical pool identities match accepted LLM Top10s. Existing reviewed rational H3 helper protects CPU ranks1–3, then fills seven slots by B+0.5L, B=1/(10+CPU rank), L=1/(10+accepted LLM rank), absent LLM assets receive zero L contribution; ties CPU rank then ISIN. An independent integer common-denominator construction matches H3 for every433 user. No tuning, fallback, retry, repair, alternative weights or score-driven selection.

| Label-free attribution relative to CPU Top10 | Count |
|---|---:|
| Users with changed ordered Top10 |427/433|
| Users with changed Top10 membership |390/433|
| New members across all lists |769|
| Mean CPU Top10 overlap |8.224018475750578 of10|
| Mean LLM Top10 overlap |8.448036951501155 of10|
| Protected CPU top3 unchanged |433/433|
| Fallbacks |0|

This establishes a real ranking contribution, not an improvement. The final method remains H3 regardless of the lower score than CPU, as fixed before this hybrid evaluation.

## Freeze, score and cost

4330 rows passed independent saved-CSV format/one-method/official-order/rank/distinct-eligible/pool checks and were frozen **before** the official evaluator was invoked exactly once. Original protocol/raw-data/package/evaluator hashes reverified; strict cutoff2021-09-01, target[2021-09-01,2021-10-31),785 eligible assets, repeats allowed, full truth IDCG and all official users. Truth was used only inside the unchanged official evaluator; no truth or per-user scores exported. Post-run saved-file audit PASS, zero additional scoring/model/fusion calls and original28-file CPU seal unchanged.

Delivered native timing:2123.837031750707s cumulative supervised workers including cleanup;2071.078574164305s generation sum, mean4.783091395298626s/median4.8433458330109715s/max5.565428625093773s. Input1169628/output18379 tokens,18812 callbacks,5208 forced steps,359 masked-argmax interventions. Local H3 assembly plus validation0.18270400000619702s; evaluator3.3045531999960076s; local prerequisite-check/assembly/evaluation wall3.638088499996229s. These are separately scoped timings, not a standardized teacher common end-to-end tie-break measurement. Python3.13.14/Windows; no new fit/model prediction.

## Handoff pins and reproduction

| Artifact | SHA256 |
|---|---|
| Final `predictions.csv` |`847c202a71e7270baa0fd2fb8b30cd78b38cdf73f3c55eb507f49686b2bd6eac`|
| Native acceptance |`6538e7e8224f74cc521ad0a58f8f6d49049b20f816c240278778981dc837d028`|
| Final post-run audit |`065461da33a86a6654ae249f6c73d06eb291e72a5e035ba097e3805cee1cf89c`|
| Prediction freeze |`c6d29b3f5825073124ed2fe771d0d8214714ce767680595605b1ddff5502d5c7`|
| Result |`8de92c66fbb791da3576c9a0ba9e0f9174c54f5e08349d9c3b598a3dc50c8ea4`|
| Exact executed H3 runner |`020f5d08a7410102fdf720bc9cddfaa962c2ba18b98a86756c16ffc21170181c`|
| Existing exact-rational fusion source |`6109c16a4201b4b3ce2a5146166546c3e16394cd14e73e0a3b9c13081d05f50e`|
| Official evaluator |`f1d0db35c230da6630ed66a3005d1c8efd47f5bc0c5c2a2b41cbace205f76e1e`|

Executed dependency/source revision `715ca9ad4f23c8bab118b670ea2a6518ad99f824`, fusion Git blob `8f2ce2b750f80faf1ff8ea402d9c54a89b35533f`; accepted native source is the separate #54 revision above. The new runner/auditor were executed as local files with exact hashes; their later publication commit identifies byte-identical archival copies, not a claim they were already committed at execution time.

Actual command: `python -B outputs/official433-h3-final-20261212/assemble_and_score.py`. It invokes `python -B <official433-package>/fkn_final_evaluate.py --data-dir <pinned-LF-data> --predictions <frozen-H3-predictions.csv>` once with120s timeout/no retry. Source snapshots/data-free receipts are in `docs/scoring-provenance/official433-final-20261212/`. **Do not rerun scoring to inspect this PR.** For separately authorized reproduction only, restore sources into fresh ignored private staging (never execute from tracked docs, because outputs are placed beside `__file__`), preserve module hierarchy and exact frozen sources, provide the original private433 package/raw LF datasets, CPU Full50/model/input receipts, accepted433 history/preflight and full native evidence. The native verifier also requires the authenticated #54/July inherited source snapshot and its Git-blob manifest, not just this #53 tree. No Mac portability of local paths is claimed. Existing output paths and score marker use exclusive creation to fail rather than overwrite/retry.

Private final file remains local at `outputs/official433-h3-final-20261212/predictions.csv`; actual data, predictions, raw histories/native outcomes, model, per-user changes and truth remain outside Git. Only source, aggregates and receipts shared here. This PR does not transfer the actual final CSV or submit it to the teacher. Chen should acknowledge the final result and coordinate the exact private final-artifact delivery/submission; paper/defence remain hers. No merge or final submission occurred. AI-assisted independent acceptance, H3 assembly, official scoring, post-audit and documentation disclosed.
