"""Seal deterministic April variants before reading the separately authorized saved truth."""

import argparse
import os
from pathlib import Path
import platform
import re
import sys
import tempfile
import time

from hw3.analysis import april300_accuracy_handoff as handoff
from hw3.analysis import april300_authorized_accuracy as previous
from hw3.analysis.april300_extension_rankings import generate_rankings, plan
from hw3.analysis.april300_extension_scoring import render_report, render_supplement, score_extension
from hw3.evaluation import checks as c


ROOT = Path(__file__).resolve().parents[2]
PARENT = "23858ae682e0ec2dc5984ea39f8ad9ac3ee4d476"
AUTHORIZATION_SHA256 = "df0e36db38a2a357597d769ea52aad5f16a4802aeb7a1a9b2445a525bb0b9821"
HISTORICAL_MANIFEST_SHA256 = "bfe05790456ba813445d51673eb27c6aecae4f2cd7bd7f3e18faa5fa08d2bbf9"
HISTORICAL_RECEIPT_SHA256 = "f7a72be79bff39a022b6f91fcf2b8e47281d1b2687c68b56bf6b93a602569fac"
BASELINE = "baseline-rankings-private.json"
TRUTH = "truth-private.json"
SUMMARY = "summary.json"
HISTORICAL_PINS = {
    BASELINE: "3615dd4a8664209fd57297e7c2efc44876e32786ae6c09f337703a50606b3988",
    TRUTH: "cd2abd8fe102371214781c4f6e54c8ce0e24d5c77d0b35c35ebb48076843573a",
    SUMMARY: "7d06cefc5967533a0db9e3fa75e6d5e887881670978f2091a49722d8437cd8a1",
}
SEALED_OUTPUT_FILES = ("variants.json", "sealed-predictions-private.json")


def verify_sources():
    """Bind the worktree to the existing raw code pins and immutable extension commit."""
    c.require(not handoff.git("status", "--porcelain"), "Require clean extension checkout")
    revision = handoff.git("rev-parse", "HEAD").decode().strip()
    c.require(handoff.git("rev-parse", "HEAD^").decode().strip() == PARENT,
              "Extension is not directly based on pinned PR #28")
    changed = handoff.git("diff", "--name-status", PARENT, "HEAD").decode().splitlines()
    c.require(bool(changed) and all(re.fullmatch(
        r"A\t(hw3/analysis/april300_extension_[a-z_]+\.py|hw3/tests/test_april300_extension[a-z_]*\.py|"
        r"docs/april300-hybrid-extension\.md)", line) for line in changed),
        "Extension has unexpected changes to existing code")
    paths = {line.split("\t", 1)[1] for line in changed}
    sources = handoff.source_pins()
    for name in sorted(paths | set(sources)):
        raw = (ROOT / name).read_bytes()
        c.require(handoff.git("show", f"{revision}:{name}") == raw, "Extension checkout bytes differ")
        sources[name] = c.sha(raw)
    return revision, sources


def historical_receipt(directory, sources):
    """Verify metadata and the original input/data bindings without opening truth."""
    c.require(directory.is_dir() and directory.resolve() == directory
              and directory.stat().st_uid == os.getuid()
              and (directory.stat().st_mode & 0o777) == 0o700,
              "Historical evidence directory must be private and local")
    listing = handoff.read_pin(directory / "SHA256SUMS", HISTORICAL_MANIFEST_SHA256)
    manifest = {}
    for line in listing.decode("ascii").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9._-]+)", line)
        c.require(match is not None and match[2] not in manifest, "Historical manifest entry differs")
        manifest[match[2]] = match[1]
    receipt = c.loads(handoff.read_pin(directory / "integrity-receipt.json", HISTORICAL_RECEIPT_SHA256))
    c.require(manifest == {**receipt["output_sha256"], "integrity-receipt.json": HISTORICAL_RECEIPT_SHA256}
              and all(manifest.get(name) == pin for name, pin in HISTORICAL_PINS.items()),
              "Historical manifest and receipt differ")
    c.require(receipt["status"] == "PASS" and receipt["source_revision"] == PARENT
              and receipt["protocol_sha256"] == handoff.FROZEN_PROTOCOL
              and receipt["truth_inputs_sha256"] == handoff.FROZEN_PREDICTIONS["inputs"]
              and receipt["canonical_truth_sha256"] == HISTORICAL_PINS[TRUTH]
              and receipt["raw_csv_sha256"] == previous.CSV_PINS
              and receipt["historical_source_provenance_sha256"] == previous.DATA_PROVENANCE_SHA256
              and receipt["sealed_prediction_evidence"]["prediction_pins"] == handoff.FROZEN_PREDICTIONS
              and receipt["owner_authorization"]["url"] == previous.AUTH_URL
              and receipt["official_data_accessed"] is False and receipt["model_calls"] == 0
              and receipt["original_bytes_unchanged"] is True,
              "Original historical receipt bindings differ")
    c.require(receipt["source_sha256"]
              and all(sources.get(name) == pin for name, pin in receipt["source_sha256"].items()),
              "Original historical source hashes differ")
    return receipt


def verify_test_log(path, digest, revision):
    log = handoff.read_pin(path, digest)
    prefix = b"EXTENSION_TEST_RESULT "
    results = [c.loads(line[len(prefix):]) for line in log.splitlines() if line.startswith(prefix)]
    expected = {(py, group) for py in ("3.10.11", "3.12.12") for group in ("extension", "related")}
    c.require(len(results) == len(expected) and {(row["python"], row["group"]) for row in results} == expected
              and all(row["revision"] == revision and row["tests"] > 0 and
                      (row["failures"], row["errors"], row["skipped"]) == (0, 0, 0) for row in results),
              "Synthetic tests do not attest this exact clean revision")
    return log, results


def offline_guard(output, previous_output, granted):
    """Allow one exact saved truth path only after the in-process prediction seal."""
    truth_path, summary_path = previous_output / TRUTH, previous_output / SUMMARY

    def writable(name):
        c.require(Path(os.fsdecode(name)).resolve().is_relative_to(output), "Write outside the new private output")

    def hook(event, args):
        if event == "import" and args[0].split(".")[0] in handoff.MODEL_IMPORTS:
            raise PermissionError("Model imports are forbidden")
        if event.startswith("socket.") or event in {"os.system", "os.posix_spawn"}:
            raise PermissionError("Network and arbitrary child processes are forbidden")
        if event == "subprocess.Popen":
            program, command = args[:2]
            c.require(Path(os.fsdecode(program)).name == "git" and command[1] == "-C"
                      and (command[3] in {"show", "rev-parse", "check-ignore", "status", "diff"}
                           or command[3:5] == ["worktree", "list"]), "Only local read-only Git is permitted")
        if event == "open" and isinstance(args[0], (str, bytes)):
            path = Path(os.fsdecode(args[0])).resolve()
            suffix = path.suffix.lower()
            c.require(suffix not in {".csv", ".tsv", ".parquet", ".npz", ".feather", ".zip",
                                     ".safetensors", ".gguf", ".pt", ".pth"}, "Dataset or model file is forbidden")
            if path in (truth_path, summary_path):
                c.require(path in granted, "Historical outcomes and score aggregates are sealed")
            elif path.is_relative_to(previous_output):
                c.require(path.parent == previous_output and path.name in (BASELINE, "integrity-receipt.json", "SHA256SUMS"),
                          "Historical artifact is outside the extension scope")
            elif suffix != ".py":
                c.require(not any(token in path.name.lower() for token in ("truth", "labels", "hidden", "leaderboard")),
                          "Other outcome files are forbidden")
            if args[2] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
                writable(args[0])
        if event in {"os.remove", "os.rmdir", "os.mkdir", "os.chmod", "os.chown", "os.utime"}:
            writable(args[0])
        if event in {"os.rename", "os.link", "os.symlink"}:
            writable(args[0])
            writable(args[1])
    return hook


def save(output, name, raw):
    handoff.git("check-ignore", "--", str(output / name))
    with (output / name).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return c.sha(raw)


def prediction_seal(output, predictions, rankings, references, revision, plan_hash):
    ranking_hash = save(output, "sealed-predictions-private.json", c.canonical({
        "schema": "hw3-april300-hybrid-predictions-v1",
        "source_revision": revision, "variants_sha256": plan_hash,
        "frozen_predictions": predictions.pins, "saved_baseline_sha256": HISTORICAL_PINS[BASELINE],
        "rankings": rankings, "references": references,
    }))
    body = {"sha256": dict(zip(SEALED_OUTPUT_FILES, (plan_hash, ranking_hash), strict=True)),
            "authorization_sha256": AUTHORIZATION_SHA256, "truth_reads_before_seal": 0}
    return save(output, "prediction-seal.json", c.canonical(body))


def verify_prediction_seal(output, digest):
    seal = c.loads(handoff.read_pin(output / "prediction-seal.json", digest))
    c.fields(seal["sha256"], SEALED_OUTPUT_FILES, "extension seal")
    for name, pin in seal["sha256"].items():
        handoff.read_pin(output / name, pin)
    return seal["sha256"]


def read_authorized_outcomes(directory, output, seal_pin, granted):
    """Release only the permitted outcome bytes, after checking the on-disk seal."""
    verify_prediction_seal(output, seal_pin)
    for name in (TRUTH, SUMMARY):
        path = directory / name
        c.require(path.is_file() and path.resolve() == path and path.stat().st_uid == os.getuid()
                  and (path.stat().st_mode & 0o777) == 0o600, "Outcome file is missing, linked or not private")
    granted.update(directory / name for name in (TRUTH, SUMMARY))
    try:
        return tuple(c.loads(handoff.read_pin(directory / name, HISTORICAL_PINS[name]))
                     for name in (TRUTH, SUMMARY))
    finally:
        granted.clear()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute-authorized", required=True, action="store_true")
    parser.add_argument("--authorization-file", required=True, type=Path)
    parser.add_argument("--test-log", required=True, type=Path)
    parser.add_argument("--test-log-sha256", required=True)
    args = parser.parse_args()
    c.require(sys.platform == "darwin" and platform.python_implementation() == "CPython"
              and sys.version_info[:3] == (3, 10, 11) and not sys.flags.optimize and not sys.flags.hash_randomization
              and all(os.environ.get(k) == v for k, v in {"PYTHONHASHSEED": "0", "HF_HUB_OFFLINE": "1",
                                                          "TRANSFORMERS_OFFLINE": "1"}.items()),
              "Use unoptimized Mac CPython 3.10.11 with offline flags and a fresh hash seed 0")
    c.require(not handoff.MODEL_IMPORTS & sys.modules.keys(), "Model module present")
    handoff.read_pin(args.authorization_file, AUTHORIZATION_SHA256)
    revision, sources = verify_sources()
    test_log, test_results = verify_test_log(args.test_log, args.test_log_sha256, revision)
    known = [root / "outputs/april300-historical-464q9p_9" for root in previous.worktree_roots()]
    locations = [path for path in known if (path / "integrity-receipt.json").is_file()]
    c.require(len(locations) == 1, "Unique original historical evidence directory unavailable")
    historical = locations[0]
    os.umask(0o077)
    output_root = ROOT / "outputs"
    c.require(output_root.resolve() == output_root, "Linked output root")
    handoff.git("check-ignore", "--", "outputs/april300-hybrid-probe/summary.json")
    output_root.mkdir(exist_ok=True)
    output = Path(tempfile.mkdtemp(prefix="april300-hybrid-", dir=output_root))
    granted = set()
    sys.addaudithook(offline_guard(output, historical, granted))

    started = time.perf_counter()
    historic_receipt = historical_receipt(historical, sources)
    sealed = handoff.verify_sealed()
    predictions, _ = previous.load_predictions(previous.worktree_roots())
    protocol = predictions.inputs["protocol"]
    c.require((protocol["cutoff"], protocol["end_exclusive"], len(protocol["users"]),
               len(protocol["eligible_assets"])) == ("2021-04-01", "2021-05-01", 300, 763)
              and protocol["protocol_hash"] == historic_receipt["truth_protocol_hash"]
              and c.sha(c.canonical(predictions.inputs)) == historic_receipt["truth_inputs_sha256"],
              "April cohort, dates, universe or canonical inputs differ")
    plan_hash = save(output, "variants.json", c.canonical(plan()))
    ranking_started = time.perf_counter()
    baselines = c.loads(handoff.read_pin(historical / BASELINE, HISTORICAL_PINS[BASELINE]))
    rankings, references = generate_rankings(predictions, baselines["starter_latest_buy_top50"])
    rank_seconds = time.perf_counter() - ranking_started
    seal_pin = prediction_seal(output, predictions, rankings, references, revision, plan_hash)
    c.require(handoff.verify_sealed() == sealed and verify_sources() == (revision, sources),
              "Original prediction or source changed after sealing the variants")
    preflight_seconds = time.perf_counter() - started
    file_pins = verify_prediction_seal(output, seal_pin)
    sealed_rows = c.loads(handoff.read_pin(output / "sealed-predictions-private.json",
                                           file_pins["sealed-predictions-private.json"]))
    c.require(sealed_rows["rankings"] == rankings and sealed_rows["references"] == references,
              "Sealed rankings differ from generated predictions")
    truth, original_summary = read_authorized_outcomes(historical, output, seal_pin, granted)
    c.require(c.sha(c.canonical(truth)) == HISTORICAL_PINS[TRUTH], "Saved canonical truth bytes differ")
    score_started = time.perf_counter()
    summary, private = score_extension(predictions.inputs, truth, sealed_rows["rankings"], sealed_rows["references"])
    score_seconds = time.perf_counter() - score_started
    c.require((summary["users"], summary["nonempty_truth_users"]) == (300, 48)
              and summary["coverage"] == original_summary["coverage"], "Historical denominator or oracle differs")
    for name in references:
        for key in ("ndcg_at_10_all_users", "ndcg_at_10_nonempty"):
            c.require(summary["methods"][name][key] == original_summary["methods"][name][key],
                      "Replayed original method differs from the historical receipt")

    c.require(historical_receipt(historical, sources) == historic_receipt
              and handoff.verify_sealed() == sealed
              and verify_sources() == (revision, sources)
              and not handoff.MODEL_IMPORTS & sys.modules.keys(), "Protected evidence changed during evaluation")
    files = verify_prediction_seal(output, seal_pin)
    files["prediction-seal.json"] = seal_pin
    summary.update(original={"methods": original_summary["methods"], "coverage": original_summary["coverage"]},
                   scope=plan()["scope"], source_revision=revision, prediction_seal_sha256=seal_pin,
                   runtime_seconds={"pre_outcome_total": preflight_seconds, "variant_ranking": rank_seconds,
                                    "scoring": score_seconds}, new_llm_calls=0)
    files.update({name: save(output, name, body) for name, body in {
        SUMMARY: c.canonical(summary), "per-user-private.json": c.canonical(private),
        "REPORT.md": render_report(summary), "HW3-experiments-discussion.md": render_supplement(summary),
        "test-log.txt": test_log,
    }.items()})
    files["receipt.json"] = save(output, "receipt.json", c.canonical({
        "status": "PASS", "authorization": {"record": "explicit local attachment for this task",
                                             "sha256": AUTHORIZATION_SHA256, "scope": plan()["scope"]},
        "source_revision": revision, "source_sha256": sources, "python": sys.version, "hash_seed": 0,
        "tests": test_results, "frozen_protocol_sha256": handoff.FROZEN_PROTOCOL,
        "historical_manifest_sha256": HISTORICAL_MANIFEST_SHA256,
        "historical_receipt_sha256": HISTORICAL_RECEIPT_SHA256,
        "historical_raw_csv_pins_from_receipt": previous.CSV_PINS, "raw_csv_reads": 0,
        "original_prediction_integrity": sealed, "original_bytes_unchanged": True,
        "truth_read_only_after_prediction_seal_and_original_recheck": True,
        "saved_truth_sha256": HISTORICAL_PINS[TRUTH], "saved_original_aggregate_sha256": HISTORICAL_PINS[SUMMARY],
        "model_loads": 0, "model_calls": 0, "official_data_accessed": False,
        "outputs_sha256": files,
    }))
    save(output, "SHA256SUMS", "".join(f"{digest}  {name}\n" for name, digest in sorted(files.items())).encode("ascii"))
    print(f"PASS historical April300 exploratory extension; outputs {output}")


if __name__ == "__main__":
    main()
