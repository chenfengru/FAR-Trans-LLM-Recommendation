# Reproducibility record

The source base is `9b44c078ce60a524440ed9d66753e6eb30625ba6`; the teacher Starter upstream commit is `51337032503c56e3a28ef646a24aa016782e1bd3`. [provenance.json](provenance.json) gives full SHA-256 values for protocol, manifest, responses, adapter events, run identity, journal stream/tail, model weights, chat/prompt templates, dependency lock and saved aggregate evidence. A protocol content hash and the evaluation protocol file's byte hash are distinct by construction. The run identity hashes canonical metadata without its final newline; the journal stream hashes exact event bytes in order. Hashes identify private artifacts without publishing their contents.

The selected baseline is `outputs/hw2/chen_baseline_seed0_a`; the original and seed0_b baseline outputs remain untouched. Two earlier independent seed-0 Starter runs produced byte-identical contexts, SHA-256 `dec2d41c4ff52072b4f548102c102f0aacc743466204ccdf627f58f90e75427d`. The Mac protocol content hash is `50efd4aeb415ba6f0c66dd0793a7c2033cdc32a42b86b58eebbca3e81eaf3417`; platform-dependent CSV byte hashes were never forged or substituted.

The following are historical commands already executed, recorded for reproducibility; publication preparation did not execute them. Do not rerun them into the frozen directories.

```sh
PYTHONHASHSEED=0 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 .local/llm-venv/bin/python hw2/inference/cohort_runner.py --execute-full-cohort --baseline outputs/hw2/chen_baseline_seed0_a --manifest outputs/hw2/chen_manifest_seed0_pr9/manifest.json --control outputs/hw2/chen_control_seed0_pr9 --model .local/models/qwen25-7b-instruct-4bit/c26a38f6a37d0a51b4e9a1eb3026530fa35d9fed --prompt-source outputs/hw2/pr9-source-71c4a59/feature_prompt.py --run-dir outputs/hw2/chen_llm_full_phase2b

PYTHONHASHSEED=0 python3 third_party/teacher_far_trans/starter.py run --data-dir data --output-dir outputs/hw2/chen_llm_eval_phase3 --cutoff 2021-06-01 --horizon-days 30 --max-users 100 --cohort warm --candidate-count 50 --stage ranker --responses outputs/hw2/chen_llm_full_phase2b/responses.jsonl --on-invalid error
```

Both recorded processes exited 0. Evaluation used Python 3.10.11; inference used its isolated Python 3.12.12 environment. Exact bootstrap semantics and resampled-mean hashes are in [paired-analysis.md](paired-analysis.md) and [results.json](results.json). See [inference.md](inference.md) and [evaluation.md](evaluation.md) for timing scopes. Dependencies, model snapshot, prompt and inputs were frozen before full inference; labels were read only after seal verification. Shared feature-policy adoption remains a team decision; this experiment records the exact local contract rather than claiming universal agreement.

Independent local verification can hash the named artifacts against provenance, inspect the saved independent replay result, compare the frozen official metrics with results.json, and inspect the private arithmetic worksheet. For manual nDCG, mark Top-10 membership in distinct eligible truth, sum binary relevance/log2(rank+1), then divide by the ideal discounted sum for min(10, truth size). Keep identities and labels local. A personal check must actually be performed before being described as student verification.

Bit-identical cross-platform generation is not guaranteed by a seed alone: hardware, MLX, tokenizer, chat template and package versions matter. These results document one frozen Mac run. The supplied private data and model snapshot are prerequisites for independent replication; the public documents alone cannot reproduce record-level results.
