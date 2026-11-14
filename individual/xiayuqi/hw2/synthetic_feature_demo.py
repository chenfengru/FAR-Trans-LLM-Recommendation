"""Synthetic-only demonstration; pinned parser, no model/runtime or real user data."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

from feature_prompt import build_feature_prompt, wrap_ranker_response

HERE = Path(__file__).resolve().parent
REVISION = "f6850861ea20a51e1fb018ee4e5f840c2ac759e0"
REFERENCE = HERE / "local" / f"instructor-reference-{REVISION}"


def synthetic_rows():
    """Explicitly invented fixtures; no feature estimation or experimental choices."""
    ids = [f"SYN{i:03}" for i in range(1, 51)]
    rows = [{"candidate_id": candidate_id, "prior_asset_buys": i % 4,
             "category_affinity": (i % 5) / 4,
             "normalized_popularity": (50 - i) / 50}
            for i, candidate_id in enumerate(ids)]
    return ids, rows


def load_pinned_parser():
    """Import unchanged parser after checking the local pin and source Git blobs."""
    if not REFERENCE.is_dir():
        raise RuntimeError("Pinned local reference is required; this demo never downloads it")
    prefix = ["git", "-c", f"safe.directory={REFERENCE.as_posix()}", "-C", str(REFERENCE)]
    head = subprocess.check_output(prefix + ["rev-parse", "HEAD"], text=True).strip()
    if head != REVISION:
        raise RuntimeError("Reference checkout is not at the requested pin")
    package = REFERENCE / "project/far-trans-llm"
    for name in ("ranker.py", "data_adapter.py"):
        expected = subprocess.check_output(prefix + ["rev-parse", f"{REVISION}:project/far-trans-llm/{name}"],
                                           text=True).strip()
        actual = subprocess.check_output(prefix + ["hash-object", str(package / name)], text=True).strip()
        if actual != expected:
            raise RuntimeError(f"Pinned reference source changed: {name}")
    previous_adapter = sys.modules.get("data_adapter")
    try:
        adapter_spec = importlib.util.spec_from_file_location("data_adapter", package / "data_adapter.py")
        adapter = importlib.util.module_from_spec(adapter_spec)
        adapter_spec.loader.exec_module(adapter)
        sys.modules["data_adapter"] = adapter
        spec = importlib.util.spec_from_file_location("pinned_synthetic_ranker", package / "ranker.py")
        ranker = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ranker)
    finally:
        if previous_adapter is None:
            sys.modules.pop("data_adapter", None)
        else:
            sys.modules["data_adapter"] = previous_adapter
    return ranker.parse_ranking


def demonstrate():
    ids, rows = synthetic_rows()
    prompt = build_feature_prompt(ids, rows)
    # Deliberately synthetic fake array, not a generated/model response.
    fake_raw = json.dumps(ids[:10])
    ranked_ids, parse_repaired = load_pinned_parser()(fake_raw, set(ids))
    envelope = wrap_ranker_response("SYNTHETIC_USER_ONLY", "a" * 64, ranked_ids, ids)
    return prompt, {"status": "synthetic_fixture_no_inference", "parser_revision": REVISION,
                    "fake_raw_response": fake_raw, "parse_repaired": parse_repaired,
                    "starter_response": envelope, "model_calls": 0}


def main():
    prompt, result = demonstrate()
    (HERE / "SYNTHETIC_FEATURE_PROMPT.txt").write_text(prompt + "\n", encoding="utf-8")
    (HERE / "synthetic-feature-demo.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(prompt)
    print("\nSYNTHETIC PARSER/ENVELOPE CHECK (not inference):")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
