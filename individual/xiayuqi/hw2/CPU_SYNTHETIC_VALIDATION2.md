# Additional synthetic-only CPU validation — exactly one generation

## Scope and preservation

The second run is isolated in ignored `local/cpu-synthetic-validation-2/`. It
reuses the first run's existing venv and cached pinned checkpoint read-only.
The first run's entire directory (27,526 files, including its venv, weights,
logs and raw output) was SHA-256 inventoried before and after and is unchanged.
The first trial's code, summary and notes were protected separately and unchanged.

No dependency installation or download occurred. No real user was processed,
no nDCG was calculated, and no commit or push was made. This is synthetic format
and resource evidence, not a recommendation-quality result or team approval.

The no-commit statement describes the original trial stage. These historical
records are now being published for review; see `TEAM_REVIEW_STATUS.md` for
current PR/policy status rather than inferring it from old artifact labels.

## Commands and settings

From the Session 2 worktree root, the actual commands were:

```powershell
python -B individual/xiayuqi/hw2/cpu_synthetic_validation2.py --role start
python -B individual/xiayuqi/hw2/cpu_synthetic_validation2.py --role summarize
```

The first command starts an orchestrator, then the venv-based process-tree
supervisor and model worker. The second reads evidence and validates it again
without loading a model or making another generation. A fresh output directory
is required; existing artifacts and the exclusive generation marker are preserved.

Unchanged inference settings: Qwen/Qwen3-0.6B at revision
`c1899de289a04d12100db370d81485cdf75e47ca`; CPU float32; batch one; four compute
threads / one interop thread; SDPA; greedy generation; thinking disabled; KV cache
enabled. Same isolated Python 3.13.14, Torch 2.11.0+cpu, Transformers 4.57.6,
huggingface-hub 0.36.2, tokenizers 0.22.2, safetensors 0.8.0, accelerate 1.15.0,
and psutil 7.2.2. Local/offline loading and `trust_remote_code=False` were retained.

Only the requested changes were made: stronger output instructions and a
**256-token output cap**. The same invented 50 candidate IDs and feature values
were used. The prompt explicitly says exactly TEN, one compact JSON array, stop
after the tenth ID, no Markdown, fences, explanations or extra IDs.

## Monitor verified before generation

The worker reports its actual `os.getpid()` and a unique nonce after loading the
model, then waits. The supervisor recursively enumerates the launched Windows
venv process tree, checks the reported PID belongs to it and has a loaded-model
working set, and acknowledges the matching PID/nonce. Generation cannot start
before this acknowledgement. The summarizer verifies its timestamp precedes the
generation-start marker.

For this run:

- Venv launcher PID: **28836**.
- Actual model worker PID: **25440**.
- Both were present in the observed tree before generation.
- The worker and external observer independently reported matching OS peak
  working-set high-water marks. The worker also records its own peak after
  generation, removing the first trial's launcher-only measurement ambiguity.
- The observer samples the process tree and system memory at a nominal 50-ms
  interval and records per-PID high-water marks. It observed 12 PIDs across the
  run, including short-lived Git helpers used by pinned-parser verification.

Evidence is preserved in `monitor-verified.json`, `worker-ready.json`,
`generation-started.json`, `monitor.json`, and `result.json` under the new local
run directory.

## Actual measured results

| Measurement | Result |
| --- | ---: |
| Actual generation calls | **1** |
| New model download | 0 seconds; cached snapshot reused |
| Tokenizer load | 0.513313 s |
| Model load | 2.974684 s |
| Generation, including prefill | **27.555428 s** |
| Supervised worker duration | 43.951579 s |
| Orchestration including post-run preservation hashing | 93.285619 s |
| Input tokens | 1,083 |
| Output tokens | **87 / 256 cap** |
| Generated tokens per second over generate call | 3.1573 |
| Termination | **EOS**, token ID 151645 |
| Output cap reached | **No** |
| Model-worker peak working set | **4,700,454,912 bytes = 4.377640 GiB** |
| Model-worker peak committed memory | **5,209,022,464 bytes = 4.851280 GiB** |
| Sampled peak whole process-tree resident memory | 4,685,074,432 bytes |
| System available RAM before worker | 3.584911 GiB |
| Minimum sampled available system RAM | **17,399,808 bytes = 16.59375 MiB** |
| Runtime exceptions / return code | None / 0 |

Working-set and committed-memory peaks are whole-process lifetime measurements,
including loading. The OS high-water marks can exceed the external sampled tree
maximum because a short peak may fall between samples. The peak was already
recorded before generation and stayed unchanged afterwards. System available
RAM is a separate system-wide observation, not an inferred process allocation.

## Raw output and complete validation

The exact unchanged output is in `local/cpu-synthetic-validation-2/raw-output.txt`.
It is a fenced, multiline JSON array containing exactly `SYN001` through `SYN010`.

- **Instructor parser:** accepted the complete array; `parse_repaired=true`
  because its existing parser stripped the Markdown fence.
- **Parsed ten-ID contract:** passes exactly ten strings, uniqueness, candidate
  membership, and preservation of returned order.
- **Strict raw compact-JSON/no-Markdown contract:** **fails**. `json.loads(raw)`
  cannot accept the fences, and the response is pretty-printed rather than compact.
- No first-ten truncation, ID dropping, fill, reranking, transport retry, or second
  generation was used. Fence extraction is explicitly reported rather than hidden.

The raw response begins and ends with a Markdown code fence despite the tightened
instruction. This improvement over the first truncated, overlong response is not
a pass of the complete requested raw format. Both observations must be retained.

Warnings are unchanged: `torch_dtype` deprecation, and model-default sampling
parameters ignored under explicit greedy decoding. No OOM/timeout occurred.

## Feasibility conclusion

The runtime can execute the model and produce a bounded, ten-ID answer after
the instructor's existing fence extraction. Memory instrumentation is now
verified. However, this evidence **does not support starting a real-user pilot
at the current system load**:

1. The strict native compact-JSON format still fails; accepting fence extraction
   must be an explicit parser/repair policy, not silently labeled raw compliance.
2. System available RAM transiently dropped to about 16.6 MiB. The completed run
   does not establish safe headroom for longer real-user prompts or repeated runs.

A subsequent small real-user pilot would require substantially more available
RAM (the earlier approximately 7-GiB free preflight proposal remains a reasonable
gate), all prompt token budgets checked, the verified monitor retained, and
agreed parsing/fallback behavior and feature policy. No real-user performance,
pilot completion or 100-user feasibility is claimed from this one synthetic run.

Authored artifacts are `cpu_synthetic_validation2.py`, this note, and aggregate
`cpu-synthetic-validation2-summary.json`. Full prompts, raw responses, PID logs,
first-run preservation inventories and monitoring evidence remain Git-ignored.
The AI agent performed these checks; personal verification remains separate.
