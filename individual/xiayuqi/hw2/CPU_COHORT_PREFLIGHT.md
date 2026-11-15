# CPU continuation: accepted fence parsing and tokenizer-only cohort preflight

This note preserves the earlier local preflight and its original proposal-status
metadata. Subsequent GitHub inspection found Chen's explicit confirmation of all
four feature policies; see `TEAM_REVIEW_STATUS.md`. The original manifest and
hashes have not been silently rewritten, and the shared configurable API remains
an outstanding integration task.

## Decision

**Inference was not started: the conservative RAM gate failed.** No model was
loaded, no synthetic trial was repeated, no real-user generation occurred, and
no nDCG was calculated. All 100 frozen users were tokenized only. The environment
and cached tokenizer were reused without installation/download.

The user explicitly accepted the instructor parser's existing JSON extraction
from Markdown fences. A future response may therefore pass after that extraction,
while still recording its raw fenced format and `parse_repaired=true`. Require
the complete ten unique candidate strings after parsing; do not truncate a longer
array, fill missing IDs, or hide accepted repairs/fallbacks. This parsing decision
does not approve the pending feature-construction policies.

## Task-process cleanup and current memory

Windows process inspection found **zero Python processes and zero leftover trial
workers** before the check. No verified unnecessary task process existed to kill,
so no process was terminated. Unrelated applications were left untouched.

At the initial OS check, available RAM was about 4.337 GiB out of 13.856 GiB.
Process-group working-set observations included ChatGPT about 1.529 GiB, OpenCode
1.100 GiB, Chrome 0.817 GiB and other applications/services. These sums include
shared pages and are not an additive physical-memory accounting or justification
to terminate those unrelated applications.

The preflight process observed 4.573 GiB available before loading the tokenizer.
Five post-tokenization samples ranged from 4.258 to 4.269 GiB. Disk free on the
artifact drive was 109.162 GiB. No whole-environment hashing was performed: only
the manifest, protocol and a few relevant previous JSON records were checked.

## Input and source isolation

- Frozen ordered 100-user protocol and unchanged ordered CBF top-50 pools.
- One serialized real feature manifest, SHA-256:
  `57f5bb35982add551980a11031578c4011eeebf4a03f2417ec5a1327ff02d89c`.
- Manifest status remains **`proposed_pending_team_agreement`**.
- The tighter prompt instructions from synthetic validation 2 are retained;
  only each user's fixed IDs and serialized three numerical features replace the
  invented rows. No profile, asset names, raw history, dates or labels are added.
- Local tokenizer at model revision `c1899de289a04d12100db370d81485cdf75e47ca`,
  `Qwen2TokenizerFast`, with chat template and thinking disabled exactly as before.
- Only `AutoTokenizer` is used; no language-model class is constructed. No
  transactions or truth mappings are loaded. Protocol/context reads extract the
  frozen user order and candidate IDs; the feature reader validates the shared
  file rather than rebuilding features.
- Hugging Face/Transformers offline mode is explicit. No external model lookup,
  download, generation, metric computation, or user selection by future truth.

## Actual tokenizer measurements

| Input prompt statistic | Tokens |
| --- | ---: |
| Minimum | 1,342 |
| Median | 1,556 |
| P95 (nearest rank) | 1,566 |
| Maximum | **1,812** |
| First user in frozen order | 1,398 |
| Largest prompt plus 256 output allowance | **2,068** |

All 100 prompts fit the conservative 4,096-total-token resource ceiling. Original
user order, candidate membership and order are preserved; no truncation/sampling
or exclusion was used. The first-user prompt was prepared locally for token
inspection, but no user was sent to a model.

### Does 256 output tokens fit ten real candidate IDs?

The probes below are output-format capacity checks, not recommendations, scores,
or outputs from either ranking method:

| Probe | Tokens, excluding EOS unless stated |
| --- | ---: |
| Compact JSON array of each CBF pool's first ten IDs | 120–122 |
| Pretty JSON plus Markdown fence for those IDs | 145–147 |
| Stress sample using ten highest standalone-token-length IDs per pool | Up to 122 |
| Conservative bound for any ten compact IDs, including one EOS | **152** |

The upper bound uses the longest ten JSON-quoted ASCII ID byte lengths per pool,
plus commas/brackets. All IDs are ASCII, and the cached tokenizer's byte-level
decoder was verified. It is a structural capacity bound; the example/stress
arrays also measure actual tokenizer behavior. Thus 256 accommodates a ten-ID
array and the measured fenced forms. It cannot guarantee compliance or fit
arbitrarily long explanations. Fence extraction is accepted; excess IDs or other
invalid final rankings remain failures.

## Conservative resource gates

The prior verified model-worker high-water marks were 4.378 GiB working set and
4.851 GiB committed memory. Use the larger as a conservative FP32 budget base.

The pinned configuration gives conventional FP32 KV storage of:

```text
2 * 28 layers * 8 KV heads * 128 dimensions * 4 bytes = 229,376 bytes/token
```

Reference measured context/output: 1,083 + 87 = 1,170 tokens. Worst new allowance:
1,812 + 256 = 2,068 tokens. Budget an additional 898 tokens, about 0.192 GiB,
without relying on the fact that the previous lifetime peak was load-dominated.

```text
required available RAM = round up to 0.25 GiB(
    max(previous measured working-set peak, committed peak)
    + additional FP32 KV allowance
    + 2 GiB system reserve
)
with a minimum gate of 7 GiB
= 7.25 GiB
```

This is intentionally conservative, not a measured requirement for this exact
first real-user prompt.

| Gate | Observation | Result |
| --- | --- | --- |
| Frozen ordered users and 50-item pools | 100 valid users, unchanged pools | Pass |
| Prompt plus 256 <= 4,096 tokens | Maximum 2,068 | Pass |
| Ten-ID output capacity <= 256 | Structural bound 152 including EOS | Pass |
| Fenced example capacity <= 256 | Maximum 147 plus EOS | Pass |
| Stable available RAM >= 7.25 GiB | Minimum **4.258 GiB** | **Fail** |
| Free artifact disk >= 10 GiB | 109.162 GiB | Pass |
| No leftover task workers | 0 | Pass |

RAM shortfall during the sampled preflight was **2.992 GiB**. Even the larger
before-tokenizer availability of 4.573 GiB is below the gate. Inference was
therefore stopped before model loading, without an unsafe first-user attempt.
After the tokenizer process exited, a final OS check reported **4.649 GiB**
available (still about **2.601 GiB** below the gate), with zero task Python
processes remaining. No additional process cleanup was applicable.

For any subsequent single-request FP32 run, retain batch one, 256 output tokens,
the verified worker/tree handshake, a 5.5-GiB resident-process-tree cap, 180-second
generation timeout and 4,096-token total limit. Stop if available system RAM
falls below a conservative 2-GiB reserve. Recheck headroom immediately before
loading and before generation. No full-cohort generation is authorized by this
preflight.

## Next feasible optimization

There are no task-owned model workers to reclaim. Preserving FP32 would require
substantially more free RAM; unrelated applications were not closed to obtain it.

The next task-local memory optimization to investigate is **loading the already
cached BF16 checkpoint without FP32 upconversion**, which avoids part of the
loading/conversion overhead and approximately halves parameter storage. It would
reuse the same checkpoint and environment, not require a new download. However,
this AVX2 CPU's BF16 operator coverage and speed have not been validated; that is
not yet an established working configuration. First use non-model operator/
backend checks and recompute the memory gates; do not assume reduced weight size
guarantees an adequate peak. If it cannot meet the reserve/performance needs, a
supported pre-quantized CPU backend is a separate later option, not a change made
here. No lower-precision model was loaded or trialed in this step.

## Commands and artifacts

Actually executed from the worktree root:

```powershell
python -B -m unittest discover -s individual/xiayuqi/hw2 -p "test_cpu_cohort_preflight.py" -v
& "individual/xiayuqi/hw2/local/cpu-synthetic-trial/venv/Scripts/python.exe" -B individual/xiayuqi/hw2/cpu_cohort_preflight.py
```

**Five pure budget/prompt tests passed in 0.001 seconds.** The tokenizer load took
0.416548 seconds; the complete preflight took 17.558569 seconds, including 100
prompt measurements and five RAM samples. These are not inference timings.

New authored files: `cpu_cohort_preflight.py`, `test_cpu_cohort_preflight.py`, this
note, and aggregate `cpu-cohort-preflight-summary.json`.

Real user IDs/prompts and per-user lengths are Git-ignored in:

```text
local/cpu-cohort-preflight/prompts.jsonl
local/cpu-cohort-preflight/prompt-lengths.json
local/cpu-cohort-preflight/first-user-prompt.txt
local/cpu-cohort-preflight/task-process-inventory.json
```

Previous trial artifacts and feature/evaluation results remain unchanged. These
automated checks were AI-performed; no personal verification or agreement on the
feature-policy proposals is claimed. No synthetic trial was repeated, no real
user generation occurred, and no commit or push was made.
