# Homework 2: frozen Qwen reranking results

The frozen Qwen2.5-7B-Instruct system with deterministic fallback achieved mean nDCG@10 **0.0158** over 100 users, compared with **0.0265** for deterministic Control. The paired difference was −0.0107; its paired bootstrap 95% interval [−0.0289, 0.0012] includes zero. This experiment does not establish an improvement.

The real local MLX run produced 77 valid rankings and 23 deterministic fallbacks. All 100 users remain in the primary result, including 89 with empty future-purchase truth. No new inference or evaluation was performed to prepare this publication.

- [Inference and resources](inference.md)
- [Six-method evaluation](evaluation.md)
- [Paired comparison and uncertainty](paired-analysis.md)
- [Failures and fallback](failures.md)
- [Anonymized error analysis](error-analysis.md)
- [Reproducibility and historical commands](reproducibility.md)
- [Full-precision aggregate results](results.json)
- [Artifact provenance and hashes](provenance.json)

The student's original scoring implementation was initially developed with ChatGPT, then tested and committed by the student. Later Codex-assisted work implemented and verified the MLX experiment. The saved checks are AI-executed evidence; they do not establish the student's personal arithmetic verification.

These documents contain aggregate results and three anonymous case summaries. Customer/asset identifiers, record-level labels, feature tables, predictions, rendered prompts, raw responses, weights and session logs remain local. Original source and frozen artifacts are preserved. No method or prompt was selected using the evaluated cohort's recommendation quality.
