"""Team API/CLI for Xia Yuqi's independent saved-run six-method evaluator.

Run from the repository root: python -B -m hw2.evaluation.evaluate_runs --help
No inference or preparation is performed. The original evaluator owns all
scoring, pairing, accounting, provenance and private-output behavior.
"""
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from hw2._yuqi_interfaces import load_implementation

_implementation = load_implementation("evaluate_runs")

__all__ = [
    "BASELINES", "PAIR_TIE_TOLERANCE", "evaluate_artifacts", "paired_comparisons",
    "validate_protocol", "validate_contexts", "validate_predictions", "validate_scores",
    "validate_events", "validate_feature_binding", "phase_timings", "markdown",
    "validate_private_output", "main",
]

for _name in __all__:
    globals()[_name] = getattr(_implementation, _name)

if __name__ == "__main__":
    main()
