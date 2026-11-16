"""Import Xia Yuqi's unchanged implementations with their historical flat imports.

The temporary search path is used only during import. Preload the feature module
for the evaluator's deferred feature-contract import, then restore sys.path.
Both old scripts and team entry points share the same cached module objects.
"""
import importlib
import sys
from pathlib import Path

IMPLEMENTATION_DIR = Path(__file__).resolve().parents[1] / "individual/xiayuqi/hw2"
_MODULES = ("audit_coverage", "feature_prompt", "feature_manifest", "feature_interface_v2", "evaluate_runs")


def load_implementation(name):
    if name not in ("feature_interface_v2", "evaluate_runs"):
        raise ValueError(f"Unsupported team implementation: {name}")
    # Never silently reuse an unrelated module with one of these flat names.
    for module_name in _MODULES:
        cached = sys.modules.get(module_name)
        if cached is not None:
            source = getattr(cached, "__file__", None)
            if source is None or Path(source).resolve() != IMPLEMENTATION_DIR / f"{module_name}.py":
                raise ImportError(f"Conflicting module already loaded: {module_name}")
    previous = sys.path[:]
    try:
        sys.path.insert(0, str(IMPLEMENTATION_DIR))
        importlib.import_module("feature_interface_v2")
        return importlib.import_module(name)
    finally:
        sys.path[:] = previous
