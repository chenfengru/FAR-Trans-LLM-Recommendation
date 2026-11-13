# Executed instructor baseline results

Executed on 13 November 2026 with Python 3.13.14, Windows 10, 64-bit AMD64.
These are this workspace's actual measurements, not copied reference scores.
See [README.md](README.md) for reproduction and [run-summary.json](run-summary.json)
for full-precision aggregate values, exact interpreter/commands, timestamps,
source hashes, and return codes.

## Checks and elapsed time

- All 58 instructor tests passed; suite-reported time: 5.200 seconds.
- Externally measured test subprocess wall time: 5.513909 seconds.
- Externally measured complete four-baseline run wall time: 7.495418 seconds.
- Both subprocess exit codes: 0. No execution errors occurred.
- Timing includes interpreter startup; per-method times were not measured.
- The instructor excludes 38,019 reconstructed initial-position rows.
- No custom method was supplied; `custom_failures` is empty, not a measured LLM failure rate.

## Default protocol and results

Warm cohort, 100 users, cutoff 2021-06-01, 30-day truth window ending
2021-07-01 exclusive, repeats allowed, Top-10, 50 CBF candidates for the
reranker interface. Empty truth counts as zero in the all-user mean.

| Method | Users | Future-purchase users | Empty truth | nDCG@10 all | nDCG@10 nonempty |
| --- | ---: | ---: | ---: | ---: | ---: |
| Popularity | 100 | 11 | 89 | 0.0286 | 0.2599 |
| CBF | 100 | 11 | 89 | 0.0201 | 0.1827 |
| Latest buy | 100 | 11 | 89 | 0.0277 | 0.2520 |
| Latest buy or sell | 100 | 11 | 89 | 0.0271 | 0.2464 |

Full protocol SHA-256:

```text
7d4a2c42b747dbb058afcfdc62d8339f19242a4c2c72c433f4926684df93ad3f
```

Raw artifacts and logs remain under Git-ignored `local/`. No user-level data
is included in this summary. These teaching results measure purchase prediction,
not investment suitability or profitability. No LLM comparison has been run.

## Source identity verification

Upstream commit: `51337032503c56e3a28ef646a24aa016782e1bd3`.
Each copied instructor file has the same Git blob ID as upstream:

| File | Git blob ID |
| --- | --- |
| `starter.py` | `20abb432650f1a381f09d4c07587f24ad8ab9ad0` |
| `extensions.py` | `ac5c997d1b9b764375919830290441419064930a` |
| `test_starter.py` | `b6c84fb49e3de099508d5c1df7bce4f1122c488b` |
| `README.md` | `59be60ded016e6d002bbd12ea757166a90645ea3` |
| `ANNOUNCEMENT.md` | `7299d3ec7bd5a4df9b24ab5a8a52e17249316944` |

The agent performed the execution and source checks. Xia Yuqi's independent
personal verification remains distinct from these AI-performed checks.
