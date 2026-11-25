"""Locate and independently verify the original sealed April300 artifacts."""

from contextlib import ExitStack, contextmanager
from dataclasses import dataclass, field
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

from hw3.evaluation import checks
from hw3.evaluation.audit_saved_native import audit_saved_native, inventory


PROTOCOL_COMMIT = "2537e81d2939c26d49d4e39e110c228badd2dd0f"
AUTHORIZATION_COMMIT = "758c538b52aefdae125d3d763a675135a5582fea"
NATIVE_COMMIT = "b268b8fa992795485dc4144a126ac2ca1587b350"
EVALUATOR_COMMIT = "b8482abff60492c0104164309efed70e91349e43"
MODEL_REVISION = "c26a38f6a37d0a51b4e9a1eb3026530fa35d9fed"
AUTHORIZATION = "https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/24#issuecomment-7103330674"
PROTOCOL = "e7fc91710a4fb889490847b9573927492a43ac274fa1b12f1b914a81f0bd132f"
POLICY = "09cec7e637cae9664a0fd0c6eb106cb71361e7c42c0c1b40a5f891db6834a70d"
INPUTS = "7ba7cc6226998079cd6d7a37ea60f0122c6126c3daa0cd922036bb83f8961249"
CONTRACT = "d3b69d43b7e2f85f847feb60659a4aa0e1e07000444d307add380069d92172dc"
NATIVE = "cf32f78f0b48b1bb429ca3b3f473ca943c3ec5452c88f8358cdb937a577b15e1"
NORMALIZED = "288473f446c8d03d41fab710e774b18da9b6fc886aa496d35ff1c5360604f760"
RECEIPT = "8b7f6f8ef730ebdaadf16d6d0fdda89c4058073785ff0e8bd4860e752535c144"
FINAL_MANIFEST = "7c39fc79117129bd453ec4b78a74d8910db7b44fe7b966412b1b660025cae6ef"
SEALED_INVENTORY = "c30e0599b90ed2cee57ee53b315782fbbf7576e9673056d1cede12155129fb9e"
EVENT_INVENTORY = "cb4aad55331d96a66465e44c75a4d4e8ca3c0d59667f82068c307b51f6baabeb"
STOP_MANIFEST = "8276a0fe304cbaf91782739022deea273ba9153eae68e946e1656f54a6a7b999"
STOP_RECEIPT = "65505fd561641c56ef6b92aa83c8f371e225bc73fad4b80c92f9649b5ed72bb1"
RECOVERED_SPOOL = "2bff0dfa18d2fb74c8498413e35be1b3e4566c498f39d0e8331f56cfd5cd56da"
EVENT_CHAIN = "61ff38902221dfbe4a6dc4fc7b4c632532de5eaddc4929203f094f7738fec039"

RECEIPT_NAME = "resumed-independent-receipt.json"
INVENTORY_NAME = "resumed-sealed-inventory.json"
MANIFEST_NAME = "RESUMED-SHA256SUMS"
STOP_MANIFEST_NAME = "INTERRUPTED-SHA256SUMS"
STOP_RECEIPT_NAME = "interrupted-receipt.json"
INPUT_NAME = "normalized/inputs.json"
SETTINGS_NAME = "normalized/settings-preimage.json"
PROVENANCE_NAME = "normalized/provenance.json"
PROTOCOL_NAME = "docs/april300-protocol-freeze.json"
POLICY_NAME = "docs/april300-authorization-policy.json"


def read_pinned(path, expected):
    """Read bytes only if the supplied SHA-256 pin matches."""
    path = Path(path)
    checks.require(path.is_file() and path.resolve() == path.absolute(),
                   "Expected a regular file with no symlink components")
    data = path.read_bytes()
    checks.require(checks.sha(data) == expected, f"SHA-256 mismatch for {path.name}")
    return data


def _git(repository, *args):
    env = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0")
    return subprocess.check_output(["git", "-C", str(repository), *args], stderr=subprocess.PIPE, env=env)


def _worktrees(repository):
    output = _git(repository, "worktree", "list", "--porcelain", "-z")
    return [Path(record.removeprefix(b"worktree ").decode())
            for record in output.split(b"\0") if record.startswith(b"worktree ")]


def _find_pinned(candidates, name, expected):
    for directory in candidates:
        path = directory / name
        if (path.is_file() and path.resolve() == path.absolute()
                and checks.sha(path.read_bytes()) == expected):
            return directory
    raise checks.InputError(f"No checksum-matching {Path(name).name} found in existing worktrees")


def _require_private(worktree, directory):
    checks.require(stat.S_IMODE(directory.stat().st_mode) == 0o700 and not directory.is_symlink(),
                   "Original artifact directory is not private")
    _git(worktree, "check-ignore", "-q", "--", str(directory))
    checks.require(not _git(worktree, "ls-files", "-z", "--", str(directory)),
                   "Original artifact directory contains tracked files")


def _manifest(data, count):
    pins = {}
    for line in data.decode("ascii").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9._/-]+)", line)
        checks.require(match is not None, "Malformed SHA256SUMS entry")
        expected, name = match.groups()
        checks.require(name not in pins and all(p not in {"", ".", ".."} for p in name.split("/")),
                       "Unsafe or duplicate SHA256SUMS path")
        pins[name] = expected
    checks.require(len(pins) == count, "Unexpected SHA256SUMS cardinality")
    return pins


@contextmanager
def _read_locks(run):
    import fcntl

    with ExitStack() as stack:
        for name in (".lock", ".producer.lock"):
            path = run / name
            checks.require(path.is_file() and path.resolve() == path.absolute(),
                           "Required permanent run lock is absent or unsafe")
            stream = stack.enter_context(path.open("rb"))
            fcntl.flock(stream, fcntl.LOCK_SH | fcntl.LOCK_NB)
        yield


@dataclass(frozen=True)
class VerifiedApril300:
    inputs: dict
    native: dict
    normalized: dict
    run: Path
    packet: Path
    receipt: dict
    _original_pins: dict = field(repr=False)
    _run_inventory: dict = field(repr=False)

    def verify_unchanged(self):
        """Recheck the original artifacts and sources read by analysis."""
        with _read_locks(self.run):
            checks.require(inventory(self.run) == self._run_inventory, "Original run inventory changed")
            for path, pin in self._original_pins.items():
                read_pinned(path, pin)


def _verify_sources(repository, auth_tree, protocol_tree, spec, policy, saved, snapshot):
    checks.require(_git(auth_tree, "rev-parse", "HEAD").decode().strip() == AUTHORIZATION_COMMIT
                   and _git(protocol_tree, "rev-parse", "HEAD").decode().strip() == PROTOCOL_COMMIT,
                   "Original experiment checkout revision differs")
    checks.require(spec["native_sources_sha256"] == saved["native_sources_sha256"]
                   and spec["evaluator_sources_sha256"] == saved["evaluator_sources_sha256"],
                   "Saved receipt and frozen source maps differ")
    for tree, pins, revision in (
        (auth_tree, {PROTOCOL_NAME: PROTOCOL}, PROTOCOL_COMMIT),
        (protocol_tree, {PROTOCOL_NAME: PROTOCOL}, PROTOCOL_COMMIT),
        (auth_tree, {POLICY_NAME: POLICY, **policy["amendment_files_sha256"]}, AUTHORIZATION_COMMIT),
        (auth_tree, spec["native_sources_sha256"], NATIVE_COMMIT),
        (repository, spec["evaluator_sources_sha256"], EVALUATOR_COMMIT),
    ):
        for name, pin in pins.items():
            path = tree / name
            checks.require(read_pinned(path, pin) == _git(repository, "show", f"{revision}:{name}"),
                           "Source bytes differ from the pinned Git blob")
            snapshot[path] = pin
    for modname in ("checks", "audit_saved_native", "paired_statistics"):
        module = sys.modules.get(f"hw3.evaluation.{modname}")
        if module is not None:
            checks.require(Path(module.__file__).resolve() == repository / f"hw3/evaluation/{modname}.py",
                           "Unexpected loaded evaluator source")


def _verify_recovery(run, sealed, pins, native, saved):
    paused = _manifest(read_pinned(sealed / STOP_MANIFEST_NAME, STOP_MANIFEST), 1392)
    stop = checks.loads(read_pinned(sealed / STOP_RECEIPT_NAME, STOP_RECEIPT))
    checks.require(all(pins.get(path) == digest for path, digest in paused.items()),
                   "Pre-resume file hashes differ from the final inventory")
    checks.require((stop["sealed"], stop["reserved"], stop["unreserved"]) == (459, 460, 140)
                   and stop["pending"] == dict(arm="A1", slot_zero_based=459, spool_present=True,
                                               raw_spool_sha256=RECOVERED_SPOOL)
                   and stop["reason"] == "user_requested_stop_low_battery"
                   and saved["recovered_slots_without_redraw"] == 1
                   and saved["new_slots_dispatched_after_resume"] == 140,
                   "Interrupted or resumed slot boundary differs")

    def event(index):
        name = f"events/{index:06d}.json"
        return checks.loads(read_pinned(run / name, pins["run/" + name]))

    reserved, recovered, first_new = (event(index) for index in (918, 919, 920))
    record = native["records"][459]
    checks.require(reserved["payload"] == dict(type="reserved", identity=record["identity"], attempt_number=1)
                   and recovered["previous"] == reserved["sha256"] == stop["event_chain_sha256"]
                   and recovered["payload"] == dict(type="sealed", record=record)
                   and record["arm"] == "A1" and record["attempt_number"] == 1
                   and record["parent_error"] == "interrupted_completion_unknown_no_retry"
                   and record["status"] == "error" and record["raw_valid"] is False
                   and record["native_complete"] is False and record["repaired"] is False
                   and record["fallback"] == "deterministic_control"
                   and record["spool"]["spool_sha256"] == paused["run/raw/000459.jsonl"] == RECOVERED_SPOOL
                   and first_new["payload"] == dict(type="reserved", identity=native["records"][460]["identity"],
                                                    attempt_number=1),
                   "Recovered slot or first new reservation differs")
    completed = event(1200)
    checks.require(completed["payload"] == dict(type="completed", native_sha256=NATIVE)
                   and completed["sha256"] == saved["completion_event_chain_sha256"] == EVENT_CHAIN,
                   "Completion event differs")


def _verify_experiment_bindings(contract, settings, provenance, spec, packet_pins, saved):
    checks.require(packet_pins["contract.json"] == CONTRACT
                   and provenance == contract["input_provenance"] and provenance["permutation_seed"] == 3101
                   and provenance["contains_labels"] is False and provenance["contains_model_attempts"] is False
                   and settings == contract["settings_preimage"]
                   and contract["source_sha256"] == spec["native_sources_sha256"]
                   and contract["model_inventory"] == spec["inference"]["model_inventory"]
                   and contract["model_inventory"]["revision"] == settings["model_revision"] == MODEL_REVISION
                   and contract["input_file_sha256"] == INPUTS
                   and contract["settings_file_sha256"] == packet_pins[SETTINGS_NAME]
                   and contract["input_provenance_file_sha256"] == packet_pins[PROVENANCE_NAME],
                   "Frozen input, seed, model, source or settings binding differs")
    expected_receipt = {
        "schema": "hw3-april300-independent-resumed-execution-receipt-v1",
        "protocol_commit": PROTOCOL_COMMIT, "protocol_sha256": PROTOCOL,
        "authorization_commit": AUTHORIZATION_COMMIT, "policy_sha256": POLICY,
        "native_commit": NATIVE_COMMIT, "evaluator_commit": EVALUATOR_COMMIT,
        "authorization_reference": AUTHORIZATION, "model_revision": MODEL_REVISION,
        "native_export_sha256": NATIVE, "normalized_export_sha256": NORMALIZED,
        "sealed_inventory_sha256": SEALED_INVENTORY, "run_contract_sha256": CONTRACT,
        "preflight": "PASS", "all_pairs_accounted_for": True, "truth_accessed": False,
        "recommendation_scores_calculated": False, "paired_users": 300,
        "slots_attempted": 600, "slots_sealed": 600,
    }
    checks.require(all(saved.get(name) == value for name, value in expected_receipt.items()),
                   "Independent saved-native receipt bindings differ")


def verify_april300(repository):
    """Verify the pinned paired predictions without loading a model or labels."""
    repository = Path(repository).resolve()
    roots = _worktrees(repository)
    sealed = _find_pinned((p / "outputs/april300-authorized" for p in roots), RECEIPT_NAME, RECEIPT)
    packets = (p for root in roots for p in sorted((root / "outputs").glob("april300-freeze-*")))
    packet = _find_pinned(packets, INPUT_NAME, INPUTS)
    run = sealed / "run"
    auth_tree, protocol_tree = sealed.parents[1], packet.parents[1]
    _require_private(auth_tree, sealed)
    _require_private(protocol_tree, packet)
    protocol = checks.loads(read_pinned(protocol_tree / PROTOCOL_NAME, PROTOCOL))
    policy = checks.loads(read_pinned(auth_tree / POLICY_NAME, POLICY))

    with _read_locks(run):
        saved = checks.loads(read_pinned(sealed / RECEIPT_NAME, RECEIPT))
        manifest = _manifest(read_pinned(sealed / MANIFEST_NAME, FINAL_MANIFEST), 1825)
        expected = {
            RECEIPT_NAME: RECEIPT, INVENTORY_NAME: SEALED_INVENTORY, STOP_MANIFEST_NAME: STOP_MANIFEST,
            STOP_RECEIPT_NAME: STOP_RECEIPT, "run/run.json": CONTRACT,
            "run/attempts-native.json": NATIVE, "run/attempts-normalized.json": NORMALIZED,
        }
        checks.require(all(manifest.get(name) == pin for name, pin in expected.items()),
                       "Pinned file differs from the final checksum manifest")
        saved_inventory = checks.loads(read_pinned(sealed / INVENTORY_NAME, SEALED_INVENTORY))
        checks.require(saved_inventory == {name: pin for name, pin in manifest.items()
                                           if name not in {RECEIPT_NAME, INVENTORY_NAME}},
                       "Saved receipt inventory differs from the final manifest")
        snapshot = {sealed / name: pin for name, pin in manifest.items()}
        snapshot[sealed / MANIFEST_NAME] = FINAL_MANIFEST
        for path, pin in snapshot.items():
            read_pinned(path, pin)
        run_inventory = inventory(run)
        checks.require(run_inventory == {name.removeprefix("run/"): pin for name, pin in manifest.items()
                                         if name.startswith("run/")}, "Complete run inventory differs")
        events = {name: pin for name, pin in run_inventory.items() if name.startswith("events/")}
        spools = {name: pin for name, pin in run_inventory.items() if name.startswith("raw/")}
        # Archived recipe: canonical JSON of run-relative event paths to their file digests.
        checks.require(set(events) == {f"events/{i:06d}.json" for i in range(1201)}
                       and set(spools) == {f"raw/{i:06d}.jsonl" for i in range(600)}
                       and checks.sha(checks.canonical(events)) == saved["ordered_event_inventory_sha256"] == EVENT_INVENTORY
                       and checks.sha(checks.canonical(spools)) == saved["spool_inventory_sha256"]
                       and events["events/001200.json"] == saved["completion_event_file_sha256"],
                       "Journal or spool inventory checksum differs")
        _verify_sources(repository, auth_tree, protocol_tree, protocol, policy, saved, snapshot)
        packet_pins = protocol["private_preflight_artifacts_sha256"]
        for name, pin in packet_pins.items():
            read_pinned(packet / name, pin)
            snapshot[packet / name] = pin
        inputs = checks.loads(read_pinned(packet / INPUT_NAME, INPUTS))
        native = checks.loads(read_pinned(run / "attempts-native.json", NATIVE))
        normalized = checks.loads(read_pinned(run / "attempts-normalized.json", NORMALIZED))
        contract = checks.loads(read_pinned(run / "run.json", CONTRACT))
        settings = checks.loads(read_pinned(packet / SETTINGS_NAME, packet_pins[SETTINGS_NAME]))
        provenance = checks.loads(read_pinned(packet / PROVENANCE_NAME, packet_pins[PROVENANCE_NAME]))
        _verify_experiment_bindings(contract, settings, provenance, protocol, packet_pins, saved)
        checked = audit_saved_native(run, inputs, run_inventory)
        checks.require(checked == saved["independent_saved_native_audit"] and checked["paired_records"] == 600
                       and checked["users"] == 300, "Read-only audit disagrees with the saved audit receipt")
        _verify_recovery(run, sealed, manifest, native, saved)

    receipt = {
        "status": "PASS",
        "original_artifacts_found": True,
        "verified_sha256": {
            "protocol": PROTOCOL, "authorization_policy": POLICY, "native_export": NATIVE,
            "normalized_export": NORMALIZED, "normalized_inputs": INPUTS, "run_contract": CONTRACT,
            "event_inventory": EVENT_INVENTORY, "independent_receipt": RECEIPT,
            "sealed_inventory": SEALED_INVENTORY, "run_checksum_manifest": FINAL_MANIFEST,
            "interruption_manifest": STOP_MANIFEST, "interrupted_spool": RECOVERED_SPOOL,
            "settings_preimage": packet_pins[SETTINGS_NAME], "input_provenance": packet_pins[PROVENANCE_NAME],
        },
        "journal_digest_recipe": "SHA-256 of checks.canonical(run-relative event path to file SHA-256 map)",
        "source_revisions": {
            "experiment_protocol": PROTOCOL_COMMIT, "authorization": AUTHORIZATION_COMMIT,
            "native_runner": NATIVE_COMMIT, "independent_evaluator": EVALUATOR_COMMIT,
            "analysis_head_at_verification": _git(repository, "rev-parse", "HEAD").decode().strip(),
        },
        "authorization_reference": AUTHORIZATION,
        "saved_independent_audit": checked,
        "receipt_manifest_entries": len(manifest),
        "journal_event_count": len(events),
        "raw_spool_count": len(spools),
        "recovered_A1_failure_verified_once_without_regeneration": True,
        "private_preflight_artifacts_sha256": packet_pins,
        "native_sources_sha256": protocol["native_sources_sha256"],
        "evaluator_sources_sha256": protocol["evaluator_sources_sha256"],
        "runtime": {"python": saved["python"], "platform": saved["platform"], "packages": saved["packages"],
                    "model_revision": MODEL_REVISION, "model_inventory_sha256": saved["model_inventory_sha256"]},
        "new_inference": False,
        "truth_accessed": False,
    }
    return VerifiedApril300(inputs, native, normalized, run, packet, receipt, snapshot, run_inventory)
