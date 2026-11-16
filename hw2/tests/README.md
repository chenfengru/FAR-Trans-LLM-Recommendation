# Synthetic Homework 2 tests

Existing team tests cover deterministic scoring/plugins/control and inference
contracts using synthetic inputs or mocked workers. Xia Yuqi's original feature,
prompt and evaluator tests remain under `individual/xiayuqi/hw2/`.

`test_team_entrypoints.py` reuses Yuqi's invented-data fixtures to compare the
original scripts, team module CLIs and team direct-script CLIs. It checks exact
feature/context/audit/digest bytes, six-method aggregates and 15 pairs, private
pair rows, accounting/timing, argument/seed/hash/order/accounting errors,
ignored-directory/child-exception safeguards and no overwrite. API objects are
direct aliases, and the import bridge restores the path and rejects module
collisions. Only elapsed process measurements/PIDs and actual command provenance
are expected to differ across independent launches.

Run the integration tests from the repository root in a **fresh seed-0 process**
so fixture and subprocess candidate generation use the same hash seed:

```powershell
$env:PYTHONHASHSEED = "0"
python -B -m unittest discover -s hw2/tests -p "test_team_entrypoints.py" -v
```

For the full team synthetic suite use `-p "test_*.py"` on its supported POSIX
environment. Existing inference/journal tests import `fcntl` / `resource` and
cannot all be collected on Windows; the entry-point suite above is independent
of those Mac/POSIX runtime modules. Existing individual
regression suites and instructor tests retain their original commands and
implementations. These tests do not use real cohort data or call a model.

Retained entry-point validation: **9 tests passed in 16.927 seconds**. The four
Python code/test files match their validated SHA-256 values; publication changes
only documentation, so these passing tests were not repeated. The broader
Windows discovery passed 26 existing tests but had three POSIX-dependent module
import errors; it is not a fully passing Windows inference suite.

Separate from synthetic tests, [independent Windows saved-prediction scoring](../../docs/hw2-independent-verification.md)
completed on the handed-off Mac data/frozen inputs using Python 3.10.11, with
exact agreement on all six means and published paired statistics. Raw outputs
were not replayed, bootstrap intervals were not recomputed, and automated checks
do not establish personal arithmetic verification.
