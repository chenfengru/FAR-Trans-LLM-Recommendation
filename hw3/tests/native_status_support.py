"""Source-pinned synthetic status definitions and Mac-only native test support.

Windows callers may inspect source pins and test normalized fixtures. They must
not call native_environment or claim those fixtures were emitted by a Journal.
"""
from __future__ import annotations

import ast
import contextlib
import importlib.abc
import json
import os
from pathlib import Path
import subprocess
import sys
import types

from hw3.evaluation import checks as c
from hw3.tests.synthetic_evaluator_fixture import make_example

ROOT = Path(__file__).resolve().parents[2]
NATIVE_REVISION = "b268b8fa992795485dc4144a126ac2ca1587b350"
EVALUATOR_BASE = "9a29335f909beaa9f93e5751957097928de7c2e0"
MAC_SUPPORTED = sys.platform == "darwin" and os.name == "posix"


def case(name, finish="stop", eos=True, text="valid", *, error=None, forced=None,
         tokens=True, status="returned", complete=True, valid=False):
    return dict(name=name, finish=finish, eos=eos, text=text, error=error, forced=forced,
                tokens=tokens, status=status, native_complete=complete, raw_valid=valid)


CASES = [
    case("stop_eos_complete", valid=True),
    case("stop_eos_malformed", text="malformed"),
    case("stop_eos_out_of_pool", text="outside"),
    case("stop_eos_duplicate", text="duplicate"),
    case("empty_text_with_eos", text="empty"),
    case("length_complete", "length", False, status="truncated", complete=False, valid=True),
    case("stop_without_eos_complete", eos=False, status="truncated", complete=False, valid=True),
    case("length_with_eos_complete", "length", True, status="truncated", complete=False, valid=True),
    case("length_partial", "length", False, "partial", status="truncated", complete=False),
    case("stop_without_eos_partial", eos=False, text="partial", status="truncated", complete=False),
    case("empty_no_tokens", None, False, "empty", tokens=False, status="error", complete=False),
    case("unknown_finish_valid_text", "SYN-unknown", True, status="error", complete=False),
    case("worker_error_valid_text", error="SYN-generation-error", status="error", complete=False),
    case("hard_timeout_valid_text", forced="generation_hard_timeout", status="error", complete=False),
    case("transport_error_valid_text", forced="worker_process_lost", status="error", complete=False),
]


def text_for(bundle, observation):
    aliases = bundle["aliases_by_position"]
    return {"valid": json.dumps(aliases[:10]), "malformed": "not JSON",
            "outside": json.dumps(aliases[:9] + ["C99"]), "duplicate": json.dumps([aliases[0]] * 10),
            "partial": '["C01",', "empty": ""}[observation["text"]]


def normalized_fixture(observation):
    """Independent fabricated input/attempt fixture, NOT a native saved export."""
    inputs, attempts, truth = make_example()
    for record in attempts["records"]:
        user = next(r for r in inputs["users"] if r["user_id"] == record["user_id"])
        record.update(status=observation["status"], raw_text=text_for(user["arms"][record["arm"]], observation))
    return inputs, attempts, truth


def _git(root, *args):
    return subprocess.check_output(["git", "-c", f"safe.directory={root.as_posix()}", "-C", str(root), *args],
                                   text=True).strip()


def source_pins(native_root):
    root = Path(native_root).resolve()
    c.require(_git(root, "rev-parse", "HEAD") == NATIVE_REVISION, "Wrong native source revision")
    runner_name = "hw3/inference/paired_runner.py"
    runner_path = root / runner_name
    c.require(not runner_path.is_symlink() and runner_path.resolve().is_relative_to(root), "Runner source escapes checkout")
    c.require(_git(root, "hash-object", f"--path={runner_name}", str(runner_path)) ==
              _git(root, "rev-parse", f"{NATIVE_REVISION}:{runner_name}"), "Runner source differs before source-list inspection")
    tree = ast.parse(runner_path.read_text(encoding="utf-8"))
    node = next(n for n in tree.body if isinstance(n, ast.Assign)
                and any(isinstance(t, ast.Name) and t.id == "SOURCE_FILES" for t in n.targets))
    paths = ast.literal_eval(node.value)
    maps = {}
    for checkout, revision, names in ((root, NATIVE_REVISION, paths), (ROOT, EVALUATOR_BASE, (
            "hw3/evaluation/checks.py", "hw3/evaluation/independent_eval.py", "hw3/evaluation/paired_statistics.py"))):
        c.require(not _git(checkout, "diff", "HEAD", "--", *names), "Pinned sources have local changes")
        selected = {}
        for name in names:
            path = checkout / name
            c.require(not path.is_symlink() and path.resolve().is_relative_to(checkout), "Source path escapes checkout")
            expected = _git(checkout, "rev-parse", f"{revision}:{name}")
            actual = _git(checkout, "hash-object", f"--path={name}", str(path))
            c.require(actual == expected, "Source Git blob differs")
            selected[name] = dict(git_blob=actual, raw_sha256=c.sha(path.read_bytes()))
        maps["native" if checkout == root else "evaluator_core"] = selected
    return dict(native_revision=NATIVE_REVISION, evaluator_core_revision=EVALUATOR_BASE, files=maps)


class NoModels(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split(".")[0] in {"mlx", "mlx_lm", "transformers", "torch"}:
            raise AssertionError("Model/framework import forbidden in synthetic native audit")
        return None


@contextlib.contextmanager
def native_environment(native_root):
    c.require(MAC_SUPPORTED, "Actual Journal suite requires Mac POSIX; no compatibility mocks are supplied")
    root = Path(native_root).resolve()
    pins = source_pins(root)
    c.require(not any(sys.modules.get(n) is not None for n in ("mlx", "mlx_lm", "transformers", "torch")),
              "Use a fresh process without loaded model frameworks")
    guard, previous = NoModels(), sys.path[:]
    sys.meta_path.insert(0, guard)
    sys.path.append(str(root))  # namespace packages: local evaluator, external pinned native modules
    try:
        from hw3.inference import attempt_journal, paired_runner, paired_worker
        from hw3.handoff import normalized_inputs
        for module in (attempt_journal, paired_runner, paired_worker, normalized_inputs):
            c.require(Path(module.__file__).resolve().is_relative_to(root), "Unexpected native module location")
        for name, module in list(sys.modules.items()):
            source = getattr(module, "__file__", None)
            if source and name.startswith(("hw2.", "hw3.inference.", "hw3.id_swap.", "hw3.handoff.")):
                path = Path(source).resolve()
                for checkout in (ROOT, root):
                    if path.is_relative_to(checkout):
                        relative = path.relative_to(checkout).as_posix()
                        if relative in pins["files"]["native"]:
                            c.require(c.sha(path.read_bytes()) == pins["files"]["native"][relative]["raw_sha256"],
                                      "Imported shared source bytes differ from native pins")
                        break
        yield types.SimpleNamespace(journal=attempt_journal, runner=paired_runner, worker=paired_worker,
                                    handoff=normalized_inputs, pins=pins)
        c.require(source_pins(root) == pins, "Native/evaluator source bytes changed during audit")
    finally:
        sys.path[:] = previous
        sys.meta_path.remove(guard)


class SyntheticTokenizer:
    def apply_chat_template(self, messages, *, tokenize, add_generation_prompt):
        assert tokenize is False and add_generation_prompt is True
        return "SYN-CHAT\n" + messages[0]["content"] + "\nSYN-ASSISTANT:"

    def encode(self, rendered, *, add_special_tokens, truncation):
        assert add_special_tokens is False and truncation is False
        return list(range(113))


def native_plan(native, users=2):
    """Actual assembler/make_bundles with fabricated history and a stub tokenizer.

    This is NOT production preflight or model inventory attestation.
    """
    assets = list(c.ALIASES)  # collision catches any second inverse mapping of Control
    ids = [f"SYN-NATIVE-USER-{i:02d}" for i in range(users)]
    protocol = dict(schema="fkn-hw3-development-window-v1", cutoff="2021-03-01", end_exclusive="2021-04-01",
                    users=ids, eligible_assets=assets, candidate_count=50, k=10, exclude_seen=False)
    protocol["protocol_hash"] = c.sha(json.dumps(protocol, sort_keys=True).encode())
    entries = [dict(user_id=u, candidate_ids=assets[:], feature_rows=[dict(
        candidate_id=a, prior_asset_buys=i % 6, category_affinity=round(i / 100, 6),
        normalized_popularity=round((50-i) / 50, 6)) for i, a in enumerate(assets)]) for u in ids]
    manifest = dict(protocol_hash=protocol["protocol_hash"], cutoff_exclusive=protocol["cutoff"], users=entries)
    contexts = [dict(user_id=u, candidate_assets=[dict(id=a) for a in assets]) for u in ids]
    settings = dict(schema="hw3-inference-settings-preimage-v1", model_repo="SYN-model-not-loaded",
                    model_revision="SYN-revision", model_inventory_sha256="1"*64,
                    tokenizer_sha256="2"*64, chat_template_sha256="3"*64,
                    runner_source_sha256=native.pins["files"]["native"]["hw3/inference/paired_runner.py"]["raw_sha256"],
                    python_version=sys.version.split()[0], generation=dict(temperature=0.0, max_tokens=512, seed=0))
    inputs = native.handoff.assemble_inputs(protocol, manifest, contexts, settings=settings, permutation_seed=3101)
    bundles, _ = native.runner.make_bundles(inputs, settings, {"permutation_seed": 3101}, SyntheticTokenizer())
    contract = dict(schema="hw3-mlx-run-v1", protocol_hash=protocol["protocol_hash"],
                    inputs_canonical_sha256=c.sha(c.canonical(inputs)), eos_token_ids=[123],
                    bundle_identities=[b["identity"] for b in bundles], model_inventory={},
                    settings_preimage=settings, source_sha256={k: v["raw_sha256"] for k, v in native.pins["files"]["native"].items()},
                    packages={}, installed_packages={}, synthetic=True)
    return inputs, contract, bundles


def answer(native, bundle, path, observation=CASES[0]):
    raw = text_for(bundle, observation)
    spool = native.journal.Spool(path, bundle["identity"], input_tokens_sha256=c.sha(c.canonical(bundle["tokens"])))
    try:
        token = (123 if observation["eos"] else 124) if observation["tokens"] else None
        if token is not None:
            spool.write("chunk", dict(text=raw, token=token))
        result = dict(identity=bundle["identity"], raw_text=raw, error=observation["error"],
                      finish_reason=observation["finish"], terminal_token_is_eos=observation["eos"],
                      terminal_token_id=token, stats={"synthetic": True})
        spool.write("terminal", result)
        return result
    finally:
        spool.close()
