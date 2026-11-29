"""Spawned, single-attempt executor. Only the child imports MLX."""
from datetime import datetime, timezone
import json
import math
import multiprocessing
import os
from pathlib import Path
import time


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def atomic_json(path, value):
    path = Path(path)
    temporary = path.with_name(path.name + '.tmp')
    with temporary.open('w') as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)


def model_worker(state_path, identity, snapshot, prompt):
    from .model import Model
    state = dict(identity=identity, phase='loading', raw='', complete=None,
                 finish_reason=None, eos_observed=None, generated_tokens=None)
    def save(update):
        state.update(update)
        atomic_json(state_path, state)
    save({})
    try:
        model = Model(snapshot)
        save(dict(phase='generating', model=model.provenance))
        result = model.generate(prompt, progress=save)
        save(dict(**result, phase='finished'))
    except BaseException as exc:
        save(dict(failure_phase=state['phase'], phase='error', failure_reason=type(exc).__name__ + ': ' + str(exc)))


class Executor:
    """A failed termination poisons this executor; no replacement is permitted."""
    def __init__(self, context=None):
        self.context = context or multiprocessing.get_context('spawn')
        self.blocked = False

    def run(self, state_path, identity, snapshot, prompt, timeout, worker=model_worker):
        if self.blocked:
            raise RuntimeError('previous_worker_termination_unconfirmed')
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError('timeout must be finite and positive')
        began = time.monotonic()
        process = self.context.Process(target=worker,
            args=(str(state_path), identity, snapshot, prompt))
        status, reason, escalation = 'error', None, []
        started = False
        try:
            process.start()
            started = True
            remaining = max(0, timeout - (time.monotonic() - began))
            process.join(remaining)
            if process.is_alive():
                status, reason = 'timeout', 'hard_wall_clock_deadline'
            elif process.exitcode != 0:
                reason = 'abnormal_worker_exit'
            else:
                status = 'exited'
        except BaseException as exc:
            reason = 'worker_start_or_supervision_error: ' + type(exc).__name__ + ': ' + str(exc)
            # start() can fail after allocating a child.
            started = started or process.pid is not None
        finally:
            for action in ('terminate', 'kill'):
                if not started or not process.is_alive():
                    break
                escalation.append(action)
                try:
                    getattr(process, action)()
                    process.join(2)
                except Exception as exc:
                    escalation.append(action + '_error: ' + type(exc).__name__ + ': ' + str(exc))
            confirmed = not started or not process.is_alive()
            self.blocked = not confirmed
        state = {}
        if confirmed and Path(state_path).exists():
            try:
                state = json.loads(Path(state_path).read_text())
                if state.get('identity') != identity:
                    raise ValueError('worker_identity_mismatch')
            except Exception as exc:
                state = {}
                status, reason = 'error', 'worker_evidence_error: ' + str(exc)
        if not confirmed:
            status, reason = 'error', 'worker_termination_unconfirmed'
        elif status == 'exited':
            if state.get('phase') == 'finished':
                status = 'completed'
            else:
                status, reason = 'error', state.get('failure_reason', 'worker_exited_without_final_response')
        return dict(state=state, status=status, failure_reason=reason,
                    termination_confirmed=confirmed, termination_actions=escalation,
                    exitcode=process.exitcode if started else None,
                    elapsed_seconds=time.monotonic()-began)
