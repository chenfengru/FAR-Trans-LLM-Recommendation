"""Read-only independent audit of b268b8f native Journal/export artifacts.

No native Journal imports, filesystem emulation, models, labels or scoring.
This reader is source-specific, not an assertion about future native schemas.
It requires a caller-pinned full file inventory and a completed native run.
"""
from pathlib import Path

from hw3.evaluation import checks as c


class IncompleteNativeRun(c.InputError):
    """An incomplete run cannot be accepted as a paired formal handoff."""


def inventory(directory):
    root = Path(directory)
    c.require(not root.is_symlink(), "Native run root cannot be a symlink")
    result = {}
    for path in sorted(root.rglob("*")):
        c.require(not path.is_symlink(), "Native artifact cannot be a symlink")
        if path.is_file():
            result[path.relative_to(root).as_posix()] = c.sha(path.read_bytes())
    return result


def _document(path):
    raw = path.read_bytes()
    value = c.loads(raw)
    c.require(raw == c.canonical(value), "Noncanonical native document")
    return value


def _raw(path, bundle, record, eos_ids):
    content = path.read_bytes() if path.exists() else b""
    observed, chunks, terminal, previous, damaged, pin = [], [], None, "0" * 64, False, None
    for sequence, line in enumerate(content.splitlines(keepends=True)):
        if not line.endswith(b"\n"):
            damaged = True
            break  # original torn bytes are hashed/preserved, never repaired
        event = c.loads(line)
        c.fields(event, ("identity", "sequence", "previous", "type", "value", "sha256"), "spool event")
        body = {k: v for k, v in event.items() if k != "sha256"}
        c.require(line == c.canonical(event) and event["identity"] == bundle["identity"]
                  and event["sequence"] == sequence and event["previous"] == previous
                  and event["sha256"] == c.sha(c.canonical(body)) and terminal is None, "Spool hash chain differs")
        kind, value = event["type"], event["value"]
        if sequence == 0:
            c.require(kind == "start" and type(value) is dict
                      and set(value) in (set(), {"input_tokens_sha256"}), "Invalid spool start")
            pin = value.get("input_tokens_sha256")
        elif kind == "chunk":
            c.fields(value, ("text", "token"), "spool chunk")
            c.require(type(value["text"]) is str and type(value["token"]) is int and value["token"] >= 0,
                      "Invalid saved token fragment")
            chunks.append(value["text"])
            observed.append(value["token"])
        elif kind == "terminal":
            c.require(type(value) is dict and value.get("identity") == bundle["identity"], "Terminal identity differs")
            terminal = value
        else:
            raise c.InputError("Unknown spool event")
        previous = event["sha256"]
    text = "".join(chunks)
    result = record["result"]
    c.require(result["raw_text"] == text, "Saved result/spool text differs")
    if terminal is not None:
        c.require(terminal.get("raw_text") == text and terminal.get("terminal_token_id") == (observed[-1] if observed else None),
                  "Terminal fragments/token differ")
        c.require(terminal.get("terminal_token_is_eos") is (terminal.get("terminal_token_id") in eos_ids),
                  "Terminal EOS claim differs")
    if not record["parent_error"]:
        c.require(not damaged and terminal == result, "Unsealed terminal cannot be accepted without a forced failure")
    if not record["parent_error"] or pin is not None:
        c.require(pin == c.sha(c.canonical(bundle["tokens"])), "Actual input token pin differs")
    expected = dict(raw_text=text, observed_token_ids=observed, input_tokens_sha256=pin,
                    damaged_tail=damaged, spool_sha256=c.sha(content), spool_bytes=len(content))
    c.require(record["spool"] == expected, "Native spool evidence differs")


def _events(root, contract, bundles, records, native_bytes):
    if not (root / "events").is_dir():
        raise IncompleteNativeRun("Native journal events are missing")
    previous, index, pending, completed = "0" * 64, 0, False, False
    paths = [p for p in sorted((root / "events").iterdir()) if not p.name.startswith(".pending-")]
    for sequence, path in enumerate(paths):
        c.require(path.name == f"{sequence:06d}.json" and not completed, "Journal gap or event after completion")
        event = _document(path)
        c.fields(event, ("sequence", "previous", "contract_sha256", "payload", "sha256"), "journal event")
        body = {k: v for k, v in event.items() if k != "sha256"}
        c.require(event["sequence"] == sequence and event["previous"] == previous
                  and event["contract_sha256"] == c.sha(c.canonical(contract))
                  and event["sha256"] == c.sha(c.canonical(body)), "Journal hash chain differs")
        payload = event["payload"]
        if payload["type"] == "reserved":
            c.require(not pending and index < len(bundles) and payload == dict(
                type="reserved", identity=bundles[index]["identity"], attempt_number=1), "Duplicate or foreign reservation")
            pending = True
        elif payload["type"] == "sealed":
            c.require(pending and index < len(records) and payload == dict(type="sealed", record=records[index]),
                      "Seal differs from saved native record")
            index, pending = index + 1, False
        elif payload["type"] == "completed":
            c.require(not pending and index == len(bundles) and payload == dict(
                type="completed", native_sha256=c.sha(native_bytes)), "Invalid completion seal")
            completed = True
        else:
            raise c.InputError("Unknown journal event")
        previous = event["sha256"]
    if not completed or pending or index != len(bundles):
        raise IncompleteNativeRun("Native completion seal or paired attempts are incomplete")


def audit_saved_native(directory, inputs, expected_hashes):
    """Verify preserved bytes and recompute native/strict validity independently.

    Inventory pins attest to supplied bytes, not an authenticated producer. A
    production handoff must communicate its receipt checksum independently.
    """
    root = Path(directory)
    c.validate_inputs(inputs)
    c.require(type(expected_hashes) is dict and inventory(root) == expected_hashes, "Native file inventory differs")
    required = ("run.json", "bundles.json", "attempts-native.json", "attempts-normalized.json")
    if any(not (root / name).is_file() for name in required):
        raise IncompleteNativeRun("Native export is incomplete; no missing rows may be fabricated")
    contract, bundles, native, normalized = (_document(root / name) for name in required)
    c.require(contract["schema"] == "hw3-mlx-run-v1"
              and contract["protocol_hash"] == inputs["protocol"]["protocol_hash"]
              and contract["inputs_canonical_sha256"] == c.sha(c.canonical(inputs)), "Native run/input pin differs")
    c.require(native["schema"] == "hw3-native-attempts-v1"
              and native["contract_sha256"] == c.sha(c.canonical(contract)), "Native export contract differs")
    pairs = c.validate_attempts(normalized, inputs)
    routes = [(u, a) for u in inputs["protocol"]["users"] for a in c.ARMS]
    c.require(bool(routes), "Pinned native Journal does not support an empty run")
    records = native["records"]
    c.require(len(records) == len(bundles) == len(routes), "Native denominator differs")
    c.require([b["identity"] for b in bundles] == contract["bundle_identities"], "Bundle order differs")
    frozen = {r["user_id"]: r for r in inputs["users"]}
    projection = []
    native_complete = valid_count = fallback_count = 0
    for index, (bundle, record, route) in enumerate(zip(bundles, records, routes)):
        user, arm_name = route
        row, arm = frozen[user], frozen[user]["arms"][arm_name]
        c.require((bundle["user_id"], bundle["arm"]) == route
                  and bundle["identity"] == c.sha(c.canonical({k: v for k, v in bundle.items() if k != "identity"})),
                  "Bundle identity/routing differs")
        for field in ("candidate_ids", "aliases_by_position", "mapping_sha256", "settings_sha256"):
            c.require(bundle[field] == arm[field], "Bundle/input arm parity differs")
        c.require(bundle["control_asset_ids"] == row["control_asset_ids"]
                  and bundle["inputs_sha256"] == c.sha(c.canonical(inputs)), "Bundle Control/input pin differs")
        c.require(record["identity"] == bundle["identity"] and record["attempt_number"] == 1
                  and (record["user_id"], record["arm"]) == route, "Native attempt identity differs")
        result = record["result"]
        c.require(result["identity"] == bundle["identity"], "Result identity differs")
        error = record["parent_error"] or result.get("error")
        finish, eos = result.get("finish_reason"), result.get("terminal_token_is_eos")
        if error:
            status = "error"
        elif finish == "stop" and eos is True:
            status = "returned"
        elif finish == "length" or (finish == "stop" and eos is False):
            status = "truncated"
        else:
            status, error = "error", "unknown_native_completion"
        complete = not error and finish == "stop" and eos is True
        c.require(record["status"] == status and record["native_complete"] is complete, "Native completion/status claim differs")
        attempt = pairs[route]
        projection.append(dict(user_id=user, arm=arm_name, mapping_sha256=bundle["mapping_sha256"],
                               settings_sha256=bundle["settings_sha256"], status=status, raw_text=result["raw_text"]))
        valid, _, aliases = c.classify_raw(attempt, arm["aliases_by_position"])
        expected_ranking = c.inverse_valid(aliases, arm) if valid else list(row["control_asset_ids"])
        c.require(record["raw_valid"] is valid and record["final_asset_ids"] == expected_ranking
                  and record["fallback"] == (None if valid else "deterministic_control")
                  and record["repaired"] is False, "Native validity/fallback differs from independent interpretation")
        _raw(root / "raw" / f"{index:06d}.jsonl", bundle, record, contract["eos_token_ids"])
        native_complete += complete
        valid_count += valid
        fallback_count += not valid
    c.require(normalized["records"] == projection, "Normalized export is not the exact native projection")
    _events(root, contract, bundles, records, (root / "attempts-native.json").read_bytes())
    return {"users": len(inputs["protocol"]["users"]), "paired_records": len(pairs),
            "native_complete": native_complete, "raw_valid": valid_count, "fallback": fallback_count,
            "input_sha256": c.sha(c.canonical(inputs)), "inventory_sha256": c.sha(c.canonical(expected_hashes)),
            "recommendation_scores_calculated": False}
