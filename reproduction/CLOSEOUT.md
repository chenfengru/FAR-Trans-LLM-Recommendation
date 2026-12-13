# Engineering and reproduction closeout — 13 December 2026

Child branch based on integration #63 at bd2bda7265de7aa293ab1726a317452cb9ce74bb.
Task authority: Chen #63 issuecomment-7674702166 and Yuqi's explicit implementation/child-PR instruction.
This is source/interfaces, documentation, inventories and synthetic verification, not new experiments.

## Delivered

- Portable CPU prepare/train/predict CLI with configurable paths and externally pinned config/inputs/checkpoints. Calls the original historical reader, Recent-Buy50, feature and ranking functions. All ten features, float32 prediction, complete Full50 and ties are preserved. Fixed optional March+May training is separate from loading the original Booster. No evaluator is imported or called by the CLI.
- Versioned MLX dispatcher with explicit interpreter, model/cache, frozen source checkout, input/preflight/native paths and exact configuration. Default action only reports a command and blockers. Actual dispatch requires new scoped authority and preserves the native adapter's own independent permits/source/runtime/model/timeout/EOS/constraint guards. Historical native permit is explicitly rejected; no backend substitution or native-source edits.
- Saved-list bundle validation without redundant fusion; original H1/H2/H3 assembly and CSV export reused. Cached replay handles platform CRLF by executing only an in-memory byte view matching the pre-existing frozen fusion digest and recording both raw/executed identities. No historical raw pin or file is changed.
- Actual two-mode QUICKSTART with complete CPU preparation/checkpoint/optional-training, native plan/authorized-dispatch and H3 export sequence. Evaluation is explicitly separate. Prior README history retained, with a new entry section.
- Byte-only material inventory: 17 existing files verified. Original Booster, CPU input inventory/Full50, accepted LLM Top10 and final CSV also matched previously communicated external frozen pins. Only names, hashes, sizes, holders and proposed access scope are published. Private manifest/absolute paths, data, feature matrices, predictions, raw evidence and truth remain local.
- Proposed minimum instructor-only handoff scope and remaining recipient/channel/access decisions. No file transfer or access changes.

## Actual verification

Windows Python 3.13.14; **160 tests passed, zero failures/errors/skips**, 6.6557912999996915 seconds.
Breakdown: 90 original CPU Track A, 18 weak fusion, 14 prompt contract, 8 G2 design,
9 existing replay and 21 new portable-interface tests. New coverage includes exact
feature/pool reuse on invented raw CSV, future poison exclusion, pinned user order,
float32/ties/finite predictions, fixed training-window rejection before label/engine
access, fake-engine training, inventory tampering, malformed JSON, exclusive outputs,
failure receipts, model-free native plans, no launch without new authority, material
privacy, a complete invented raw-input -> fake CPU -> saved LLM -> bundle -> H3 CSV
chain, and strict frozen-source LF materialization/tamper rejection.

Fake fitting/prediction are not real LightGBM training or model validation. The
actual existing nine-test suite was independently run before implementation too.
All final implementation/config source hashes and exact module selection are in
VERIFICATION.json; raw logs remain private. Help commands for CPU/LLM/bundle/materials
and the actual demo pass. The original final CSV passed byte-only verification.
The read-only byte-audit command intentionally exits 2 and reports the existing
six raw-hash mismatches; that is an expected diagnostic, not a passing native test.

## Preservation and privacy

Changes are confined to reproduction/ and the root README entry. All individual/
source, old interfaces, hw2 and historical docs/evidence remain unchanged relative
to the integration base. Original frozen branches/permits were not reused or moved.
The final CSV remains 847c202a71e7270baa0fd2fb8b30cd78b38cdf73f3c55eb507f49686b2bd6eac
and the official H3 score remains 0.5075583081105258. No actual model training,
CPU prediction, tokenizer, LLM, real rank assembly, bootstrap or official scoring
ran in this task. Real files were only byte-hashed for verification/inventory.

## Gates remaining for Chen

1. Review the new MLX dispatcher and its child-only HOME/cache mapping; test exact
   commands on Apple Silicon using independently authorized inputs and environment.
2. Establish and review supported exact source materialization for the three
   inherited native method raw-byte pins. Read-only byte_audit confirms those plus
   three old July evidence inventory entries remain CRLF/LF mismatches. The new
   cached fusion replay fix does not relax any native/history gate or rewrite the
   old evidence. Production source guards require frozen Git checkouts, not this
   combined tree. No Mac pass or live portability is claimed.
3. Fresh environment package availability and full cold-start execution have not
   been verified; installation was not performed. Windows synthetic verification
   does not establish Mac/MLX or Linux runtime correctness.
4. Approve a minimum instructor-only artifact scope/channel/recipient, especially
   original Booster and CPU context, before any private transfer. Instructor team
   repository write access was independently confirmed earlier; private material
   access and recipient final-CSV acknowledgement remain separate.
5. Keep #63 and this child PR Draft until review; do not close frozen experiment
   PRs or submit the final work on the strength of synthetic verification alone.

AI-assisted implementation, verification, inventory and documentation disclosed.
