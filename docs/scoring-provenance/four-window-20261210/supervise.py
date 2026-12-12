"""One CPU worker, phase timeouts and explicit protocol 4GiB cap; never retries."""
import ctypes
from ctypes import wintypes
import hashlib,json,os,pathlib,subprocess,sys,time
root=pathlib.Path(__file__).resolve().parent
worker='individual/xiayuqi/cpu_track_a/temporal_expansion.py'
sha=lambda p:hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
protocol='docs/final-temporal-cpu-four-window-proposal-2026-12-10.json'
assert sha(protocol)=='54e7dbc91e98675e0d4bcd6ea0c139f1a3abcd3be5cdc638ddfc04b4046d9262'
assert not (root/'run').exists() and not (root/'STARTED.json').exists()
pre=dict(protocol_sha256=sha(protocol),worker_sha256=sha(worker),supervisor_sha256=sha(__file__),test_file_sha256=sha('individual/xiayuqi/cpu_track_a/test_temporal_expansion.py'),source_pins={n:sha('individual/xiayuqi/cpu_track_a/'+n) for n in ('temporal_ltr.py','input_bridge.py','cpu_references.py','matched_scoring.py')},authorization='User explicitly requests CPU four-window fit and full July10604 comparison; Chen confirmation #47 comment7592831254',fits=1,retries=0,labels_scope='Feb/Mar/Apr/May training; saved July truth; no September projection/scoring')
(root/'PRE-RUN.json').write_text(json.dumps(pre,sort_keys=True,indent=2)+'\n')
args=[sys.executable,'-B','-m','individual.xiayuqi.cpu_track_a.temporal_expansion']
(root/'command.json').write_text(json.dumps(dict(argv=args,threads=4,environment=dict(PYTHONHASHSEED='0',OMP_NUM_THREADS='4',PYTHONDONTWRITEBYTECODE='1')),indent=2)+'\n')
class Counters(ctypes.Structure):
 _fields_=[('cb',wintypes.DWORD),('faults',wintypes.DWORD)]+[(n,ctypes.c_size_t) for n in ('peak','working','quota_peak_paged','quota_paged','quota_peak_nonpaged','quota_nonpaged','page','peak_page')]
info=ctypes.windll.psapi.GetProcessMemoryInfo
info.argtypes=[wintypes.HANDLE,ctypes.POINTER(Counters),wintypes.DWORD];info.restype=wintypes.BOOL
start=time.monotonic();phase_start=start;phase='build';peak=0;reason=None
with (root/'STARTED.json').open('x') as f:json.dump(dict(started=True,worker_sha256=pre['worker_sha256'],fits_allowed=1),f)
with (root/'stdout.log').open('xb') as stdout,(root/'stderr.log').open('xb') as stderr:
 child=subprocess.Popen(args,stdout=stdout,stderr=stderr,env=dict(os.environ,PYTHONHASHSEED='0',OMP_NUM_THREADS='4',PYTHONDONTWRITEBYTECODE='1'))
 while child.poll() is None:
  progress=root/'run/PROGRESS.json'
  if progress.exists():
   try:new=json.loads(progress.read_bytes())[-1]['phase']
   except (ValueError,IndexError):new=phase
   if new!=phase:phase=new;phase_start=time.monotonic()
  counter=Counters();counter.cb=ctypes.sizeof(counter)
  if info(wintypes.HANDLE(int(child._handle)),ctypes.byref(counter),counter.cb):peak=max(peak,counter.peak)
  if peak>4*2**30:reason='4GiB_peak_rss_cap'
  elif time.monotonic()-phase_start>{'build':900,'fit':900,'validate':300,'bootstrap':300,'complete':30}.get(phase,0):reason='hard_phase_timeout_'+phase
  elif time.monotonic()-start>2460:reason='hard_total_timeout'
  if reason:
   child.terminate()
   try:child.wait(timeout=10)
   except subprocess.TimeoutExpired:child.kill();child.wait(timeout=10)
   break
  time.sleep(1)
 rc=child.wait()
receipt=dict(exit_code=rc,stop_reason=reason,worker_seconds=time.monotonic()-start,phase=phase,pid=child.pid,observed_peak_rss_bytes=peak,retries=0,termination_confirmed=child.poll() is not None)
(root/'SUPERVISION.json').write_text(json.dumps(receipt,indent=2)+'\n');print(json.dumps(receipt))
if rc or reason:print((root/'stderr.log').read_text(errors='replace')[-3500:])
sys.exit(rc if rc else int(reason is not None))
