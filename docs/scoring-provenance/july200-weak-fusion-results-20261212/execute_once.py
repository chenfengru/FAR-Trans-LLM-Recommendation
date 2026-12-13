"""One reviewed/authorized July200 batch. No retry or Official433 scoring."""
import hashlib,json,pathlib,subprocess,sys,time
ROOT=pathlib.Path.cwd();sys.path.insert(0,str(ROOT))
from individual.xiayuqi.july_weak_fusion_v1 import runner
R=pathlib.Path(__file__).resolve().parent;OUT=R/'run'
I=ROOT/'outputs/july200-weak-fusion-implementation-20261212'
H=lambda p:hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def write(name,value):
 with (R/name).open('xb') as f:f.write(runner.canonical(value))


def main():
 assert not OUT.exists() and not (R/'RUN-STARTED.json').exists(),'one-use run already consumed'
 assert runner.source_pin()=='304310498b04863eddbf9a42ae987cba25fab225b17a97422f8361491073e01a'
 source=runner.source_pin()
 pins=json.loads((R/'GIT-BLOBS.json').read_bytes())
 for name,pin in pins.items():
  raw=(ROOT/name).read_bytes();assert hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==pin
 bindings=I/'INPUT-BINDINGS.json';review=I/'CACHE-CONSISTENCY.json'
 assert H(bindings)=='02b8311558e7224e4107b4603be6c6b45d5bb00ce62fb3093826581aa997db3f'
 assert H(review)==runner.CACHE_REVIEW
 manifest=json.loads(bindings.read_bytes())
 for name,expected in runner.PINS.items():
  row=manifest['files'][name];p=pathlib.Path(row['path']);assert row['sha256']==expected==H(p) and p.stat().st_size==row['bytes']
 cache=json.loads(pathlib.Path(manifest['files']['cache']['path']).read_bytes())
 truth=json.loads(pathlib.Path(manifest['files']['truth']['path']).read_bytes())
 users=cache['users'];empty=[i for i,u in enumerate(users) if not truth[u]]
 assert len(users)==200 and len(empty)==162
 for values in cache['scores'].values():assert all(values[i]==0 for i in empty)
 write('EMPTY-CACHE-PRECHECK.json',dict(status='PASS',users=200,nonempty=38,empty=162,
   methods=list(cache['scores']),empty_cached_values_checked=162*len(cache['scores']),all_empty_cached_scores_zero=True,
   truth_sha256=manifest['files']['truth']['sha256'],cache_sha256=manifest['files']['cache']['sha256'],new_score_calls=0,new_fusion_calls=0))
 final=ROOT/'outputs/official433-h3-final-20261212/predictions.csv'
 assert H(final)=='847c202a71e7270baa0fd2fb8b30cd78b38cdf73f3c55eb507f49686b2bd6eac'
 protocol=ROOT/'docs/final-july200-weak-fusion-proposal-2026-12-12.json'
 assert H(protocol)==runner.PROTOCOL
 scope=dict(source_sha256=source,protocol_sha256=runner.PROTOCOL,input_inventory_sha256=H(bindings),
            cache_review_sha256=runner.CACHE_REVIEW,output=str(OUT.resolve()))
 prefix='https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/55#issuecomment-'
 permit=dict(schema='july-weak-fusion-one-use-v1',scope=scope,owner_reference=prefix+'7653670755',
             review_reference=prefix+'7653565155',execution_reference=prefix+'7653670755',input_access_reference=prefix+'7653670755')
 write('PERMIT.json',permit);permit_pin=H(R/'PERMIT.json')
 runner.authorize((R/'PERMIT.json').read_bytes(),permit_pin,scope)
 argv=[sys.executable,'-B','-m','individual.xiayuqi.july_weak_fusion_v1.runner','execute',
       '--output',str(OUT),'--permit',str(R/'PERMIT.json'),'--permit-sha256',permit_pin,
       '--source-sha256',source,'--inventory',str(bindings),'--inventory-sha256',H(bindings),
       '--protocol',str(protocol),'--cache-review',str(review)]
 write('RUN-STARTED.json',dict(source_revision='dbe1c51e454ec9de46f613e89b4d412905f2f42f',source_sha256=source,
   source_blobs_sha256=H(R/'GIT-BLOBS.json'),launcher_sha256=H(__file__),permit_sha256=permit_pin,
   argv=argv,owner_execution_reference=permit['execution_reference'],review_reference=permit['review_reference'],
   user_authorization='Yuqi current chat says teammate updated and authorizes the agreed batch scoring',
   runs=1,retries=0,model_calls=0,Official433_scoring_calls=0,empty_truth_cache_prechecked=True))
 started=time.monotonic();done=subprocess.run(argv,capture_output=True)
 with (R/'parent.stdout').open('xb') as f:f.write(done.stdout)
 with (R/'parent.stderr').open('xb') as f:f.write(done.stderr)
 write('PARENT-RECEIPT.json',dict(returncode=done.returncode,elapsed_seconds=time.monotonic()-started,retries=0,
   python=sys.version,source_sha256=runner.source_pin(),final433_sha256=H(final)))
 if done.returncode!=0:
  print(json.dumps({'status':'STOPPED_NO_RETRY','returncode':done.returncode,'stderr':done.stderr.decode(errors='replace')}));return
 print(done.stdout.decode())


if __name__=='__main__':
 try:main()
 except BaseException as exc:
  if not (R/'PREPARATION-FAILURE.json').exists():write('PREPARATION-FAILURE.json',dict(error=type(exc).__name__,retry=False,run_started=(R/'RUN-STARTED.json').exists()))
  raise
