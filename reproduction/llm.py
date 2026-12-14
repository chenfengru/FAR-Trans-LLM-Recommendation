"""Versioned dispatch to the unchanged, guarded Official433 MLX adapter.

Plan/check is model-free. --execute requires new scoped dispatch authority AND
the native adapter's own new authorization. Historical permits are not reusable.
"""
import argparse
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time

from .common import canonical, fresh_directory, read_pinned, require, seal, sha, strict_json, write_new

REVISION = 'a2f7af3008d7e6794b1a28ba72deb9af91731e5d'
MODEL_REVISION = '52a5ab34fa604bc8af6d3ce0cac0cab10b7eb495'
MODEL = 'Qwen/Qwen3-4B-MLX-4bit'
ARCHIVE_PIN = '2fd2cfd8e9c367ca07619e35ad1d7b0f2653b45f466c1dc99e5bf4a6119852c6'
METHOD_PINS = {
 'individual/chenfengru/final_llm_v1/prompt_contract.py': '625950307dcdc6321d980925b4ed892402666da704529c2f932f939f4fc0df99',
 'individual/chenfengru/final_llm_constrained_v1/constraint.py': 'c0ac3973c9973e4bdca6a28bc305d76b10b77c17a29611a3acf15ffa3982a1b1',
 'hw2/inference/output_validation.py': '908afceba0b419ee8c090bf405194ced50243fe28158eda9ad2caaf6848d6510'}
HISTORICAL_PERMIT = '54fef4d16ff5afd8c5da356c4e4f0d68f5a40653b2682dc39e1d84c09ab53c5e'


def config(path, expected):
    c = strict_json(read_pinned(path, expected))
    require(c['schema'] == 'portable-mlx-dispatch-v1' and c['source_revision'] == REVISION
        and c['model'] == MODEL and c['model_revision'] == MODEL_REVISION,
        "frozen MLX model/source configuration")
    require(c['generation'] == dict(temperature=0, seed=0, enable_thinking=False,
        max_output_tokens=256, prefill_step_size=2048, context_limit=8192,
        history_cap=20, alias_seed=20261207, display_seed=20261206), "decoder/prompt drift")
    for key in ('python', 'source_checkout', 'model_snapshot', 'archive', 'profiles', 'run'):
        require(type(c[key]) is str and Path(c[key]).expanduser().is_absolute(), "absolute configured path required: " + key)
    return c


def model_home(snapshot):
    p = Path(snapshot).expanduser().absolute()
    suffix = ('.cache', 'huggingface', 'hub', 'models--Qwen--Qwen3-4B-MLX-4bit', 'snapshots', MODEL_REVISION)
    require(tuple(p.parts[-6:]) == suffix, "frozen adapter requires its exact cache layout")
    return p.parents[5]


def command(c, phase):
    """Return argv/environment without importing MLX, tokenizer or native modules."""
    require(phase in ('preflight', 'full', 'verify'), "unknown native operation")
    python = c['python']; module = 'individual.chenfengru.final_official433_production_v1.'
    if phase == 'preflight':
        argv = [python, '-B', '-m', module+'preparation', '--archive', c['archive'], '--output', c['profiles']]
    elif phase == 'full':
        require(c['permit_sha256'] != HISTORICAL_PERMIT, "historical permit cannot authorize a new run")
        require(Path(c['permit']).is_absolute(), "native permit path required")
        argv = [python, '-B', '-m', module+'execution', 'full', '--archive', c['archive'],
            '--profiles', str(Path(c['profiles'])/'PROFILES.json'), '--run', c['run'],
            '--permit', c['permit'], '--permit-sha256', c['permit_sha256']]
    else:
        argv = [python, '-B', '-m', module+'execution', 'verify', '--run', c['run'],
                '--inventory-sha256', c['run_inventory_sha256']]
    # Original DEFAULT_MODEL is ~/.cache/...: configure its home in this child only.
    env = dict(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', HOME=str(model_home(c['model_snapshot'])))
    return argv, env


def readiness(c, phase):
    checkout = Path(c['source_checkout']); issues = []
    if platform.system() != 'Darwin' or platform.machine() != 'arm64':
        issues.append('native launch requires Apple Silicon macOS; no alternate backend')
    if not checkout.is_dir(): issues.append('missing source_checkout')
    if not Path(c['python']).is_file() or not os.access(c['python'], os.X_OK):
        issues.append('missing or non-executable python')
    if phase in ('preflight', 'full'):
        if not Path(c['model_snapshot']).expanduser().is_dir(): issues.append('missing model snapshot')
    if phase == 'preflight' and Path(c['profiles']).exists():
        issues.append('new preflight directory already exists')
    if phase in ('full', 'verify'):
        path, key = ((Path(c['permit']), 'permit_sha256') if phase == 'full'
                     else (Path(c['run'])/'INVENTORY.json', 'run_inventory_sha256'))
        try:
            read_pinned(path, c[key])
        except (OSError, ValueError):
            issues.append('missing or mismatched '+key)
    if checkout.is_dir():
        try:
            observed = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=checkout, text=True).strip()
            if observed != REVISION: issues.append('use exact frozen native Git checkout, not integration head')
        except (OSError, subprocess.SubprocessError): issues.append('native Git history unavailable')
        for path, expected in METHOD_PINS.items():
            p = checkout/path
            if not p.is_file() or sha(p.read_bytes()) != expected:
                issues.append('native raw method pin mismatch: '+path)
    if not Path(c['archive']).is_file(): issues.append('missing archive')
    elif sha(Path(c['archive']).read_bytes()) != ARCHIVE_PIN:
        issues.append('input archive does not match approved original433 bytes')
    if phase == 'full':
        if Path(c['run']).exists(): issues.append('new native run directory already exists')
        if not (Path(c['profiles'])/'PROFILES.json').is_file(): issues.append('accepted preflight profiles missing')
    return issues


def authorize(raw, external_pin, cpin, phase, output):
    require(sha(raw) == external_pin and external_pin != HISTORICAL_PERMIT, "new dispatch authorization pin")
    p = strict_json(raw)
    require(p['schema'] == 'portable-mlx-dispatch-authorization-v1'
        and p['operation'] == phase and p['config_sha256'] == cpin
        and p['interface_sha256'] == sha(Path(__file__).read_bytes())
        and p['receipt_directory'] == str(Path(output).resolve()), "dispatch scope mismatch")
    for name in ('owner_reference', 'review_reference', 'input_access_reference'):
        require(type(p[name]) is str and p[name].strip(), "actual independently authenticated reference required")
    require(p['owner_reference'] != p['review_reference'], "independent review reference required")
    return p


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--config-sha256', required=True)
    parser.add_argument('--phase', choices=('preflight', 'full', 'verify'), required=True)
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--authorization', type=Path); parser.add_argument('--authorization-sha256')
    parser.add_argument('--receipts', type=Path)
    a = parser.parse_args(argv); c = config(a.config, a.config_sha256)
    args, env = command(c, a.phase); issues = readiness(c, a.phase)
    if not a.execute:
        print(json.dumps(dict(schema='portable-mlx-command-plan-v1', argv=args, environment=env,
            cwd=c['source_checkout'], blockers=issues, executed=False, model_calls=0,
            prompt_contract='frozen candidate-only last20 events; separate aliases/display',
            output_contract='10 distinct aliases, complete constrained JSON and EOS; native original-ID projection'), indent=2))
        return
    require(a.authorization and a.authorization_sha256 and a.receipts, "new dispatch authorization and receipts required")
    authorize(read_pinned(a.authorization, a.authorization_sha256), a.authorization_sha256,
              a.config_sha256, a.phase, a.receipts)
    require(not issues, 'native prerequisites blocked: '+'; '.join(issues))
    with fresh_directory(a.receipts) as out:
        write_new(out/'REQUEST.json', canonical(dict(argv=args, environment=env, config_sha256=a.config_sha256,
            source_revision=REVISION, operation=a.phase, authorization_sha256=a.authorization_sha256)))
        began = time.monotonic()
        # Native adapter retains its own supervised workers, cumulative cap, failure
        # latch, runtime/model/token checks and one-use native permit. No monkeypatch.
        with (out/'stdout').open('xb') as stdout, (out/'stderr').open('xb') as stderr:
            done = subprocess.run(args, cwd=c['source_checkout'], env={**os.environ, **env}, stdout=stdout, stderr=stderr)
        write_new(out/'PROCESS.json', canonical(dict(returncode=done.returncode,
            elapsed_seconds=time.monotonic()-began, native_acceptance_pending=True)))
        require(done.returncode == 0, "native adapter failed; inspect private evidence, no automatic retry")
        seal(out)


if __name__ == '__main__':
    main()
