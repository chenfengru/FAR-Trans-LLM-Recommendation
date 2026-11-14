# Actual local CPU trial — one synthetic generation

## Scope

This trial installed an isolated environment, downloaded the authorized pinned
open-weight model, and made **exactly one actual `model.generate()` call** on the
existing `SYNTHETIC_FEATURE_PROMPT.txt`. No real user, feature manifest, baseline
ranking, deterministic-control run, nDCG calculation, or 100-user run was used.
It is a hardware/format feasibility observation, not a recommendation experiment.

Code: `cpu_synthetic_trial.py`. Shareable aggregate evidence:
`cpu-synthetic-trial-summary.json`. All environment/cache/raw run artifacts stay
under ignored `local/cpu-synthetic-trial/`. Instructor code and existing evaluation
results were verified unchanged. No commit or push was made.

This records the original trial stage. Publication and the subsequently verified
teammate decisions are tracked in `TEAM_REVIEW_STATUS.md`; neither changes the
original measurements or implies a new inference run.

## Preflight evidence

- Windows 10 / AMD64, Python 3.13.14, AVX2 CPU.
- Original/global Torch was 2.14.0+cpu; CUDA unavailable.
- Free RAM at preflight: about 5.068 GiB; usable RAM about 13.856 GiB.
- Free disk at preflight: C: 28.387 GiB, D: 89.089 GiB, E: 111.518 GiB.
- No existing model/venv trial directory was overwritten.

The created venv has a different `sys.prefix` from `sys.base_prefix`, with no
system-site-packages sharing. Pip cache, Hugging Face cache, temporary files, raw
logs and downloaded weights are beneath the ignored trial directory.

## Exact model and installed dependencies

- Model: `Qwen/Qwen3-0.6B`.
- Requested **and resolved** revision: `c1899de289a04d12100db370d81485cdf75e47ca`.
- Downloaded `model.safetensors`: 1,503,300,328 bytes.
- Downloaded model-file SHA-256:
  `f47f71177f32bcd101b7573ec9171e6a57f4f4d31148d38e382306f42996874b`.
- Python 3.13.14; Torch **2.11.0+cpu**; Transformers **4.57.6**;
  huggingface-hub **0.36.2**; tokenizers **0.22.2**; safetensors **0.8.0**;
  accelerate **1.15.0**; psutil **7.2.2**.
- `pip check` passed; full installed versions are in local `pip-freeze.log`.

## Executed command sequence

From the worktree root:

```powershell
python -B individual/xiayuqi/hw2/cpu_synthetic_trial.py --role start
```

That orchestrated these subprocesses (paths shortened here; exact commands are
preserved in the local execution JSON/log files):

```text
python -m venv individual/xiayuqi/hw2/local/cpu-synthetic-trial/venv
<venv-python> -m pip install --disable-pip-version-check --no-input --index-url https://download.pytorch.org/whl/cpu torch==2.11.0+cpu
<venv-python> -m pip install --disable-pip-version-check --no-input transformers==4.57.6 accelerate psutil
<venv-python> -m pip check
<venv-python> -m pip freeze
<venv-python> -B individual/xiayuqi/hw2/cpu_synthetic_trial.py --role supervise
```

The worker calls `snapshot_download()` with the exact revision and an allowlist
of the seven required model/tokenizer/config files. Loading uses the downloaded
snapshot path with `local_files_only=True` and `trust_remote_code=False`.

The existing prompt is checked against the synthetic builder before use; no real
data files are opened by the generation worker. Prompt SHA-256, excluding its
terminal newline: `4f8199b59b4c411ab2deef7dcb32013b2c42ff063c659b96563c7b76bf5ff9b3`.

## Actual settings and timings

- CPU float32; batch size **1**; four compute threads; one interop thread.
- SDPA attention; eval/inference mode; greedy (`do_sample=False`); thinking off.
- **128 new-token cap**; input plus output budget limited to 4,096 tokens.
- No generation retry, model switch, or prompt adjustment.

| Measurement | Seconds |
| --- | ---: |
| Create isolated venv | 5.969298 |
| Install CPU Torch and its dependencies | 67.646830 |
| Install inference/monitoring dependencies | 36.298414 |
| Download pinned model/tokenizer/config snapshot | 137.726110 |
| Tokenizer load | 0.562589 |
| Model load | 1.341206 |
| Combined tokenizer/model load | 1.903795 |
| Actual generation, including prefill | **28.825444** |
| Supervised worker stage including download/import/load/generation | 178.710865 |

The tokenized input was **1,050 tokens**. Output was **128 tokens**, approximately
**4.4405 generated tokens/second** over the generate call. The output cap was
reached. These timings describe this one synthetic request, not a real-user pilot
or a cold/warm 100-user benchmark.

## Actual output and errors

The full unchanged response is stored in ignored `raw-output.txt` and `result.json`.
It begins with a JSON code fence and lists `SYN001` through `SYN016`, then stops
inside another `"SYN` string, without a closing array/fence. It exceeds the required
ten IDs and is truncated. The pinned instructor parser reports:

```text
ValueError: No JSON array found
```

Consequently `valid_ten_candidate_ids=false`; this is not a successful ranking.
No fallback or silent first-ten repair was applied. Increasing the token cap alone
has not been shown to solve the instruction-following problem.

The worker exited 0 and had no loading/generation exception. Two warnings were
recorded: `torch_dtype` is deprecated, and model-default temperature/top_p/top_k
settings may be ignored under greedy generation. Greedy decoding was explicit.

## Memory evidence and instrumentation failure

**The model process's peak memory was not successfully captured in this run.**
The original external observer followed Windows' venv launcher rather than its
real child interpreter. Its reported peak RSS of 3,584,000 bytes describes that
small launcher and **must not be presented as model-process memory**.

The recorder was corrected to traverse descendants. An attached observer was
also started, but the generation had already completed and the process exited;
that attempt logged `psutil.NoSuchProcess`. The actual generation peak cannot be
recovered retrospectively. The summary records it as JSON `null` with
`unavailable_due_to_instrumentation_error`; original logs remain unaltered.

Independent system-memory samples are valid observations:

- Available RAM before the worker: **5.010666 GiB**.
- Minimum available RAM observed during the worker: **0.810814 GiB**.

These are system-wide values and **are not converted into an asserted per-process
peak**. They show transient tight memory headroom but not an attributable model
allocation. No OOM or timeout was observed. The attempted bounds were a 5.5-GiB
worker RSS cap, system RAM below 1 GiB sustained for three seconds, 180-second
generation timeout, 300-second load timeout, and one-hour overall worker timeout.
The original RSS-cap observer was affected by the launcher error.

For any future separately authorized trial, the code now also reads the worker's
own Windows peak working set and committed-memory high-water marks immediately
after generation. No second generation was made to fill this measurement gap.
The generation-start marker prevents accidental additional calls in this directory.

## Feasibility conclusion

This computer **can load and execute Qwen3-0.6B on CPU** on a 1,050-token synthetic
prompt: one capped generation completed in 28.825 seconds without a runtime error.
However, it is **not yet a validated, safe real-user CPU pilot configuration**:

1. The required ten-ID output contract failed.
2. Peak model-process memory is unmeasured due to instrumentation failure.
3. System available RAM transiently fell to about 0.81 GiB, so real prompts with
   longer IDs/token sequences could have inadequate headroom.

A small real-user pilot is plausible only after obtaining more RAM headroom,
verifying the corrected self/process-tree memory monitoring, checking token
budgets, and agreeing valid-output/fallback handling. A full 100-user run is not
supported by this single observation. No user is being asked to run commands;
the requested one-generation local trial has finished and its failure evidence
is retained. Personal verification and research-policy agreement remain separate.
