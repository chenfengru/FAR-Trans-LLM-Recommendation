"""Versioned portable-interface helpers; no implicit experiments or downloads."""
from contextlib import contextmanager
import hashlib
import json
import math
from pathlib import Path
import re


def require(ok, message):
    if not ok:
        raise ValueError(message)


def canonical(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def strict_json(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            require(key not in out, "duplicate JSON key")
            out[key] = value
        return out
    return json.loads(raw, object_pairs_hook=pairs,
        parse_constant=lambda value: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def pin(value):
    require(type(value) is str and re.fullmatch('[0-9a-f]{64}', value), "external SHA-256 required")
    return value


def read_pinned(path, expected):
    pin(expected); path = Path(path)
    require(path.is_file() and not path.is_symlink(), "missing/unsafe input: " + path.name)
    raw = path.read_bytes()
    require(sha(raw) == expected, "input SHA-256 mismatch: " + path.name)
    return raw


def write_new(path, raw):
    path = Path(path)
    require(not path.is_symlink(), "unsafe output")
    with path.open('xb') as f:
        f.write(raw)


def seal(directory):
    directory = Path(directory)
    value = {p.name: {'sha256': sha(p.read_bytes()), 'bytes': p.stat().st_size}
             for p in sorted(directory.iterdir()) if p.is_file()}
    write_new(directory / 'INVENTORY.json', canonical(value))
    return sha((directory / 'INVENTORY.json').read_bytes())


def read_sealed(directory, external_pin):
    directory = Path(directory)
    require(not directory.is_symlink() and not (directory / 'FAILURE.json').exists(), "failed/unsafe bundle")
    inv = strict_json(read_pinned(directory / 'INVENTORY.json', external_pin))
    require(type(inv) is dict and inv, "empty inventory")
    require({p.name for p in directory.iterdir()} == set(inv) | {'INVENTORY.json'}, "inventory coverage")
    payloads = {}
    for name, binding in inv.items():
        require(Path(name).name == name and name not in ('.', '..'), "unsafe inventory member")
        raw = read_pinned(directory / name, binding['sha256'])
        require(len(raw) == binding['bytes'], "inventory size mismatch")
        payloads[name] = raw
    return payloads


@contextmanager
def fresh_directory(path):
    path = Path(path)
    require(not path.is_symlink(), "unsafe output directory")
    path.mkdir(parents=False, exist_ok=False, mode=0o700)
    try:
        yield path
    except BaseException as exc:
        write_new(path / 'FAILURE.json', canonical({'error': type(exc).__name__, 'retry': False}))
        raise


def identifiers(values, count=None):
    require(type(values) is list and values and
            all(type(v) is str and v and v == v.strip() for v in values), "identifier list")
    require(len(set(values)) == len(values) and (count is None or len(values) == count), "identifier count")
    return set(values)


def source_view(paths):
    """Explicit new-interface LF-view identity, never historical raw-byte attestation."""
    root = Path(__file__).resolve().parents[1]
    return {p: {'raw_sha256': sha((root / p).read_bytes()),
                'lf_view_sha256': sha((root / p).read_bytes().replace(b'\r\n', b'\n'))}
            for p in paths}
