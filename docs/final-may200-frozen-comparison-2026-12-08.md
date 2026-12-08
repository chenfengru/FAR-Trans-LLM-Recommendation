# Frozen May200 acceptance and development comparison — 2026-12-08

## Result
Complete evidence acceptance PASS. Restricted Latest Buy remains the strongest observed method. The agreed development rule identifies H3 as the best LLM-influenced candidate, but it does not outperform the CPU baseline and is not an automatic final submission.

This is exposed May development, not the September official500 cohort or a new FKN final evaluation. Do not compare these numbers directly with September Supplied Ranker aggregates.

## Fixed evaluation
Window [2021-05-01,2021-06-30),60 days; same fixed200 users/Recent-Buy50 pools;46 nonempty-truth users and154 empty users. Full eligible truth contains125 distinct user-asset targets,29 outside the candidate pools; these remain in IDCG. Repeat purchases allowed. Exact transaction-row deduplication precedes negative transaction-ID exclusion. Only this May target window was projected for labels; four source byte hashes reverified.

Free's22 invalid outputs contribute zero system utility on all200 users; no CPU fallback or dropping failed users. Other methods serve200. CPU rankings reused unchanged from the sealed input-only preparation. No new candidate generation, tuning or model calls.

| Method | All200 mean | Nonempty46 mean | Served |
|---|---:|---:|---:|
| restricted Latest Buy | 0.128665279554 | 0.559414258930 |200|
| three-feature Control | 0.112105094250 | 0.487413453262 |200|
| Item-CF | 0.058686742722 | 0.255159750967 |200|
| Free | 0.076365577285 | 0.332024249067 |178|
| Constrained | 0.100797193783 | 0.438248668622 |200|
| H1 | 0.127271270570 | 0.553353350305 |200|
| H2 | 0.123329487739 | 0.536215164082 |200|
| H3 | 0.128119595091 | 0.557041717788 |200|

## Paired all-user differences
10000 paired-user bootstrap draws, seed20261209, percentile95% intervals.

| Contrast | Mean difference | 95% interval |
|---|---:|---|
| Fixed primary: Constrained - restricted Latest Buy | -0.027868085771 | [-0.046307338252,-0.011029907468] |
| Free - restricted Latest Buy | -0.052299702269 | [-0.080954519435,-0.026155834731] |
| Constrained - Free | +0.024431616498 | [+0.006771603954,+0.046016833279] |
| H1 - selected CPU | -0.001394008984 | [-0.004570935091,+0.001598350765] |
| H2 - selected CPU | -0.005335791815 | [-0.011638567477,-0.000157368958] |
| H3 - selected CPU | -0.000545684463 | [-0.003543760837,+0.002539057238] |

Selected CPU is restricted Latest Buy. H3 is the rule-selected LLM candidate, with a negative observed difference and interval spanning zero. Selection used this exposed development set; intervals do not correct model/variant selection or multiplicity and do not establish equivalence. Constrained improves operational acceptance and system utility relative to Free in this run, but remains below the primary CPU reference. No stronger causal or official-final claim.

## Independent evidence acceptance
All496 archive members/495 inventory payloads verified.400 native routes complete,0 unserved due to operational error,0 operational failures,0 retry/repair/fallback. Free178/200 accepted,22 invalid_raw; Constrained200/200 accepted. All400 metric receipts, ten runtime/binding/request/claim/supervision sets, fixed aliases/inverse projections, native outcomes and3780 accepted prediction rows verified. Independently accepted pilot prefix remains unchanged.

Ten workers total1607.813217664s including cleanup, within cumulative6000s budget. Input432588 tokens per arm; output9141 Free/8521 Constrained. Mean generation times3.867227314s/4.044255211s. These are engineering aggregates, not quality attribution. Acceptance verifies consistency of delivered recorded evidence, not independent historical execution attestation or installed Mac package/weight contents.

## Versions and hashes
- LLM production revision: 0f0fbf8884613998ce1418cfa11a615b20c0fa45.
- Adapter source digest: 2b96b43a830975fb3a4f1403c55e612e394a082cadd2426938fa099f390f1dfb.
- CPU/scoring implementation revision: ea764426c7371345228e6bd16e0c2d88cf7723aa; all18 Python source blobs matched exactly.
- Executed scoring wrapper SHA-256: 59537b14e1fac8ea537aa96f5dbf2d858b163066861fb80567a853f1ecfd3238.
- Full archive SHA-256: 987003f2969f6fac33a68088bb1c02c2edc2d2e1902f74c8611dac0ca5c8df21.
- Full inventory SHA-256: 983489cf042a54bb115b742311fbae1277a2c243b1f142d169e81d66e4fe4b25.
- Raw outcomes SHA-256: ff481e2aa057cb4e5dbf62a14ac79324c3ed77cddf19fdaa2522a48193c11179.
- CPU full50 raw SHA-256: 942c5b6843cfb5197a3aae3b25cb2372f868fd5a74fbd025851b3c78169574d8.
- Independent full acceptance SHA-256: d75f2f2c39fdb2d852840022ebdb9ebf45ff21638708e2cd201e73de2b18416b.
- Aggregate SUMMARY.json SHA-256: 63d14f69f536e486471a685aa724f1cd951bf84a906818c2d7beae5f7c07344b.

Windows Python3.13.14; one frozen scoring run3.565s. Command: python -B outputs/may-full-independent-evaluation-20261208/score.py. The exact wrapper, source blob inventory and aggregate receipts are delivered privately for reproduction.1600 method/user scores exactly match the supplied teacher starter pure ndcg10 function. No official evaluator invocation; do not describe this as an official evaluator pass. Free secondary contrasts use the same fixed paired users/failure-zero rules and bootstrap seed as primary.

Original source and all18 source pins plus runner hash identify the scoring logic; wrapper has no embedded real records. All private truth, original inputs/responses, per-user metrics, paired differences and accepted ranking rows remain outside Git. Only this aggregate report is added to the main-project PR. No new methods, weight changes, LLM reruns, PR merges or automatic submission.

AI-assisted implementation, independent evidence verification and scoring disclosed.
