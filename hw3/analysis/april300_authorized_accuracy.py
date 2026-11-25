"""Run the separately authorized April historical scoring, with no model execution."""

import argparse
from datetime import datetime, timezone
import math
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time

from hw3.analysis import april300_accuracy_handoff as handoff
from hw3.analysis.april300_baselines import build_baselines
from hw3.analysis.april300_truth_adapter import CUTOFF, END_EXCLUSIVE, build_truth
from hw3.evaluation import checks as c
from hw3.evaluation import independent_eval as independent

ROOT = Path(__file__).resolve().parents[2]
REPOSITORY = "chenfengru/FAR-Trans-LLM-Recommendation"
PARENT = "91dec484efb37c639189513741c853e58262f5ab"
AUTH_ID = 7111799152
AUTH_URL = f"https://github.com/{REPOSITORY}/pull/27#issuecomment-{AUTH_ID}"
AUTH_ISSUE_URL = f"https://api.github.com/repos/{REPOSITORY}/issues/27"
AUTH_BODY_SHA256 = "db828afb057b5515426e8ea7498bc34ce005d2b21ecce168c5118011255f4516"
AUTH_TIMESTAMP = "2026-11-23T19:34:36Z"
DATA_PROVENANCE_SHA256 = "c1ec2ba25762eeb59103ad36d94ebbfd37995d7fcd765e8128420c8568686647"
CSV_NAMES = frozenset({"asset_information.csv", "close_prices.csv", "customer_information.csv", "transactions.csv"})
CSV_PINS = {
    "asset_information.csv": "0eaceaa9611d97b87d1d43b57fbce94aedc523f43097280275d86bcd1cf80965",
    "close_prices.csv": "246a680d0b48c3c61267e80c602bb4214626540d520eea5b21a75135d769ef3c",
    "customer_information.csv": "24ac856b665cf8ff46d86aee8ae7acf2a93636975be68b8fa63efa59e6adcc23",
    "transactions.csv": "49e88efa8845bb8d486622eac8f12c701f83dc4602e9d240cc5af14a8290264b",
}
TEST_FILE = "hw3/tests/test_april300_authorized_accuracy.py"
RUNNER_FILE = "hw3/analysis/april300_authorized_accuracy.py"


def validate_authorization(comment):
    """Validate the exact, separately recorded owner approval."""
    c.require(comment.get("id") == AUTH_ID and comment.get("html_url") == AUTH_URL
              and comment.get("issue_url") == AUTH_ISSUE_URL and comment.get("user", {}).get("id") == 232742402
              and comment.get("user", {}).get("login") == "chenfengru"
              and comment.get("created_at") == comment.get("updated_at") == AUTH_TIMESTAMP,
              "Historical authorization comment identity differs")
    body = comment.get("body")
    c.require(isinstance(body, str) and c.sha(body.encode("utf-8")) == AUTH_BODY_SHA256,
              "Historical authorization text differs")
    return {"url": AUTH_URL, "account_id": 232742402, "timestamp_utc": AUTH_TIMESTAMP,
            "body_sha256": AUTH_BODY_SHA256}


def get_authorization():
    """Authenticate only this GitHub comment before entering the local scoring guard."""
    env = dict(os.environ, GH_PROMPT_DISABLED="1", GH_NO_UPDATE_NOTIFIER="1")
    raw = subprocess.check_output(
        ["gh", "api", "--hostname", "github.com", "--method", "GET",
         f"repos/{REPOSITORY}/issues/comments/{AUTH_ID}"], env=env, timeout=20,
    )
    return validate_authorization(c.loads(raw))


def verify_csv_sources(directory, pins):
    """Read only the four explicitly pinned raw files and require exact bytes."""
    directory = Path(directory)
    c.require(directory.is_dir() and directory.resolve() == directory.absolute(),
              "Historical CSV directory is missing or linked")
    c.require(set(pins) == CSV_NAMES, "Expected exactly four historical CSV pins")
    observed = {}
    for name in sorted(CSV_NAMES):
        c.checksum(pins[name])
        path = directory / name
        c.require(path.is_file() and path.resolve() == path.absolute(), "Missing or linked historical CSV")
        with path.open("rb") as stream:
            observed[name] = _stream_sha(stream)
        c.require(observed[name] == pins[name], f"Historical CSV digest differs for {name}")
    return observed


def _stream_sha(stream):
    from hashlib import sha256
    digest = sha256()
    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
        digest.update(chunk)
    return digest.hexdigest()


def historical_guard(output, data_dir, pins):
    """Limit the auditable inputs to the approved CSVs and protect saved artifacts."""
    output = Path(output).resolve()
    data_dir = Path(data_dir).resolve()

    def writable(value):
        c.require(Path(os.fsdecode(value)).resolve().is_relative_to(output),
                  "Cannot write outside the fresh private evaluation directory")

    def hook(event, args):
        if event == "import" and args[0].split(".")[0] in handoff.MODEL_IMPORTS:
            raise PermissionError("Model import forbidden")
        if event.startswith("socket.") or event in {"os.system", "os.posix_spawn"}:
            raise PermissionError("Network and shell execution forbidden during scoring")
        if event == "subprocess.Popen":
            program, command = args[:2]
            c.require(Path(os.fsdecode(program)).name == "git" and command[1] == "-C"
                      and (command[3] in {"show", "rev-parse", "check-ignore", "ls-files", "diff"}
                           or command[3:5] == ["worktree", "list"]), "Only read-only local Git is permitted")
        if event == "open" and isinstance(args[0], (str, bytes)):
            path = Path(os.fsdecode(args[0])).resolve()
            suffix = path.suffix.lower()
            if suffix in {".csv", ".tsv", ".parquet", ".npz", ".feather"}:
                c.require(path.parent == data_dir and path.name in CSV_NAMES and path.name in pins,
                          "CSV is outside the authorized historical source")
            c.require(suffix not in {".safetensors", ".gguf", ".pt", ".pth", ".zip"}
                      and (not any(token in path.name.lower() for token in ("truth", "hidden", "leaderboard"))
                           or path.is_relative_to(output) or suffix == ".py"),
                      "Model, pre-existing truth or official data access forbidden")
            if args[2] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
                writable(args[0])
        if event in {"os.remove", "os.rmdir", "os.mkdir", "os.chmod", "os.chown", "os.utime"}:
            writable(args[0])
        if event in {"os.rename", "os.link", "os.symlink"}:
            writable(args[0])
            writable(args[1])
    return hook


def score_authorized(predictions, directory, csv_pins):
    """Verified-file scoring core. The entry point authenticates the owner first."""
    original = verify_csv_sources(directory, csv_pins)
    started = time.perf_counter()
    truth = build_truth(directory, predictions.inputs)
    truth_seconds = time.perf_counter() - started
    started = time.perf_counter()
    baselines = build_baselines(directory, predictions.inputs)
    baseline_seconds = time.perf_counter() - started
    started = time.perf_counter()
    summary, private = handoff.evaluate_accuracy(predictions, truth, baselines)
    scoring_seconds = time.perf_counter() - started
    c.require(verify_csv_sources(directory, csv_pins) == original, "Historical source changed during scoring")
    for row in private["users"]:
        row["full_eligible_idcg_at_10"] = math.fsum(
            1 / math.log2(i + 2) for i in range(min(10, row["truth_count"]))
        )
    summary["full_eligible_idcg_at_10"] = {
        "definition": "binary gain, ideal ranking over all eligible April truth including out-of-pool positives",
        "mean_all_users": independent.mean([r["full_eligible_idcg_at_10"] for r in private["users"]]),
        "mean_nonempty_truth": independent.mean(
            [r["full_eligible_idcg_at_10"] for r in private["users"] if r["truth_count"]]),
    }
    failures = {key: {"operational_errors": 0, "control_fallbacks": 0} for key in summary["methods"]}
    for arm in c.ARMS:
        counts = summary["native_counts"][arm]
        failures[f"llm_{arm.lower()}"] = {"operational_errors": counts["status_error"],
                                        "control_fallbacks": counts["control_fallback"]}
    summary.update(evaluation_runtime={"truth_seconds": truth_seconds, "baseline_generation_seconds": baseline_seconds,
                                      "scoring_seconds": scoring_seconds},
                   per_method_failures=failures, historical_csv_sha256=original)
    return summary, private, truth, baselines


def worktree_roots():
    entries = handoff.git("worktree", "list", "--porcelain", "-z").split(b"\0")
    return [Path(value.removeprefix(b"worktree ").decode()) for value in entries if value.startswith(b"worktree ")]


def locate_source(roots, spec):
    """Resolve the exact recorded historical byte copies without reading any CSV yet."""
    c.require(spec["historical"]["raw_csv_sha256_pins"] == CSV_PINS, "Frozen CSV pins differ from authorization")
    for root in roots:
        for candidate in sorted((root / "outputs").glob("mac17-source-preflight-*")):
            provenance = candidate / "provenance.json"
            if not provenance.is_file() or provenance.resolve() != provenance:
                continue
            raw = provenance.read_bytes()
            if c.sha(raw) != DATA_PROVENANCE_SHA256:
                continue
            recorded = c.loads(raw)["files"]
            c.require({name: row["derived_sha256"] for name, row in recorded.items()} == CSV_PINS,
                      "Recorded source pins differ")
            data = candidate / "data"
            c.require(data.is_dir() and data.resolve() == data and data.stat().st_uid == os.getuid()
                      and (data.stat().st_mode & 0o777) == 0o700, "Historical CSV source must be owner-only")
            for name in CSV_NAMES:
                path = data / name
                c.require(path.is_file() and path.resolve() == path and path.stat().st_uid == os.getuid()
                          and (path.stat().st_mode & 0o777) == 0o600, "Historical CSV must be owner-only")
            return data
    raise c.InputError("The checksum-bound local historical directory is unavailable")


def load_predictions(roots):
    """Reuse PR #27's independently checked saved artifacts; all raw pins still bind."""
    packet = None
    for root in roots:
        for candidate in sorted((root / "outputs").glob("april300-freeze-*")):
            path = candidate / "normalized/inputs.json"
            if path.is_file() and path.resolve() == path and c.sha(path.read_bytes()) == handoff.FROZEN_PREDICTIONS["inputs"]:
                packet = candidate
                break
        if packet is not None:
            break
    c.require(packet is not None, "Original April packet not found")
    for root in roots:
        directory = root / "outputs/april300-authorized"
        receipt = directory / "resumed-independent-receipt.json"
        if not receipt.is_file() or receipt.resolve() != receipt or c.sha(receipt.read_bytes()) != handoff.SEALED_RECEIPT:
            continue
        run = directory / "run"
        pins = handoff.FROZEN_PREDICTIONS
        return handoff.verify_predictions(
            handoff.read_pin(packet / "normalized/inputs.json", pins["inputs"]),
            handoff.read_pin(run / "attempts-normalized.json", pins["normalized"]),
            handoff.read_pin(run / "attempts-native.json", pins["native"]), pins=pins,
        ), c.loads(handoff.read_pin(receipt, handoff.SEALED_RECEIPT))
    raise c.InputError("Original sealed predictions not found")


def verify_test_log(path, digest, expected_sources):
    body = handoff.read_pin(path, digest)
    entries = [c.loads(line.removeprefix(b"AUTH_TEST_RESULT ")) for line in body.splitlines()
               if line.startswith(b"AUTH_TEST_RESULT ")]
    c.require(len(entries) == 1, "Missing unique pre-scoring synthetic test receipt")
    entry = entries[0]
    c.require(entry["python"] == "3.10.11" and entry["new_tests"] > 0 and entry["total_tests"] >= entry["new_tests"]
              and (entry["failures"], entry["errors"], entry["skipped"]) == (0, 0, 0)
              and entry["source_sha256"] == expected_sources, "Pre-scoring synthetic test evidence differs")
    return body, entry


def source_checks():
    pins = handoff.source_pins()
    for name in sorted(pins):
        if name.startswith(("hw3/analysis/", "hw3/tests/")) and name not in {
            RUNNER_FILE, TEST_FILE, "hw3/analysis/april300_historical_report.py",
        }:
            c.require(c.sha(handoff.git("show", f"{PARENT}:{name}")) == pins[name],
                      "PR #27 adapter or fixture changed")
    return pins


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute-authorized", action="store_true", required=True)
    parser.add_argument("--test-log", type=Path, required=True)
    parser.add_argument("--test-log-sha256", required=True)
    args = parser.parse_args()
    c.require(sys.platform == "darwin" and platform.python_implementation() == "CPython"
              and sys.version_info[:3] == (3, 10, 11) and not sys.flags.optimize and not sys.flags.hash_randomization
              and all(os.environ.get(key) == value for key, value in {
                  "PYTHONHASHSEED": "0", "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"}.items()),
              "Use unoptimized Mac CPython 3.10.11, offline, fresh hash seed zero")
    c.require(not handoff.MODEL_IMPORTS & sys.modules.keys(), "Model module present")
    c.require(not handoff.git("status", "--porcelain"), "Require a clean scoring checkout")
    revision = handoff.git("rev-parse", "HEAD").decode().strip()
    c.require(handoff.git("rev-parse", "HEAD^").decode().strip() == PARENT, "Worktree is outside the reviewed PR #27 base")
    auth = get_authorization()
    spec_bytes = handoff.git("show", f"{handoff.PROTOCOL_COMMIT}:docs/april300-protocol-freeze.json")
    c.require(c.sha(spec_bytes) == handoff.FROZEN_PROTOCOL, "Frozen protocol checksum differs")
    spec = c.loads(spec_bytes)
    roots = worktree_roots()
    directory = locate_source(roots, spec)  # metadata only
    old_mask = os.umask(0o077)
    try:
        output_root = ROOT / "outputs"
        c.require(output_root.resolve() == output_root, "Linked output root")
        handoff.git("check-ignore", "--", "outputs/april300-historical-probe/summary.json")
        output_root.mkdir(exist_ok=True)
        output = Path(tempfile.mkdtemp(prefix="april300-historical-", dir=output_root))
        granted_csv = {}
        sys.addaudithook(historical_guard(output, directory, granted_csv))
        source = source_checks()
        tests, test_receipt = verify_test_log(args.test_log, args.test_log_sha256, source)
        sealed = handoff.verify_sealed()
        predictions, original = load_predictions(roots)
        protocol = predictions.inputs["protocol"]
        c.require((protocol["cutoff"], protocol["end_exclusive"]) == (CUTOFF, END_EXCLUSIVE)
                  and (len(protocol["users"]), len(protocol["eligible_assets"])) == (300, 763),
                  "Frozen dates, cohort or universe differ")
        granted_csv.update(CSV_PINS)  # first CSV read is the raw checksum gate, not truth construction
        summary, private, truth, baselines = score_authorized(predictions, directory, CSV_PINS)
        granted_csv.clear()
        c.require(handoff.verify_sealed() == sealed and source_checks() == source,
                  "Original prediction or source pins changed after scoring")
        c.require(not handoff.MODEL_IMPORTS & sys.modules.keys()
                  and len(private["users"]) == 300 and summary["native_counts"]["A1"]["control_fallback"] == 1,
                  "Paired denominator, fallback or no-model invariant failed")

        summary.update(scope="authorized_historical_april300_only", preflight="PASS",
                       source_revision=revision, authorization_reference=AUTH_URL,
                       actual_inference_runtime={**sealed["inference_runtime"], "by_arm": original["by_arm"],
                                                 "workers": original["workers"]},
                       per_method_runtime={
                           method: {"worker_seconds": original["by_arm"][method[-2:].upper()]["sum_slot_seconds"],
                                    "measured_slots": original["by_arm"][method[-2:].upper()]["reported_slot_times"]}
                           if method.startswith("llm_") else
                           {"worker_seconds": None, "measured_slots": None,
                            "reason": "no separate per-method timing"}
                           for method in summary["methods"]
                       },
                       truth_source_hash_bound=True, evaluated_utc=datetime.now(timezone.utc).isoformat())
        c.require(summary["truth_sha256"] == c.sha(c.canonical(truth)), "Truth checksum differs")
        from hw3.analysis.april300_historical_report import render_report
        files = {
            "summary.json": c.canonical(summary), "REPORT.md": render_report(summary),
            "truth-private.json": c.canonical(truth), "per-user-private.json": c.canonical(private),
            "baseline-rankings-private.json": c.canonical(baselines),
            "baseline-metrics.json": c.canonical({k: v for k, v in summary["methods"].items() if k.startswith("starter_")}),
            "test-log.txt": tests,
        }
        receipt = {"schema": "hw3-authorized-april300-evaluation-receipt-v1", "status": "PASS",
                   "owner_authorization": auth, "source_revision": revision, "source_sha256": source,
                   "python": sys.version, "pythonhashseed": "0", "protocol_sha256": handoff.FROZEN_PROTOCOL,
                   "sealed_prediction_evidence": sealed, "test_attestation": test_receipt,
                   "historical_source_provenance_sha256": DATA_PROVENANCE_SHA256,
                   "data_source_directory": str(directory), "raw_csv_sha256": CSV_PINS,
                   "canonical_truth_sha256": summary["truth_sha256"], "truth_protocol_hash": truth["protocol_hash"],
                   "truth_inputs_sha256": truth["inputs_sha256"], "original_bytes_unchanged": True,
                   "model_calls": 0, "official_data_accessed": False,
                   "output_sha256": {name: c.sha(raw) for name, raw in files.items()}}
        files["integrity-receipt.json"] = c.canonical(receipt)
        for name, raw in files.items():
            handoff.git("check-ignore", "--", str(output / name))
            with (output / name).open("xb") as stream:
                stream.write(raw)
        handoff.git("check-ignore", "--", str(output / "SHA256SUMS"))
        with (output / "SHA256SUMS").open("x", encoding="ascii") as stream:
            stream.writelines(f"{c.sha(raw)}  {name}\n" for name, raw in sorted(files.items()))
    finally:
        os.umask(old_mask)
    print(f"PASS authorized historical April300 accuracy; outputs {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
