# May returned-output acceptance and scoring checklist

Status: 2026-12-08. CPU preparation complete; actual May pilot/full-run evidence not yet accepted. This is development analysis, not the official FKN final evaluation. Chen owns model execution and the paper.

## Frozen source and selection review

Reviewed CPU implementation at 5b7fdac778e57719695f2a33293fccb20008eba5. Existing recorded evidence: 31 relevant synthetic tests passed; not rerun for this documentation change.

- CPU references: restricted Latest Buy, three-feature Control, Item-CF, with complete original-asset Top50 and unchanged Top10 prefixes.
- Fixed fusion: B=1/(10+CPU rank); L=1/(10+accepted LLM rank), zero for items outside LLM Top10. H1=B+0.25L; H2=B+0.5L; H3 protects CPU first three then takes remaining seven in H2 order. Scores use exact Fraction arithmetic; ties use CPU rank then original asset ID.
- Development CPU selection starts with restricted Latest Buy, considers Control then Item-CF, and replaces the incumbent only when its all-user mean improves by more than 1e-12. Candidate selection similarly considers Constrained,H1,H2,H3, requires at least one observed ranking change and uses the same improvement threshold. These are explicit local selection proposals; obtain Chen's agreement before inspecting May labels. They do not automatically select a final submission.
- Fixed primary contrast remains Constrained minus restricted Latest Buy regardless of CPU selection. Failure/unserved contributes zero system utility on the complete fixed cohort; never fabricate a ranking or describe invalid output as a valid recommendation nDCG.
- Full eligible truth, including relevant items outside Recent-Buy50, determines IDCG. Empty truth contributes zero; missing truth is an error. Report all-user and nonempty-user means with actual denominators, not the September 500/71 counts.
- Paired bootstrap uses 10000 draws, seed 20261209, identical resampled users for every contrast. Current comparison helper produces all-user contrast intervals only. It does not produce nonempty-user intervals or correct development selection bias.

## Before accepting a real pilot

1. Re-review Chen's exact corrected production revision and regression evidence. At a1c09363a2b2a21e2ca57d30048b50f1f54f33ec, worker authentication failure can still flow into structurally accepted exports. No pilot clearance is claimed.
2. Require missing-runtime, mismatched-binding and nonzero-exit/completed-prefix cases to block suspect service without a new seal/export/later worker. Preserve diagnostics and prior genuine evidence. Verify authentic valid and ordinary invalid-output controls.
3. Check source/model/configuration/permit/input/sample/prompt/token-profile bindings against trusted independent pins. Outcome acceptance booleans alone are insufficient.
4. Existing original two-call synthetic smoke receipts were independently accepted: 21 payload hashes, 22 archive members, 2/2 Native V2 acceptance. This does not establish May production correctness or recommendation quality.

## Returned 20-user pilot: score-free acceptance

- Obtain the immutable archive and independently trusted inventory pin through the agreed private repository channel.
- Verify safe archive members, complete hashes, exact source and environment, native/runtime/binding/supervision receipts and ledger. Do not rely solely on normalized outcomes.
- Verify ordered first20 of the frozen200 users, two arms, at most40 started calls, no replacement/retry, exact candidate pools/mappings and inverse projection, process/budget accounting and completion evidence.
- Independently classify each output under the frozen parser/completion policy. Invalid/unserved stays explicit; do not silently substitute Control or CPU results.
- Seal the private acceptance receipt. Permit continuation only after accepted pilot evidence; pilot40 is included within400 total, leaving at most360 calls. An aborted pilot does not imply40 completed calls or automatic continuation.
- Do not use pilot relevance scores to alter sampling, prompts, features, variants or budget.

## Full frozen development return and scoring

1. Authenticate complete200-user/two-arm accounting and all available native evidence, including invalid/unserved cases, original mappings and exact source/configuration. Seal unchanged artifacts before labels are read.
2. Confirm agreed May label/scoring scope and selection proposals. Use strict cutoff2021-05-01 and evaluation window[2021-05-01,2021-06-30), the fixed eligible universe and full truth denominator. New official FKN evaluation remains separate.
3. Use already frozen CPU full50 outputs; verify external envelope, record and pool pins against saved preparation receipts. Do not regenerate rankings from labels.
4. Normalize independently accepted constrained outcomes privately, preserving all200 users, acceptance/rejection reasons, pool pins and original IDs. Bind this projection to the original archive and acceptance receipt. Canonical normalized JSON hashes and raw-file SHA-256 are different hash domains; record both.
5. Call compare_development with the trusted full-envelope and normalized-outcome canonical pins. It does not load labels, authenticate historical execution, or evaluate Free-arm secondary contrasts by itself.
6. Report existing CPU methods, Constrained and H1/H2/H3; fixed primary contrast, paired uncertainty, served coverage and observed ranking changes. Free-minus-Latest-Buy and Constrained-minus-Free require separately aligned same-cohort accounting under the agreed failure-zero policy; do not silently omit them or claim this helper already computes them. Common-valid analysis is secondary and selection-biased.
7. Save private truth, accepted predictions and user-level paired results locally. Publish aggregates, exact scoring source revision, input/output/acceptance hashes, command/configuration and limitations only.
8. Keep development candidate recommendations distinct from official final submission. No new tuning/model calls or automatic fallback is implied by scoring.

## Current ownership boundary

Yuqi: CPU preparation and fixed comparison code ready; independently accept returned evidence and then perform authorized scoring.
Chen: fix/authenticate production adapter, manually execute agreed pilot and continuation, deliver immutable native evidence.
No actual May LLM score or winning method is claimed.
