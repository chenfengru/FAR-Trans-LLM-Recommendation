# Frozen LLM inference module

Chen implemented and executed the frozen MLX Qwen reranker. Xia Yuqi authored
the shared historical feature/prompt contract and independent saved-run evaluator.

`cohort_runner.py`, `cohort_worker.py` and `cohort_journal.py` contain the existing
persistent-worker execution path. `frozen_phase1b.json`, pinned templates and the
dependency lock record the frozen contract. See [published inference and resources](../../docs/hw2-results/inference.md)
and [artifact provenance](../../docs/hw2-results/provenance.json).

The custom feature-only prompt uses the identical ordered 50 candidate IDs and
three numeric features as control; the default Starter prompt has extra context
and is not an equivalent replacement.

The published run contains 100 sealed predictions: 77 valid LLM rankings and 23
deterministic fallbacks. These are Chen's recorded results, not a new execution
by the team wrappers. Existing responses and frozen source/configuration are
preserved; saved-run evaluation does not require rerunning inference.

Use [team features](../ranking/README.md) for the reusable interface and
[team evaluation](../evaluation/README.md) for supported saved artifacts and
accounting. [Independent Windows scoring is complete](../../docs/hw2-independent-verification.md)
using the handed-off Mac inputs and Python 3.10.11; all six means and published
paired statistics match exactly. Raw outputs were not replayed, bootstrap
intervals were not recomputed, and automated checks do not establish personal
arithmetic verification. Keep prompts, identities, response JSONL and weights
Git-ignored.
