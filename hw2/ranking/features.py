"""Team API/CLI for Xia Yuqi's historical three-feature interface.

Run from the repository root: python -B -m hw2.ranking.features --help
Calculation, serialization, validation and output policy stay in the original
individual/xiayuqi/hw2/feature_interface_v2.py implementation.
"""
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from hw2._yuqi_interfaces import load_implementation

_implementation = load_implementation("feature_interface_v2")

__all__ = [
    "POLICY_VERSION", "CONFIRMED_STATUS", "SHARED_DIGEST_SPEC",
    "build_artifacts", "load_baseline", "load_manifest", "validate_document",
    "rows_for_user", "prompt_for_user", "build_feature_prompt", "validate_feature_rows",
    "comparison_digests", "export_comparison_digests", "preflight_private_paths", "main",
]

# Direct aliases preserve signatures, return values and exceptions, without a
# second feature builder or a new default path/serialization/rounding policy.
for _name in __all__:
    globals()[_name] = getattr(_implementation, _name)

if __name__ == "__main__":
    main()
