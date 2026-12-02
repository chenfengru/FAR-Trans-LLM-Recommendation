# Frozen Final evaluation publication

- [REPORT.md](REPORT.md): aggregate result, comparator attribution and verification limits.
- [metrics.json](metrics.json): full-precision aggregates and absolute differences.
- [provenance.json](provenance.json): executed source identities and private artifact seals, not the private artifacts.
- [score_once.py](score_once.py): **byte-exact historical independent scoring source**, SHA-256 1ebca3cd692b9c38c6f0cb3f0e98e8906a5c296afd09991839c53072949e64f2. Standard library only; independently reconstructs eligible truth and nDCG, then invokes the unchanged official evaluator for each method. No starter metric imports are used by the independent calculation.
- SHA256SUMS: checksums of the five publication payloads. This is distinct from the original input, delivery and private audit inventories.

## Historical script layout and reproduction

The script intentionally retains its original relative layout and no-overwrite/single-pass guards; it is an execution snapshot, not an installed CLI. **Do not run it directly from this documentation directory or against the completed audit.**

For an authorized fresh reproduction, place its unchanged bytes at outputs/<fresh-private-audit>/score_once.py in a complete project checkout. Provide:

1. The unchanged official package at session/s4/FAR_Trans_FKN_Final and the exact protocol/evaluator/starter/users file pins in provenance.json.
2. The four exact official data files at data/final-official-lf-20261128.
3. The accepted frozen prediction delivery at outputs/<fresh-private-audit>/extracted/original/a0-official-20261201-run01/.
4. The immutable input bundle with saved control.jsonl at outputs/final-original-asset-inputs-20261130/.
5. A genuine PASS acceptance-receipt.json for those same frozen artifacts in the fresh audit directory, produced by the independent acceptance workflow (PR #37 dependency 5a692448b35a4b43d95fa332fa5e75858321b202). A hand-written PASS marker is not a substitute for acceptance.

Then use a normal Python interpreter, without -O (the historical script uses assertions), from the project root:

```sh
python -B outputs/<fresh-private-audit>/score_once.py
```

This accesses actual labels and writes private truth/per-user files, extracted Control CSV, aggregate metrics and official cross-checks locally. Use Git-ignored private storage. The existing completed audit must not be overwritten. These are instructions for reproducibility, **not a request to repeat the completed scoring**. Recorded commands/environment remain private; the publication does not invent an unrecorded interpreter version.

The original evaluation is complete. Publishing this snapshot neither launches a new evaluation nor selects a final submission method.
