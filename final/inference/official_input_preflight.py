"""Read-only official Final input preflight; no generation or prediction files.

Loads a pinned, independently validated original-ISIN input bundle, checks
the proposed alias-only model view, and prints aggregate/hash evidence only.
No original IDs, user IDs, prompts, or private paths are printed or saved.
"""
import argparse
import hashlib
import json

from .official_input_adapter import (
    INVENTORY_SHA256, METHOD_PROPOSED, load_verified_bundle, prepare_user,
)

CONTRACT = "final-original-input-alias-preflight-v1"


def preflight(bundle_dir, user_index=0, all_users=False):
    if type(user_index) is not int or user_index < 0:
        raise ValueError("Invalid user index")
    if type(all_users) is not bool:
        raise ValueError("Invalid all-users flag")
    # Full seven-payload and schema/Control validation happens here, *before*
    # preparing even the first user's model-facing view.
    bundle = load_verified_bundle(bundle_dir, INVENTORY_SHA256)
    if user_index >= len(bundle.users):
        raise ValueError("User index outside official cohort")
    indices = range(len(bundle.users)) if all_users else (user_index,)
    sealed_views = []
    for index in indices:
        prepared = prepare_user(bundle, index)
        originals = tuple(bundle.entries[index]["candidate_ids"])
        aliases = prepared["aliases"]
        if (len(aliases) != 50 or len(set(aliases)) != 50
                or tuple(prepared["inverse"][alias] for alias in aliases) != originals
                or tuple(prepared["control_top10"])
                    != tuple(bundle.controls[index]["control_top10"])
                or any(json.dumps(cid) in prepared["prompt"] for cid in originals)
                or json.dumps(bundle.users[index]) in prepared["prompt"]):
            raise ValueError("Alias/original/private-prompt boundary differs")
        sealed_views.append({
            "index": index,
            "mapping_sha256": prepared["mapping_sha256"],
            "prompt_sha256": prepared["prompt_sha256"],
        })
    aggregate_sha = hashlib.sha256(
        json.dumps(sealed_views, sort_keys=True, separators=(",", ":"))
        .encode("utf-8")
    ).hexdigest()
    return {
        "contract": CONTRACT,
        "input_only": True,
        "inventory_sha256": bundle.inventory_sha256,
        "validated_users": len(bundle.users),
        "validated_feature_rows": bundle.validation["feature_rows"],
        "validated_control_orders": bundle.validation["control_orders"],
        "prepared_users": len(sealed_views),
        "first_prepared_index": sealed_views[0]["index"],
        "first_mapping_sha256": sealed_views[0]["mapping_sha256"],
        "first_prompt_sha256": sealed_views[0]["prompt_sha256"],
        "ordered_view_digests_sha256": aggregate_sha,
        "alias_policy_proposed": "C01..C50_by_frozen_candidate_position_v1",
        "method_label_proposed": METHOD_PROPOSED,
        "model_calls": 0,
        "prediction_rows_written": 0,
        "alias_and_serving_policy_status": "model_view_proposed_serving_pending_joint_approval",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle-dir", required=True)
    parser.add_argument("--user-index", type=int, default=0)
    parser.add_argument("--all-users", action="store_true",
                        help="Audit all 500 model-facing mappings, still without inference")
    args = parser.parse_args()
    try:
        result = preflight(args.bundle_dir, args.user_index, args.all_users)
    except (OSError, ValueError, KeyError, TypeError) as error:
        # Never print an exception message: private IDs/paths may be embedded.
        parser.exit(2, "Official input preflight refused (" +
                    type(error).__name__ + "); no private records printed.\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
