"""Independent delivered-native consistency audit; never loads a model or truth."""
import ast,collections,datetime,hashlib,json,math,pathlib,statistics,sys,types
R=pathlib.Path(__file__).resolve().parent;E=R/'extracted'
S=R.parent/'official433-review-delivery-20261211/source';sys.path.insert(0,str(S))
sha=lambda b:hashlib.sha256(b).hexdigest()
checks=[]
def check(ok,label):
 if not ok:raise AssertionError(label)
 checks.append(label)
raw=lambda n:(E/n).read_bytes()
obj=lambda n:json.loads(raw(n))
check(sha((R/'full.zip').read_bytes())=='1b0b24e13f45e58ec862bdfcb05615125b06fcce6d58481e8bf9bf71ba3f8160','external archive pin')
invpin='9f05d2852b31ac37c69175c3ef81f27770cc2fc638ad9f155e4260e745f58a17'
check(sha(raw('INVENTORY.json'))==invpin,'external full inventory pin')
inventory=obj('INVENTORY.json')
check(len(inventory)==616 and {f.relative_to(E).as_posix() for f in E.rglob('*') if f.is_file()}==set(inventory)|{'INVENTORY.json'},'exact617 member coverage')
for name,pin in inventory.items():
 value=raw(name);check(dict(bytes=len(value),sha256=sha(value))==pin,'inventory '+name)
for name,pin in json.loads((S.parent/'SOURCE-GIT-BLOBS.json').read_bytes()).items():
 value=(S/name).read_bytes();check(hashlib.sha1(b'blob '+str(len(value)).encode()+b'\0'+value).hexdigest()==pin,'source Git blob '+name)
from individual.chenfengru.final_official433_production_v1 import intake
from individual.chenfengru.final_llm_v1 import prompt_contract as p
from individual.chenfengru.final_llm_constrained_v1.constraint import State
from individual.chenfengru.final_native_v1 import native
from individual.chenfengru.final_native_v2.native import _validate_journal
base=S/'individual/chenfengru/final_official433_production_v1'
source=p.digest(dict(base='c72cfa2c8a6a2ece65398e3d7b853ba09330974c',files={f.name:sha(f.read_bytes()) for f in base.glob('*.py')}))
cfg=json.loads(native.CONFIG_BYTES)
strategy=dict(schema='official433-configuration-v1',method='lgbm_qwen3_constrained_h3',arm='constrained',cutoff='2021-09-01',constraint_policy=cfg['constraint_policy'],worker_ends=list(range(20,421,20))+[433],worker_seconds=600,total_seconds=6000,runtime_sha256=native.CONFIG_SHA256,method_source_sha256=cfg['method_source_sha256'])
pre=R.parent/'official433-preflight-acceptance-20261211'
check(sha((pre/'ACCEPTANCE.json').read_bytes())=='b5cfd64b31bd993638ea30a6db58c8e524896e9b26a50d262a4f04da7b63eb14','actual independent preflight acceptance')
accepted=json.loads((pre/'ACCEPTANCE.json').read_bytes())
check(source==accepted['source_sha256'] and native.CONFIG_SHA256==accepted['config_sha256'] and p.digest(strategy)==accepted['strategy_sha256'],'source/config/strategy accepted chain')
prompts=intake.load(pathlib.Path('outputs/official433-input-handoff-20261211')/intake.ARCHIVE)
prep=types.SimpleNamespace(CONFIG=cfg,CONFIG_SHA256=native.CONFIG_SHA256,STRATEGY=strategy,WORKER_SECONDS=600,TOTAL_SECONDS=6000)
env=dict(require=native.require,keys=native.keys,digest=p.digest,valid_sha=p.valid_sha,sha=sha,strict_json=native.strict_json,read=lambda f:f.read_bytes(),CONFIG=cfg,CONFIG_SHA256=native.CONFIG_SHA256,STRATEGY=strategy,source_digest=lambda:source,prep=prep,intake=intake,math=math,datetime=datetime.datetime,State=State,ACTUAL='actual_mlx_native',TOKEN_SEMANTICS='n+1_including_terminal_eos',SCHEMA='official433-native-v1',_validate_journal=_validate_journal,decode_alias_top10=p.decode_alias_top10,Driver=types.SimpleNamespace(backend='official433-constrained-v1'))
def pure(file,names):
 nodes=[n for n in ast.parse(file.read_bytes()).body if isinstance(n,ast.FunctionDef) and n.name in names]
 check({n.name for n in nodes}==names,'selected exact pure functions '+file.name)
 exec(compile(ast.Module(body=nodes,type_ignores=[]),str(file),'exec'),env)
pure(base/'preparation.py',{'plan','check_profiles','envelope'})
_,slots=env['plan'](prompts)
check(raw('PLAN.json')==(pre/'extracted/PLAN.json').read_bytes() and obj('PLAN.json')==slots and p.digest(slots)==accepted['plan_sha256'],'all433 exact source/input route plan')
check(raw('PROFILES.json')==(pre/'extracted/PROFILES.json').read_bytes() and sha(raw('PROFILES.json'))==accepted['profiles_sha256'],'exact accepted433 profile bytes')
envelope=obj('PROFILES.json');profiles=envelope['profiles']
check(envelope==env['envelope'](slots,profiles),'preflight envelope unchanged');env['check_profiles'](slots,profiles)
pure(base/'execution.py',{'nonnegative_number','batch_indices','validate_routes','validate_constraint','validate_telemetry','attest_worker','attest_response','attest_process','account_worker','_terminal','permit','scope_of','rankings'})
run=obj('RUN.json');runpin=sha(raw('RUN.json'));permitpin=sha(raw('PERMIT.json'))
check(runpin=='6a65924f00e01d4b62fa0df7b1203e93ad46c2010ae0fbe0785d0c3bcd32887d' and p.digest(run)==runpin,'external canonical RUN pin')
check(permitpin=='54fef4d16ff5afd8c5da356c4e4f0d68f5a40653b2682dc39e1d84c09ab53c5e' and run['permit_sha256']==permitpin,'external one-use permit pin')
check(set(run)==set('run_directory source_sha256 input_sha256 plan_sha256 config_sha256 profiles_sha256 strategy archive permit_sha256 backend_kind worker_ends maximum_calls'.split()),'exact RUN schema')
check(run['source_sha256']==source and run['input_sha256']==intake.PINS['archive'] and run['config_sha256']==native.CONFIG_SHA256 and run['plan_sha256']==p.digest(slots) and run['profiles_sha256']==accepted['profiles_sha256'] and run['strategy']==strategy and run['worker_ends']==strategy['worker_ends'] and run['maximum_calls']==433 and run['backend_kind']=='actual_mlx_native','complete run scope chain')
check(pathlib.PurePosixPath(run['run_directory']).is_absolute() and pathlib.PurePosixPath(run['archive']).name==intake.ARCHIVE,'canonical owner run/archive path scope')
env['permit'](raw('PERMIT.json'),permitpin,env['scope_of'](run))
permit=obj('PERMIT.json')
owner='https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/54#issuecomment-7632017836'
review='https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/54#issuecomment-7632295391'
check(permit['owner_reference']==owner and permit['review_reference']==review+' — acceptance SHA256 '+sha((pre/'ACCEPTANCE.json').read_bytes()) and permit['input_access_reference']==owner+' — Owner confirms applicable Official433 data access.','actual conditional owner/access and independent acceptance reference plus exact receipt hash')
state=obj('ledger.json');checked=env['_terminal'](state,slots,profiles,433,'full')
check(checked['execution_outcome']=='completed' and checked['started_attempts']==433 and checked['not_started_attempts']==0 and checked['first_failure_event'] is None,'completed433 native journal')
expected=[];budget=dict(worker_seconds=0.0,worker_count=0);telemetry=[];generation=[]
check({f.name for f in (E/'workers').iterdir()}=={f'batch-{i:03d}' for i in range(22)},'exact22 worker directories')
for w in range(22):
 wid=f'batch-{w:03d}';d=E/'workers'/wid;prefix='workers/'+wid+'/'
 indices=[i for i,s in enumerate(slots) if s['worker_id']==wid]
 expected.append(dict(sequence=len(expected),kind='worker_start',worker_id=wid,attempt_id=None))
 for i in indices:
  for kind in ('attempt_start','attempt_end'):expected.append(dict(sequence=len(expected),kind=kind,worker_id=wid,attempt_id=slots[i]['attempt_id']))
 expected.append(dict(sequence=len(expected),kind='worker_end',worker_id=wid,attempt_id=None))
 check(state['workers'][wid]==dict(status='completed',termination_confirmed=True,exitcode=0),'completed worker '+wid)
 process=env['attest_process'](d,wid,run,runpin,0,completed=True)
 check(process['timed_out'] is False and process['reason'] is None and type(process['known_pid']) is int,'actual process wait success '+wid)
 env['account_worker'](budget,process)
 check(budget['worker_seconds']<=6000,'cumulative budget '+wid)
 env['attest_worker'](d,source,slots,profiles,state['attempts'],wid,'actual_mlx_native')
 response=obj(prefix+'response.json');env['attest_response'](response,'actual_mlx_native')
 names={'request.json','response.json','CLAIM.json','supervision.json','stdout','stderr','binding.json','runtime.json'}|{f'metrics-{slots[i]["attempt_id"]}.json' for i in indices}
 check({f.name for f in d.iterdir()}==names,'complete worker/native metrics allowlist '+wid)
 check(raw(prefix+'stderr')==b'' and sum(state['attempts'][i]['elapsed_seconds'] for i in indices)+response['load_and_binding_seconds']<=process['worker_seconds'],'stderr and generation/load/supervision time '+wid)
 for i in indices:
  a=state['attempts'][i];prepared=prompts[i]
  check(a['status']=='completed' and a['eos'] is True and a['last_token_id']==151645 and a['finish_reason']=='stop' and a['failure'] is None,'strict native completion '+slots[i]['attempt_id'])
  check(math.isfinite(a['elapsed_seconds']) and a['elapsed_seconds']>=0,'finite generation duration '+slots[i]['attempt_id'])
  aliases=json.loads(a['raw']);inverse=dict(prepared.alias_to_asset)
  check(type(aliases) is list and len(aliases)==len(set(aliases))==10 and all(type(v) is str for v in aliases) and set(aliases)<=set(inverse),'independent whole-output aliases '+slots[i]['attempt_id'])
  check(list(p.decode_alias_top10(a['raw'],prepared))==[inverse[v] for v in aliases],'independent one-time original-ID projection '+slots[i]['attempt_id'])
  metric=obj(prefix+f'metrics-{a["attempt_id"]}.json');t=metric['telemetry']['constraint'];telemetry.append(t);generation.append(a['elapsed_seconds'])
  check(State().advance(a['raw']).phase=='done' and metric['constraint_state']['final_text']==a['raw'] and t['callback_calls']==a['output_tokens']+1,'actual finite-state/raw/EOS/callback evidence '+slots[i]['attempt_id'])
check(state['events']==expected and len(expected)==910,'independently rebuilt910 serial events')
check(obj('BUDGET.json')==budget and budget['worker_count']==22,'exact budget reconstruction')
check(sha(raw('rankings.json'))=='a3f2b3f72794e0437066d07290d2654a14948cf9442e6958fd74d4d32903131b','external frozen rankings hash')
rankings=obj('rankings.json')
check(rankings==env['rankings'](state,prompts) and len(rankings)==433 and [r['user_id'] for r in rankings]==[p.user_id for p in prompts],'all433 original-asset saved ranking projections')
stats=dict(completed=433,accepted=433,native_eos=433,unserved=0,operational_failures=0,input_tokens=sum(a['input_tokens'] for a in state['attempts']),output_tokens=sum(a['output_tokens'] for a in state['attempts']),callback_calls=sum(t['callback_calls'] for t in telemetry),forced_steps=sum(t['forced_steps'] for t in telemetry),masked_argmax_interventions=sum(t['masked_argmax_interventions'] for t in telemetry),worker_seconds=budget['worker_seconds'],generation_seconds=sum(generation),mean_generation_seconds=statistics.mean(generation),median_generation_seconds=statistics.median(generation),max_generation_seconds=max(generation),mean_processor_seconds=statistics.mean(t['processor_seconds'] for t in telemetry))
check((stats['input_tokens'],stats['output_tokens'],stats['callback_calls'],stats['forced_steps'],stats['masked_argmax_interventions'])==(1169628,18379,18812,5208,359),'owner token/constraint aggregates')
check(abs(stats['worker_seconds']-2123.837031750707)<1e-9 and abs(stats['generation_seconds']-2071.078574164305)<1e-9 and abs(stats['mean_generation_seconds']-4.783091395298626)<1e-12 and abs(stats['mean_processor_seconds']-.5948083001650294)<1e-12,'owner timing aggregates')
result=dict(schema='independent-official433-full-native-acceptance-v1',decision='accept_full_recorded_native_evidence',source_revision='a2f7af3008d7e6794b1a28ba72deb9af91731e5d',source_sha256=source,archive_sha256=sha((R/'full.zip').read_bytes()),full_inventory_sha256=invpin,rankings_sha256=sha(raw('rankings.json')),run_manifest_sha256=runpin,permit_sha256=permitpin,preflight_acceptance_sha256=sha((pre/'ACCEPTANCE.json').read_bytes()),plan_sha256=p.digest(slots),profiles_sha256=accepted['profiles_sha256'],config_sha256=native.CONFIG_SHA256,strategy_sha256=p.digest(strategy),journal=checked,stats=stats,checks_passed=len(checks),timing='600s supervised wait excludes cleanup;6000s cumulative includes full elapsed cleanup',tokenizer_independently_run=False,models_run=False,truth_read=False,scoring_calls=0,scope='delivered recorded actual-native consistency, not independent historical execution or installed-runtime/weight attestation')
for name,value in [('ACCEPTANCE.json',result),('CHECKS.json',checks)]:
 with (R/name).open('xb') as f:f.write(p.canonical(value))
print(json.dumps(dict(result,receipt_sha256=sha((R/'ACCEPTANCE.json').read_bytes())),indent=2))
