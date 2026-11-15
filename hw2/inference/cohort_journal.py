"""Model-independent, append-only, one-attempt cohort state machine.

Tests may inject invented model responses. This module never loads data or MLX.
"""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import tempfile

from hw2.inference.output_validation import parse_ranking


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def publish(path, data):
    """Atomic no-clobber publication, followed by a directory durability barrier."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.NamedTemporaryFile(prefix=".pending-", dir=path.parent, delete=False) as stream:
        temp = Path(stream.name)
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    try:
        os.link(temp, path)  # Unlike replace(), this cannot overwrite a sealed file.
        fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    finally:
        temp.unlink()


def classify(bundle, result, reason=None):
    """Never repair. Frozen fallback is used for every unsuccessful attempt."""
    if result.get("identity") != bundle["identity"]:
        raise ValueError("Model result attempt identity differs")
    raw = result.get("raw_response", "")
    if type(raw) is not str:
        raw = ""
        reason = reason or "missing_text_response"
    reason = reason or result.get("error")
    if not reason and (result.get("finish_reason") != "stop"
                       or result.get("terminal_token_is_eos") is not True):
        reason = "truncated_or_missing_eos"
    ranking = None
    if not reason:
        try:
            ranking = parse_ranking(raw, bundle["candidate_ids"])
        except ValueError as error:
            reason = "invalid_ranking: " + str(error)
    valid = reason is None
    if not valid:
        ranking = bundle["fallback_ids"][:]
    return dict(user_id=bundle["user_id"], identity=bundle["identity"],
                llm_valid=valid, failed=not valid, repaired=False,
                fallback=None if valid else "deterministic_control",
                failure_reason=reason, raw_response=raw, result=result,
                final_ranked_ids=ranking)


class Journal:
    def __init__(self, directory, contract, bundles):
        self.directory = Path(directory)
        self.contract = contract
        self.bundles = bundles
        self.directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.lock = (self.directory / ".lock").open("a+")
        try:
            fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self._open()
        except BaseException:
            self.lock.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.lock.close()

    def _open(self):
        ids = [b["user_id"] for b in self.bundles]
        if len(ids) != len(set(ids)) or not ids:
            raise ValueError("Cohort must have unique users")
        if [b["identity"] for b in self.bundles] != self.contract["bundle_identities"]:
            raise ValueError("Ordered bundle identities differ from frozen contract")
        for b in self.bundles:
            if b["identity"] != digest({k:v for k,v in b.items() if k != "identity"}):
                raise ValueError("Bundle content/hash differs")
            parse_ranking(json.dumps(b["fallback_ids"]), b["candidate_ids"])
        run = self.directory / "run.json"
        encoded = canonical(self.contract) + b"\n"
        if run.exists():
            if run.read_bytes() != encoded:
                raise ValueError("Run contract/hash mismatch; cannot resume")
        else:
            foreign = [p for p in self.directory.iterdir()
                       if p.name != ".lock" and not p.name.startswith(".pending-")]
            if foreign:
                raise ValueError("Unowned artifacts in run directory; refuse to mix runs")
            publish(run, encoded)
        self.events = self.directory / "events"
        self.events.mkdir(exist_ok=True)
        self.seq = 0
        self.previous = "0"*64
        self.sealed = []
        self.pending = None
        self.completed = False
        paths = sorted(self.events.glob("*.json"))
        for sequence, path in enumerate(paths):
            if path.name != f"{sequence:06d}.json":
                raise ValueError("Journal gap or foreign event")
            raw_event = path.read_bytes()
            event = json.loads(raw_event)
            if raw_event != canonical(event)+b"\n":
                raise ValueError("Noncanonical or modified journal record")
            body = {k:v for k,v in event.items() if k != "sha256"}
            if (event.get("sha256") != digest(body)
                    or body["previous"] != self.previous
                    or body["sequence"] != sequence
                    or body["contract_hash"] != digest(self.contract)):
                raise ValueError("Journal hash/identity mismatch")
            self._accept(body["payload"])
            self.previous = event["sha256"]
            self.seq += 1

    def _accept(self, payload):
        kind = payload["type"]
        if self.completed:
            raise ValueError("Event after completion")
        if kind == "started":
            if self.pending is not None or len(self.sealed) >= len(self.bundles):
                raise ValueError("Duplicate or overlapping attempt")
            bundle = self.bundles[len(self.sealed)]
            expected = dict(type="started", user_id=bundle["user_id"],
                            identity=bundle["identity"], attempt_number=1)
            if payload != expected:
                raise ValueError("User order or attempt identity differs")
            self.pending = payload
        elif kind == "sealed":
            if self.pending is None:
                raise ValueError("Seal without reserved attempt")
            record = payload["record"]
            bundle = self.bundles[len(self.sealed)]
            # Recompute semantics on replay; a claimed success/fallback is not trusted.
            expected = classify(bundle, record["result"], payload.get("forced_reason"))
            if record != expected:
                raise ValueError("Sealed outcome differs from raw result/frozen fallback")
            self.sealed.append(record)
            self.pending = None
        elif kind == "completed":
            if self.pending or len(self.sealed) != len(self.bundles):
                raise ValueError("Incomplete cohort cannot be finalized")
            if payload["responses_sha256"] != hashlib.sha256(self.response_bytes()).hexdigest():
                raise ValueError("Completion response hash differs")
            self.completed = True
        else:
            raise ValueError("Unknown journal event")

    def append(self, payload):
        # Validate on a temporary state view before publishing.
        prior = (list(self.sealed), self.pending, self.completed)
        try:
            self._accept(payload)
        finally:
            self.sealed, self.pending, self.completed = prior
        body = dict(sequence=self.seq, previous=self.previous,
                    contract_hash=digest(self.contract), payload=payload)
        event = dict(body, sha256=digest(body))
        publish(self.events/f"{self.seq:06d}.json", canonical(event)+b"\n")
        self._accept(payload)
        self.previous = event["sha256"]
        self.seq += 1

    def start(self):
        b = self.bundles[len(self.sealed)]
        self.append(dict(type="started", user_id=b["user_id"],
                         identity=b["identity"], attempt_number=1))
        return b

    def seal(self, result, forced_reason=None):
        b = self.bundles[len(self.sealed)]
        record = classify(b, result, forced_reason)
        self.append(dict(type="sealed", record=record, forced_reason=forced_reason))
        return record

    def recover(self):
        """Never retry an uncertain in-flight generation after interruption."""
        if self.pending:
            index = len(self.sealed)
            partial = read_spool(self.directory / "raw" / f"{index:03d}.jsonl")
            partial["identity"] = self.bundles[index]["identity"]
            self.seal(partial, "interrupted_completion_unknown_no_retry")

    def response_bytes(self):
        if self.pending or len(self.sealed) != len(self.bundles):
            raise ValueError("Every frozen user must be accounted for exactly once")
        return b"".join(canonical(dict(user_id=b["user_id"], stage="ranker",
            protocol_hash=self.contract["protocol_hash"], ranked_ids=r["final_ranked_ids"]))+b"\n"
            for b,r in zip(self.bundles, self.sealed))

    def finish(self):
        data = self.response_bytes()
        response_path = self.directory / "responses.jsonl"
        if response_path.exists():
            if response_path.read_bytes() != data:
                raise ValueError("Existing responses differ; refuse overwrite")
        else:
            publish(response_path, data)
        events = b"".join(canonical(dict(user_id=r["user_id"],
            protocol_hash=self.contract["protocol_hash"], failed=r["failed"],
            repaired=False, fallback=r["fallback"], failure_reason=r["failure_reason"]))+b"\n"
            for r in self.sealed)
        event_path = self.directory / "evaluation-events.jsonl"
        if event_path.exists():
            if event_path.read_bytes() != events:
                raise ValueError("Existing adapter events differ")
        else:
            publish(event_path, events)
        if not self.completed:
            self.append(dict(type="completed", responses_sha256=hashlib.sha256(data).hexdigest()))
        return response_path


def append_chunk(path, item):
    """Private raw fragments are persisted even if the worker is later killed."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd = os.open(path, os.O_CREAT | os.O_APPEND | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "ab") as stream:
        stream.write(canonical(item)+b"\n")
        stream.flush()
        os.fsync(stream.fileno())


def read_spool(path):
    chunks = []
    observed_tokens = []
    end_stats = None
    damaged_tail = False
    if path.exists():
        for line in path.read_bytes().splitlines(keepends=True):
            try:
                value = json.loads(line)
                if value.get("type") == "chunk":
                    chunks.append(value["text"])
                    if "token" in value:
                        observed_tokens.append(value["token"])
                elif value.get("type") == "end":
                    end_stats = value.get("stats")
            except (ValueError, KeyError):
                damaged_tail = True  # Original bytes are retained; nothing is repaired.
                break
    return dict(raw_response="".join(chunks), partial_raw_spool=True,
                observed_token_count=len(observed_tokens), observed_token_ids=observed_tokens,
                available_worker_stats=end_stats, damaged_spool_tail=damaged_tail)


def drive(journal, generator):
    """Run only unreserved users. Production generator has its own watchdog."""
    journal.recover()
    while len(journal.sealed) < len(journal.bundles):
        b = journal.start()  # Durable reservation precedes any model call.
        path = journal.directory / "raw" / f"{len(journal.sealed):03d}.jsonl"
        try:
            result = generator(b, path)
        except WorkerFailure as error:
            result = read_spool(path)
            result["identity"] = b["identity"]
            result.update(error.details)
            result["error"] = str(error)
            journal.seal(result)
            raise  # Do not silently invent attempts for remaining users.
        journal.seal(result)
    return journal.finish()


class WorkerFailure(RuntimeError):
    def __init__(self, message, details=None):
        super().__init__(message)
        self.details = details or {}
