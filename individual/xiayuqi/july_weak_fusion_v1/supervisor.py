"""One subprocess with observed phase/wall/RSS caps; Windows and Linux only."""
import ctypes
import json
import os
from pathlib import Path
import subprocess
import sys
import time

CAPS = {'integrity': 60, 'scoring': 30, 'bootstrap': 120, 'serialization': 30}


def rss_bytes(pid):
    if sys.platform == 'win32':
        from ctypes import wintypes
        class Counters(ctypes.Structure):
            _fields_ = [('cb', wintypes.DWORD), ('faults', wintypes.DWORD)] + [
                (name, ctypes.c_size_t) for name in ('peak', 'working', 'paged_peak', 'paged',
                    'nonpaged_peak', 'nonpaged', 'pagefile', 'pagefile_peak')]
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        psapi = ctypes.WinDLL('psapi', use_last_error=True)
        psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
        handle = kernel.OpenProcess(0x0400 | 0x0010, False, pid)
        if not handle:
            raise OSError('cannot observe worker memory')
        try:
            row = Counters(); row.cb = ctypes.sizeof(row)
            if not psapi.GetProcessMemoryInfo(handle, ctypes.byref(row), row.cb):
                raise OSError('cannot measure worker memory')
            return max(row.working, row.peak)
        finally:
            kernel.CloseHandle(handle)
    if sys.platform.startswith('linux'):
        rows = (Path('/proc')/str(pid)/'status').read_text().splitlines()
        return max(int(v.split()[1])*1024 for v in rows if v.startswith(('VmRSS:', 'VmHWM:')))
    raise OSError('live supervisor supports Windows/Linux; Mac not implemented or verified')


def monitor(command, output, *, wall=240, memory=2**30, caps=CAPS,
            launch=subprocess.Popen, measure=rss_bytes):
    output = Path(output)
    if wall <= 0 or memory <= 0 or set(caps) != set(CAPS):
        raise ValueError('invalid caps')
    started = time.monotonic(); child = None; entered = False; reason = None
    peak = 0; phase = 'integrity'; phase_start = started; seen = ['integrity']
    actions = []
    # Externally scoped final calls use defaults; smaller caps are synthetic-test seams.
    with (output/'stdout').open('xb') as stdout, (output/'stderr').open('xb') as stderr:
        try:
            entered = True
            child = launch(command, stdout=stdout, stderr=stderr, env={**os.environ,
                'OMP_NUM_THREADS': '1', 'OPENBLAS_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1',
                'PYTHONDONTWRITEBYTECODE': '1'})
            while child.poll() is None:
                now = time.monotonic()
                if now-started > wall:
                    reason = 'wall_limit'; break
                p = output/'PHASE.json'
                if p.exists():
                    row = json.loads(p.read_bytes()); current = row['phase']
                    if current not in caps or list(CAPS).index(current) < list(CAPS).index(phase):
                        raise ValueError('invalid phase transition')
                    if current != phase:
                        phase = current; phase_start = now; seen.append(phase)
                if now-phase_start > caps[phase]:
                    reason = 'phase_limit_'+phase; break
                try:
                    measured = measure(child.pid)
                except OSError:
                    if child.poll() is not None:
                        break
                    raise
                if type(measured) is not int or measured < 0:
                    raise ValueError('invalid RSS observation')
                peak = max(peak, measured)
                if peak > memory:
                    reason = 'memory_limit'; break
                time.sleep(.025)
        except BaseException as exc:
            reason = 'supervision_'+type(exc).__name__
        finally:
            if child is not None:
                for action in ('terminate', 'kill'):
                    if child.poll() is not None:
                        break
                    actions.append(action)
                    try:
                        getattr(child, action)(); child.wait(timeout=2)
                    except Exception:
                        pass
    confirmed = (not entered) if child is None else child.poll() is not None
    receipt = dict(exitcode=None if child is None else child.returncode,
        termination_confirmed=confirmed, reason=reason, elapsed_seconds=time.monotonic()-started,
        peak_rss_bytes=peak, observed_phases=seen, termination_actions=actions,
        launch_factory_entered=entered, known_pid=None if child is None else child.pid,
        memory_observation='sampled current/OS peak child RSS; not total process-tree memory')
    (output/'SUPERVISION.json').write_text(json.dumps(receipt, sort_keys=True)+'\n', encoding='utf-8')
    return receipt
