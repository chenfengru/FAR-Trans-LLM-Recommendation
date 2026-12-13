"""One official433 CPU worker; hard limits, no retry or experiment expansion."""
import ctypes
from ctypes import wintypes
import hashlib,json,os,pathlib,subprocess,sys,time
R=pathlib.Path(__file__).resolve().parent
worker=R/'prepare_and_evaluate.py';sha=lambda p:hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
assert not (R/'STARTED.json').exists() and not (R/'run').exists()
plan=dict(schema='official433-worker-start-v1',worker_sha256=sha(worker),supervisor_sha256=sha(__file__),model_sha256=sha('outputs/temporal-cpu-20261208-v1/run/lightgbm-model.txt'),protocol_sha256=sha('outputs/final-official433-intake-20261211/FAR_Trans_GSB_FKN_Final_433_v2/protocol.json'),authorization='User executes new433 frozen CPU prediction and one official evaluation; not team-final submission or model search',fits=0,official_evaluator_calls_allowed=1,retries=0,threads=4)
assert plan['model_sha256']=='2d211d778b6da1d8209825a1e00d76156b79f9250e8f5a13027fbaeff9875d7e'
assert plan['protocol_sha256']=='6bd2b7ef52c4e213f82537c73247e8d920ffcaa8430bff7153015ec23ea764a9'
with (R/'STARTED.json').open('x') as f:json.dump(plan,f,sort_keys=True,indent=2)
class Counters(ctypes.Structure):
 _fields_=[('cb',wintypes.DWORD),('faults',wintypes.DWORD)]+[(n,ctypes.c_size_t) for n in ('peak','working','quota_peak_paged','quota_paged','quota_peak_nonpaged','quota_nonpaged','page','peak_page')]
info=ctypes.windll.psapi.GetProcessMemoryInfo
info.argtypes=[wintypes.HANDLE,ctypes.POINTER(Counters),wintypes.DWORD];info.restype=wintypes.BOOL
start=time.monotonic();phase_start=start;phase='prepare';peak=0;reason=None
with (R/'stdout.log').open('xb') as stdout,(R/'stderr.log').open('xb') as stderr:
 child=subprocess.Popen([sys.executable,'-B',str(worker)],stdout=stdout,stderr=stderr,env=dict(os.environ,PYTHONHASHSEED='0',OMP_NUM_THREADS='4',PYTHONDONTWRITEBYTECODE='1'))
 while child.poll() is None:
  p=R/'PROGRESS.json'
  if p.exists():
   try:new=json.loads(p.read_bytes())['phase']
   except ValueError:new=phase
   if new!=phase:phase=new;phase_start=time.monotonic()
  c=Counters();c.cb=ctypes.sizeof(c)
  if info(wintypes.HANDLE(int(child._handle)),ctypes.byref(c),c.cb):peak=max(peak,c.peak)
  if peak>4*2**30:reason='4GiB_preparation_worker_peak_cap'
  elif time.monotonic()-phase_start>{'prepare':300,'evaluate':150,'complete':30}.get(phase,0):reason='hard_phase_timeout_'+phase
  elif time.monotonic()-start>450:reason='hard_total_timeout'
  if reason:
   child.terminate()
   try:child.wait(timeout=10)
   except subprocess.TimeoutExpired:child.kill();child.wait(timeout=10)
   break
  time.sleep(1)
 rc=child.wait()
receipt=dict(exit_code=rc,stop_reason=reason,worker_seconds=time.monotonic()-start,last_observed_phase=phase,pid=child.pid,observed_preparation_worker_peak_rss_bytes=peak,evaluator_subprocess_timeout_seconds=120,evaluator_memory_not_independently_sampled=True,termination_confirmed=child.poll() is not None,retries=0)
(R/'SUPERVISION.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n');print(json.dumps(receipt))
if rc or reason:print((R/'stderr.log').read_text(errors='replace')[-2500:])
sys.exit(rc if rc else int(reason is not None))
