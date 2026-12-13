"""Portable H3 demonstration/replay; never trains, generates or scores official data."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import types
from .common import strict_json

from individual.xiayuqi.cpu_track_a import fusion

CONFIG = Path(__file__).with_name("official433.json")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode()


def pinned(path, expected):
    raw = Path(path).read_bytes()
    require(sha(raw) == expected, "SHA-256 mismatch: " + Path(path).name)
    return raw


def ids(values, count=None):
    require(type(values) is list and all(type(v) is str and v and v == v.strip() for v in values),
            "invalid identifiers")
    require(len(values) == len(set(values)) and (count is None or len(values) == count),
            "duplicate or incorrect number of identifiers")
    return set(values)


def assemble(users, eligible, pools, cpu, llm, *, method, variant="H3", _fuser=None):
    """Combine already accepted original-asset rankings; no native acceptance claim."""
    require(bool(users), "empty cohort")
    ids(users)
    universe = ids(eligible)
    require(len(universe) >= 50, "eligible universe too small")
    require(len(users) == len(pools) == len(cpu) == len(llm), "cohort length mismatch")
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["method", "user_id", "rank", "ISIN"])
    implementation = fusion if _fuser is None else _fuser
    changed = members = 0
    for uid, p, c, l in zip(users, pools, cpu, llm):
        require(uid == p["user_id"] == c["user_id"] == l["user_id"], "roster/order mismatch")
        pool = p["ordered_candidates"]
        require(ids(pool, 50) <= universe, "ineligible candidate")
        require(ids(c["ranking"], 50) == set(pool), "CPU/pool mismatch")
        require(l["pool_sha256"] == sha(canonical(pool)), "LLM pool hash mismatch")
        require(ids(l["ranking"], 10) <= set(pool), "LLM/pool mismatch")
        ranked = implementation.fuse(c["ranking"], l["ranking"], variant=variant)
        require(ids(ranked, 10) <= set(pool), "invalid fused output")
        if variant == "H3":
            require(ranked[:3] == c["ranking"][:3], "protected prefix mismatch")
        ch = implementation.changes(c["ranking"][:10], ranked)
        changed += ch["order_changed"]
        members += ch["membership_changed"]
        writer.writerows((method, uid, rank, asset) for rank, asset in enumerate(ranked, 1))
    raw = stream.getvalue().encode("utf-8")
    return raw, dict(users=len(users), rows=10*len(users), order_changed=changed,
                     membership_changed=members, sha256=sha(raw), variant=variant,
                     model_calls=0, evaluator_calls=0)


def demo():
    pool = [f"DEMO{i:02d}" for i in range(1, 51)]
    users = ["DEMO_USER"]
    return assemble(users, pool, [dict(user_id=users[0], ordered_candidates=pool)],
                    [dict(user_id=users[0], ranking=pool)],
                    [dict(user_id=users[0], pool_sha256=sha(canonical(pool)), ranking=pool[10:20])],
                    method="synthetic_demo_h3")


def replay(cpu_dir, llm_file, config):
    pins = config["sha256"]
    cpu_dir = Path(cpu_dir)
    inventory = strict_json(pinned(cpu_dir / "INPUT-INVENTORY.json", pins["cpu_input_inventory"]))
    def read(name):
        raw = pinned(cpu_dir / name, inventory[name]["sha256"])
        require(len(raw) == inventory[name]["bytes"], "input size mismatch")
        return raw
    users = pinned(cpu_dir / "users.txt", pins["users"]).decode("utf-8-sig").splitlines()
    require(read("users.txt").decode("utf-8-sig").splitlines() == users, "user pin mismatch")
    eligible = strict_json(read("eligible.json"))
    pools = strict_json(read("inputs.json"))["records"]
    cpu = [strict_json(line) for line in pinned(cpu_dir / "rankings.full50.jsonl", pins["cpu_full50"]).splitlines()]
    llm = strict_json(pinned(llm_file, pins["llm_rankings"]))
    require(len(users) == config["users"] and len(eligible) == config["eligible_assets"], "official dimensions mismatch")
    # Versioned replay-only materialization: accept ONLY the exact frozen bytes,
    # or the CRLF-to-LF view whose digest is already the externally frozen pin.
    # Original source and all historical raw-byte guards remain untouched.
    source = Path(fusion.__file__).read_bytes()
    executed = source if sha(source) == pins["fusion_source"] else source.replace(b"\r\n", b"\n")
    require(sha(executed) == pins["fusion_source"], "frozen fusion source mismatch")
    module = types.ModuleType("frozen_replay_fusion")
    exec(compile(executed, "frozen-replay-fusion", "exec"), module.__dict__)
    raw, summary = assemble(users, eligible, pools, cpu, llm, method=config["method"], _fuser=module)
    summary['fusion_source_binding'] = dict(raw_sha256=sha(source), executed_sha256=sha(executed),
        expected_sha256=pins['fusion_source'], lf_materialized_in_memory=source != executed,
        historical_source_modified=False)
    require(summary["sha256"] == pins["predictions"], "frozen prediction bytes not reproduced")
    return raw, summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    d = sub.add_parser("demo", help="invented users/assets, actual H3 function")
    d.add_argument("--output", type=Path)
    v = sub.add_parser("verify", help="check existing official CSV bytes, no scoring")
    v.add_argument("--predictions", type=Path, required=True)
    a = sub.add_parser("assemble", help="combine your own previously accepted saved rankings")
    a.add_argument("--bundle", type=Path, required=True)
    a.add_argument("--sha256", required=True)
    a.add_argument("--variant", choices=("H1", "H2", "H3"), default="H3")
    a.add_argument("--output", type=Path, required=True)
    r = sub.add_parser("replay", help="reassemble fixed official CSV from authenticated saved ranks")
    r.add_argument("--cpu-dir", type=Path, required=True)
    r.add_argument("--llm-rankings", type=Path, required=True)
    r.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    config = strict_json(CONFIG.read_bytes())
    if args.command == "verify":
        raw = pinned(args.predictions, config["sha256"]["predictions"])
        print(json.dumps(dict(status="byte_match", sha256=sha(raw), bytes=len(raw), evaluator_calls=0), indent=2))
        return
    if args.command == "demo":
        raw, summary = demo()
    elif args.command == "assemble":
        bundle = strict_json(pinned(args.bundle, args.sha256))
        require(set(bundle) == {"users", "eligible", "pools", "cpu", "llm"}, "bundle schema mismatch")
        raw, summary = assemble(**bundle, method="reusable_" + args.variant.lower(), variant=args.variant)
    else:
        raw, summary = replay(args.cpu_dir, args.llm_rankings, config)
    if args.output is not None:
        with args.output.open("xb") as f:
            f.write(raw)
    scopes = {"demo": "synthetic_demo", "assemble": "caller_supplied_rankings", "replay": "frozen_saved_ranking_replay"}
    print(json.dumps(dict(scope=scopes[args.command], **summary), indent=2))


if __name__ == "__main__":
    main()
