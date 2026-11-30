"""Spawned, single-attempt executor. Only the child imports MLX."""
from datetime import datetime, timezone
import json
import math
import multiprocessing
import os
import signal
import threading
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


class PreStartRefusal(RuntimeError):
    """The guard rejected execution before invoking process.start()."""


def start_with_deadline(process, deadline):
    """Bound Python's spawn startup on the main thread (macOS/POSIX).

    An interrupted start with no PID is ambiguous: the caller must poison the
    executor rather than assume that no child was created. This does not
    promise recovery from an uninterruptible native kernel operation.
    """
    if threading.current_thread() is not threading.main_thread():
        raise PreStartRefusal('spawn_start_requires_main_thread')
    if not hasattr(signal, 'setitimer'):
        raise PreStartRefusal('spawn_start_deadline_unsupported')
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError('worker_start_deadline')
    old_timer = signal.getitimer(signal.ITIMER_REAL)
    if old_timer[0] > 0 or old_timer[1] > 0:
        raise PreStartRefusal('active_sigalrm_timer_conflict')
    old_handler = signal.getsignal(signal.SIGALRM)
    def alarm_handler(_signum, _frame):
        raise TimeoutError('worker_start_deadline')
    signal.signal(signal.SIGALRM, alarm_handler)
    try:
        signal.setitimer(signal.ITIMER_REAL, remaining)
        process.start()
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, old_handler)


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
        uncertain_start = False
        deadline = began + timeout
        try:
            start_with_deadline(process, deadline)
            started = True
            remaining = max(0, deadline - time.monotonic())
            process.join(remaining)
            if process.is_alive() or time.monotonic() > deadline:
                status, reason = 'timeout', 'hard_wall_clock_deadline'
            elif process.exitcode != 0:
                reason = 'abnormal_worker_exit'
            else:
                status = 'exited'
        except TimeoutError as exc:
            status, reason = 'timeout', str(exc)
            started = started or process.pid is not None
            # A startup interrupted before PID publication may still have
            # created a child. Do not mark termination as confirmed.
            uncertain_start = not started
        except PreStartRefusal as exc:
            # This exception occurs only before process.start() was invoked.
            reason = 'worker_start_refused: ' + str(exc)
        except BaseException as exc:
            reason = 'worker_start_or_supervision_error: ' + type(exc).__name__ + ': ' + str(exc)
            started = started or process.pid is not None
            # A non-timeout exception can also occur after OS process creation
            # but before multiprocessing has published its PID. Fail closed.
            if not started:
                uncertain_start = True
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
            confirmed = (not started or not process.is_alive()) and not uncertain_start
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
