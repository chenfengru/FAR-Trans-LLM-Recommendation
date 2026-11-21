"""Private append-only paired attempts. No model, CSV, label or metric imports.

Adapted from HW2's reservation/hash-chain state machine; HW2 remains unchanged.
Uncertain reserved work is never retried. All publication is atomic/no-clobber.
"""
from __future__ import annotations

import fcntl
import json
import os
from pathlib import Path

from hw2.inference.cohort_journal import publish, WorkerFailure
from hw3.handoff.normalized_inputs import canonical, digest
from hw3.id_swap.aliases import AliasAssignment, decode_strict_completion


def loads(raw):
    def pairs(items):
        obj = {}
        for key, value in items:
            if key in obj:
                raise ValueError("Duplicate JSON key")
            obj[key] = value
        return obj
    def constant(_):
        raise ValueError("Nonfinite JSON")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)


class Spool:
    """One worker-owned, exclusive raw spool; fsync every token and terminal."""
    def __init__(self, path, identity, *, input_tokens_sha256=None):
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
        self.fd = os.open(path, flags, 0o600)
        parent = os.open(Path(path).parent, os.O_RDONLY)
        try:
            os.fsync(parent)
        finally:
            os.close(parent)
        self.identity, self.seq, self.previous = identity, 0, "0" * 64
        self.write("start", {} if input_tokens_sha256 is None else dict(input_tokens_sha256=input_tokens_sha256))

    def write(self, kind, value):
        body = dict(identity=self.identity, sequence=self.seq, previous=self.previous,
                    type=kind, value=value)
        data = canonical(dict(body, sha256=digest(canonical(body))))
        view = memoryview(data)
        while view:
            n = os.write(self.fd, view)
            view = view[n:]
        os.fsync(self.fd)
        self.previous = digest(canonical(body))
        self.seq += 1

    def close(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None


def read_spool(path, identity):
    path = Path(path)
    if path.is_symlink():
        raise ValueError("Raw spool cannot be a symlink")
    raw = path.read_bytes() if path.exists() else b""
    previous, chunks, tokens, terminal, damaged, input_pin = "0" * 64, [], [], None, False, None
    for seq, line in enumerate(raw.splitlines(keepends=True)):
        if not line.endswith(b"\n"):
            damaged = True  # Preserve bytes; never repair a torn final write.
            break
        event = loads(line)
        body = {k: v for k, v in event.items() if k != "sha256"}
        if (set(event) != {"identity", "sequence", "previous", "type", "value", "sha256"}
                or line != canonical(event) or body["identity"] != identity
                or body["sequence"] != seq or body["previous"] != previous
                or event["sha256"] != digest(canonical(body)) or terminal is not None):
            raise ValueError("Raw spool integrity differs")
        kind, value = body["type"], body["value"]
        if seq == 0:
            if kind != "start" or type(value) is not dict or set(value) not in (set(), {"input_tokens_sha256"}):
                raise ValueError("Raw spool must begin with its identity")
            input_pin = value.get("input_tokens_sha256")
            if input_pin is not None and (type(input_pin) is not str or len(input_pin) != 64 or any(c not in "0123456789abcdef" for c in input_pin)):
                raise ValueError("Invalid actual-token checksum")
        elif kind == "chunk":
            if (type(value) is not dict or set(value) != {"text", "token"}
                    or type(value["text"]) is not str or type(value["token"]) is not int or value["token"] < 0):
                raise ValueError("Invalid raw token fragment")
            chunks.append(value["text"])
            tokens.append(value["token"])
        elif kind == "terminal":
            if type(value) is not dict or value.get("identity") != identity:
                raise ValueError("Terminal identity differs")
            terminal = value
        else:
            raise ValueError("Unknown raw event")
        previous = event["sha256"]
    text = "".join(chunks)
    if terminal is not None and terminal.get("raw_text") != text:
        raise ValueError("Raw fragments/terminal text differ")
    if terminal is not None and terminal.get("terminal_token_id") != (tokens[-1] if tokens else None):
        raise ValueError("Terminal token differs from raw stream")
    return dict(raw_text=text, observed_token_ids=tokens, terminal=terminal,
                input_tokens_sha256=input_pin, damaged_tail=damaged, spool_sha256=digest(raw), spool_bytes=len(raw))


def classify(bundle, result, forced_error=None):
    if result.get("identity") != bundle["identity"] or type(result.get("raw_text")) is not str:
        raise ValueError("Result attempt identity/text differs")
    error = forced_error or result.get("error")
    finish, eos = result.get("finish_reason"), result.get("terminal_token_is_eos")
    if error:
        status = "error"
    elif finish == "stop" and eos is True:
        status = "returned"
    elif finish == "length" or (finish == "stop" and eos is False):
        status = "truncated"
    else:
        status, error = "error", "unknown_native_completion"
    ranking, valid, validation_error = bundle["control_asset_ids"][:], False, None
    if status in {"returned", "truncated"}:
        try:
            assignment = AliasAssignment(tuple(bundle["candidate_ids"]), tuple(bundle["aliases_by_position"]))
            ranking = decode_strict_completion(result["raw_text"], assignment)
            valid = True
        except ValueError as exc:
            validation_error = str(exc)
    return dict(user_id=bundle["user_id"], arm=bundle["arm"], identity=bundle["identity"],
                attempt_number=1, mapping_sha256=bundle["mapping_sha256"],
                settings_sha256=bundle["settings_sha256"], status=status,
                raw_valid=valid, native_complete=not error and finish == "stop" and eos is True,
                fallback=None if valid else "deterministic_control", repaired=False,
                final_asset_ids=ranking, parent_error=forced_error, validation_error=validation_error,
                failure_reason=error or validation_error, result=result)


class Journal:
    def __init__(self, directory, contract, bundles):
        self.directory, self.contract, self.bundles = Path(directory), contract, bundles
        if self.directory.is_symlink():
            raise ValueError("Journal directory cannot be a symlink")
        self.directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.lock = os.fdopen(os.open(self.directory / ".lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600), "a+")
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
        routes = [(b["user_id"], b["arm"]) for b in self.bundles]
        if (not routes or len(set(routes)) != len(routes) or len(routes) % 2
                or any(routes[i][0] != routes[i+1][0] or routes[i][1] != "A0" or routes[i+1][1] != "A1"
                       for i in range(0, len(routes), 2))):
            raise ValueError("Require ordered unique paired users")
        if [b["identity"] for b in self.bundles] != self.contract["bundle_identities"]:
            raise ValueError("Ordered attempt identities differ")
        for b in self.bundles:
            if b["identity"] != digest(canonical({k: v for k, v in b.items() if k != "identity"})):
                raise ValueError("Bundle hash differs")
        run = self.directory / "run.json"
        if run.is_symlink():
            raise ValueError("Run seal cannot be a symlink")
        if not run.exists():
            if any(p.name not in {".lock"} and not p.name.startswith(".pending-") for p in self.directory.iterdir()):
                raise ValueError("Refuse unowned run artifacts")
            publish(run, canonical(self.contract))
        elif run.read_bytes() != canonical(self.contract):
            raise ValueError("Resume contract differs")
        bundles_path = self.directory / "bundles.json"
        if bundles_path.is_symlink():
            raise ValueError("Bundles cannot be a symlink")
        if bundles_path.exists():
            if bundles_path.read_bytes() != canonical(self.bundles):
                raise ValueError("Saved bundles differ")
        else:
            publish(bundles_path, canonical(self.bundles))
        self.events = self.directory / "events"
        self.raw = self.directory / "raw"
        if self.events.is_symlink() or self.raw.is_symlink():
            raise ValueError("Journal subdirectories cannot be symlinks")
        self.events.mkdir(exist_ok=True, mode=0o700)
        self.raw.mkdir(exist_ok=True, mode=0o700)
        self.seq, self.previous, self.sealed, self.pending, self.completed = 0, "0"*64, [], None, False
        for path in sorted(self.events.iterdir()):
            if path.name.startswith(".pending-"):
                continue
            if path.name != f"{self.seq:06d}.json" or path.is_symlink():
                raise ValueError("Journal gap or foreign event")
            raw = path.read_bytes()
            event = loads(raw)
            body = {k: v for k, v in event.items() if k != "sha256"}
            if (raw != canonical(event) or body["sequence"] != self.seq or body["previous"] != self.previous
                    or body["contract_sha256"] != digest(canonical(self.contract))
                    or event["sha256"] != digest(canonical(body))):
                raise ValueError("Journal checksum differs")
            self._accept(body["payload"])
            self.previous, self.seq = event["sha256"], self.seq + 1
        allowed = {f"{i:06d}.jsonl" for i in range(len(self.sealed) + int(self.pending is not None))}
        if any(p.name not in allowed or not p.is_file() or p.is_symlink() for p in self.raw.iterdir()):
            raise ValueError("Unreserved or foreign raw spool")

    def spool_path(self):
        return self.raw / f"{len(self.sealed):06d}.jsonl"

    def _record(self, result, forced_error, index):
        b = self.bundles[index]
        spool = read_spool(self.raw / f"{index:06d}.jsonl", b["identity"])
        terminal = spool["terminal"]
        if terminal is not None and terminal.get("terminal_token_is_eos") is not (terminal.get("terminal_token_id") in self.contract["eos_token_ids"]):
            raise ValueError("Terminal EOS claim differs from pinned token IDs")
        if ((not forced_error or spool["input_tokens_sha256"] is not None)
                and spool["input_tokens_sha256"] != digest(canonical(b["tokens"]))):
            raise ValueError("Worker actual tokens differ from reserved bundle")
        if result["raw_text"] != spool["raw_text"]:
            raise ValueError("Result/raw spool text differs")
        if not forced_error and (spool["damaged_tail"] or spool["terminal"] != result):
            raise ValueError("Unsealed or different worker terminal")
        return dict(classify(b, result, forced_error), spool={k: v for k, v in spool.items() if k != "terminal"})

    def _accept(self, payload):
        if self.completed:
            raise ValueError("Event after completion")
        kind = payload["type"]
        if kind == "reserved":
            if self.pending is not None or len(self.sealed) >= len(self.bundles):
                raise ValueError("Duplicate/overlapping reservation")
            b = self.bundles[len(self.sealed)]
            if payload != dict(type="reserved", identity=b["identity"], attempt_number=1):
                raise ValueError("Reservation identity/order differs")
            self.pending = payload
        elif kind == "sealed":
            if not self.pending:
                raise ValueError("Seal without reservation")
            record = payload["record"]
            expected = self._record(record["result"], record["parent_error"], len(self.sealed))
            if expected != record:
                raise ValueError("Claimed outcome differs from raw evidence")
            self.sealed.append(record)
            self.pending = None
        elif kind == "completed":
            if self.pending or len(self.sealed) != len(self.bundles) or payload != dict(type="completed", native_sha256=digest(self.native_bytes())):
                raise ValueError("Invalid completion seal")
            self.completed = True
        else:
            raise ValueError("Unknown attempt event")

    def append(self, payload):
        prior = list(self.sealed), self.pending, self.completed
        try:
            self._accept(payload)
        finally:
            self.sealed, self.pending, self.completed = prior
        body = dict(sequence=self.seq, previous=self.previous,
                    contract_sha256=digest(canonical(self.contract)), payload=payload)
        event = dict(body, sha256=digest(canonical(body)))
        publish(self.events / f"{self.seq:06d}.json", canonical(event))
        self._accept(payload)
        self.previous, self.seq = event["sha256"], self.seq + 1

    def reserve(self):
        b = self.bundles[len(self.sealed)]
        self.append(dict(type="reserved", identity=b["identity"], attempt_number=1))
        return b

    def seal(self, result, forced_error=None):
        record = self._record(result, forced_error, len(self.sealed))
        self.append(dict(type="sealed", record=record))
        return record

    def recover(self):
        # A parent crash can leave an MLX producer alive. Never race its spool.
        if self.pending is None:
            return
        with os.fdopen(os.open(self.directory / ".producer.lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600), "a+") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if self.pending:
                b = self.bundles[len(self.sealed)]
                spool = read_spool(self.spool_path(), b["identity"])
                result = spool["terminal"] or dict(identity=b["identity"], raw_text=spool["raw_text"],
                                                    error=None, finish_reason=None, terminal_token_is_eos=None)
                self.seal(result, "interrupted_completion_unknown_no_retry")

    def native_bytes(self):
        if self.pending or len(self.sealed) != len(self.bundles):
            raise ValueError("Every user-arm must be accounted for")
        return canonical(dict(schema="hw3-native-attempts-v1", contract_sha256=digest(canonical(self.contract)), records=self.sealed))

    def finish(self):
        native = self.native_bytes()
        normalized = dict(schema="hw3-independent-attempts-v1", protocol_hash=self.contract["protocol_hash"],
                          inputs_sha256=self.contract["inputs_canonical_sha256"], records=[
                              dict(user_id=r["user_id"], arm=r["arm"], mapping_sha256=r["mapping_sha256"],
                                   settings_sha256=r["settings_sha256"], status=r["status"], raw_text=r["result"]["raw_text"])
                              for r in self.sealed])
        for name, data in (("attempts-native.json", native), ("attempts-normalized.json", canonical(normalized))):
            path = self.directory / name
            if path.is_symlink():
                raise ValueError("Export cannot be a symlink")
            if path.exists():
                if path.read_bytes() != data:
                    raise ValueError("Existing export differs")
            else:
                publish(path, data)
        if not self.completed:
            self.append(dict(type="completed", native_sha256=digest(native)))


def drive(journal, generator):
    """Caller must stop the producer before raising WorkerFailure/interruption."""
    journal.recover()
    while len(journal.sealed) < len(journal.bundles):
        b = journal.reserve()
        path = journal.spool_path()
        try:
            result = generator(b, path)
        except WorkerFailure as exc:
            spool = read_spool(path, b["identity"])
            result = spool["terminal"] or dict(identity=b["identity"], raw_text=spool["raw_text"],
                                               error=None, finish_reason=None, terminal_token_is_eos=None)
            result = dict(result, parent_failure_details=exc.details)
            journal.seal(result, str(exc))
            raise  # Leave all unreserved arms untouched; explicit resume only.
        journal.seal(result)
    journal.finish()
