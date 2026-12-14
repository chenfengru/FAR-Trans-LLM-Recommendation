"""Invented-only interface tests; no actual learner/tokenizer/native execution."""
import copy
import csv
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from . import cpu, llm, bundle, materials
from .common import canonical, fresh_directory, read_pinned, read_sealed, seal, sha, strict_json, write_new
from individual.xiayuqi.cpu_track_a.test_input_bridge import source_bytes


class PortableTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.c=json.loads(cpu.CONFIG.read_bytes());self.raw=source_bytes()
        for n,v in self.raw.items():(self.root/n).write_bytes(v)
        self.c['source_sha256']={n:sha(v) for n,v in self.raw.items()}

    def prepared(self):return cpu.prepare(self.c,self.root,'2021-05-01')

    def test_strict_json_rejects_duplicate_and_nonfinite(self):
        for raw in (b'{"a":1,"a":2}',b'{"a":NaN}'):
            with self.assertRaises(ValueError):strict_json(raw)

    def test_input_only_features_pool_and_frozen_source_equivalence(self):
        v=self.prepared();self.assertFalse(v['labels_parsed'])
        from individual.xiayuqi.cpu_track_a import input_bridge as b, cpu_references as refs
        data,_=b.read_sources({n:self.root/n for n in self.raw},cutoff='2021-05-01',expected_sha256=self.c['source_sha256'])
        snap=b.snapshot_inputs(data,cutoff='2021-05-01');cats=refs.categories_asof(refs.read_categories(self.root/'asset_information.csv',cutoff='2021-05-01',expected_sha256=self.c['source_sha256']['asset_information.csv']),'2021-05-01')
        self.assertEqual(v['users'],snap['users'])
        for u,p,rows in zip(v['users'],v['pools'],v['features']):
            self.assertEqual(p['ordered_candidates'],b.recent_pool(snap,u))
            self.assertEqual(rows,cpu.temporal.feature_rows(snap,u,p['ordered_candidates'],cats))

    def test_future_poison_not_projected(self):
        extra={'transactions.csv':[dict(transactionID='POISON',customerID='FUTURE',ISIN='FUTURE',transactionType='INVALID',timestamp='2021-09-01')]}
        raw=source_bytes(extra)
        for n,v in raw.items():(self.root/n).write_bytes(v)
        self.c['source_sha256']={n:sha(v) for n,v in raw.items()}
        self.assertNotIn('FUTURE',canonical(self.prepared()).decode())

    def test_pinned_roster_order_and_missing_users(self):
        v=self.prepared();p=self.root/'users.txt';p.write_bytes(('\n'.join(reversed(v['users']))+'\n').encode())
        self.assertEqual(cpu.prepare(self.c,self.root,'2021-05-01',p,sha(p.read_bytes()))['users'],list(reversed(v['users'])))
        p.write_bytes(b'NO_SUCH_USER\n')
        with self.assertRaises(ValueError):cpu.prepare(self.c,self.root,'2021-05-01',p,sha(p.read_bytes()))

    def test_wrong_source_and_roster_hash_rejected(self):
        self.c['source_sha256']['transactions.csv']='0'*64
        with self.assertRaises(ValueError):self.prepared()
        with self.assertRaises(ValueError):read_pinned(self.root/'missing','0'*64)

    def test_matrix_order_dimension_and_nonfinite(self):
        v=self.prepared()
        for change in ('order','width','nan','coverage'):
            b=copy.deepcopy(v)
            if change=='order':b['feature_names'].reverse()
            if change=='width':b['features'][0][0].pop()
            if change=='nan':b['features'][0][0][0]=float('nan')
            if change=='coverage':b['pools'].pop()
            with self.assertRaises(ValueError):cpu.validate_inputs(b)

    def test_booster_predict_float32_ties_and_no_fit(self):
        import numpy as np
        v=self.prepared()
        class Fake:
            def feature_name(self):return list(cpu.temporal.FEATURES)
            def num_trees(self):return 100
            def predict(self,x,**kw):
                assert x.dtype==np.float32 and kw==dict(num_iteration=100,num_threads=4)
                return np.zeros(len(x))
        out=cpu.predict(v,Fake())
        self.assertEqual([x['ranking'] for x in out],[p['ordered_candidates'] for p in v['pools']])
        with patch.object(Fake,'predict',return_value=np.array([float('nan')])):
            with self.assertRaises(ValueError):cpu.predict(v,Fake())

    def test_training_refuses_official_cutoff_before_engine_or_labels(self):
        v=self.prepared();v['cutoff']='2021-09-01'
        with patch.object(cpu.temporal,'read_truth',side_effect=AssertionError('labels touched')):
            with self.assertRaisesRegex(ValueError,'March'):cpu.train(self.c,[v,v],self.root)

    def test_fake_training_two_windows_only_full50_and_float32(self):
        import numpy as np
        a=self.prepared();b=copy.deepcopy(a);a['cutoff']='2021-03-01'
        observed={}
        class Model:
            def num_trees(self):return 100
        class Learner:
            def __init__(self,**kw):observed['params']=kw;self.booster_=Model()
            def fit(self,x,y,**kw):observed.update(x=x,y=y,fit=kw)
        engine=SimpleNamespace(__version__='4.6.0',LGBMRanker=Learner)
        with patch.object(cpu.temporal,'read_truth',return_value={u:[] for u in a['users']}) as truth:
            cpu.train(self.c,[a,b],self.root,engine=engine)
        self.assertEqual(truth.call_count,2);self.assertEqual(observed['x'].dtype,np.float32)
        self.assertEqual(observed['fit']['group'],[50]*(2*len(a['users'])))
        self.assertEqual(observed['params']['n_estimators'],100)
        self.assertEqual(int(observed['y'].sum()),0)

    def test_seal_exclusive_output_and_tamper(self):
        out=self.root/'out'
        with fresh_directory(out):write_new(out/'a.json',b'{}\n');h=seal(out)
        self.assertEqual(read_sealed(out,h)['a.json'],b'{}\n')
        with self.assertRaises(FileExistsError):
            with fresh_directory(out):pass
        (out/'a.json').write_bytes(b'changed')
        with self.assertRaises(ValueError):read_sealed(out,h)

    def test_failure_is_persisted_and_cannot_be_accepted(self):
        out=self.root/'fail'
        with self.assertRaises(RuntimeError):
            with fresh_directory(out):raise RuntimeError('invented')
        self.assertTrue((out/'FAILURE.json').is_file())
        with self.assertRaises(ValueError):read_sealed(out,'0'*64)

    def test_predict_rejects_stale_bundle_before_model_read(self):
        cfg = self.root/'config.json'
        inputs = self.root/'inputs'
        def config_args():
            cfg.write_bytes(canonical(self.c))
            return ['--config', str(cfg), '--config-sha256', sha(cfg.read_bytes())]
        cpu.main(config_args()+['prepare', '--data-dir', str(self.root),
                 '--cutoff', '2021-05-01', '--output', str(inputs)])
        self.c['source_sha256']['transactions.csv'] = 'a'*64
        with self.assertRaisesRegex(ValueError, 'source bindings'):
            cpu.main(config_args()+['predict', '--inputs', str(inputs), '--input-pin',
                     sha((inputs/'INVENTORY.json').read_bytes()), '--model', str(self.root/'missing'),
                     '--model-sha256', 'b'*64, '--output', str(self.root/'prediction')])

    def test_phase_specific_readiness(self):
        c = self.llm_config()
        self.assertIn('missing model snapshot', llm.readiness(c, 'preflight'))
        self.assertNotIn('missing model snapshot', llm.readiness(c, 'verify'))
        for phase, path, key in [('full', Path(c['permit']), 'permit_sha256'),
                                 ('verify', Path(c['run'])/'INVENTORY.json', 'run_inventory_sha256')]:
            issue = 'missing or mismatched '+key
            self.assertIn(issue, llm.readiness(c, phase))
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(b'{}')
            self.assertIn(issue, llm.readiness(c, phase))
            c[key] = sha(path.read_bytes())
            self.assertNotIn(issue, llm.readiness(c, phase))

    def test_cli_prepare_and_no_training_without_explicit_flag(self):
        p=self.root/'config.json';p.write_bytes(canonical(self.c));h=sha(p.read_bytes());out=self.root/'prepared'
        cpu.main(['--config',str(p),'--config-sha256',h,'prepare','--data-dir',str(self.root),'--cutoff','2021-05-01','--output',str(out)])
        data=cpu.read_inputs(out,sha((out/'INVENTORY.json').read_bytes()));self.assertFalse(data['labels_parsed'])
        with self.assertRaises(ValueError):cpu.main(['--config',str(p),'--config-sha256',h,'train','--inputs',str(out),str(out),'--input-pins',h,h,'--data-dir',str(self.root),'--output',str(self.root/'never-created')])
        self.assertFalse((self.root/'never-created').exists())

    def test_configuration_hash_and_feature_drift(self):
        p=self.root/'cfg.json';p.write_bytes(canonical(self.c))
        with self.assertRaises(ValueError):cpu.configuration(p,'0'*64)
        self.c['features'].reverse();p.write_bytes(canonical(self.c))
        with self.assertRaises(ValueError):cpu.configuration(p,sha(p.read_bytes()))

    def test_synthetic_prepare_predict_bundle_csv_end_to_end(self):
        import numpy as np
        import sys
        from . import run
        p=self.root/'config.json';p.write_bytes(canonical(self.c));cpin=sha(p.read_bytes())
        inp=self.root/'input';cpu.main(['--config',str(p),'--config-sha256',cpin,'prepare','--data-dir',str(self.root),'--cutoff','2021-05-01','--output',str(inp)])
        class Fake:
            def feature_name(self):return list(cpu.temporal.FEATURES)
            def num_trees(self):return 100
            def predict(self,x,**kw):return np.tile(np.arange(50,dtype=float),len(x)//50)
        model=self.root/'booster';model.write_bytes(b'INVENTED-NOT-A-LIGHTGBM-MODEL');pred=self.root/'cpu'
        with patch.dict(sys.modules,{'lightgbm':SimpleNamespace(__version__='4.6.0',Booster=lambda **kw:Fake())}):
            cpu.main(['--config',str(p),'--config-sha256',cpin,'predict','--inputs',str(inp),'--input-pin',sha((inp/'INVENTORY.json').read_bytes()),'--model',str(model),'--model-sha256',sha(model.read_bytes()),'--output',str(pred)])
        saved=cpu.read_inputs(inp,sha((inp/'INVENTORY.json').read_bytes()))
        llms=[dict(user_id=x['user_id'],pool_sha256=sha(canonical(x['ordered_candidates'])),ranking=x['ordered_candidates'][10:20]) for x in saved['pools']]
        llmp=self.root/'llm.json';llmp.write_bytes(canonical(llms));bp=self.root/'bundle.json'
        args=['--cpu',str(pred),'--cpu-inventory-sha256',sha((pred/'INVENTORY.json').read_bytes()),'--llm',str(llmp),'--llm-sha256',sha(llmp.read_bytes()),'--output',str(bp)]
        bundle.main(args);csvp=self.root/'prediction.csv'
        run.main(['assemble','--bundle',str(bp),'--sha256',sha(bp.read_bytes()),'--variant','H3','--output',str(csvp)])
        rows=list(csv.DictReader(io.StringIO(csvp.read_text())))
        self.assertEqual(len(rows),10*len(saved['users']))
        for i,u in enumerate(saved['users']):
            block=rows[i*10:(i+1)*10];self.assertTrue(all(x['user_id']==u for x in block))
            self.assertEqual([x['ISIN'] for x in block[:3]],list(reversed(saved['pools'][i]['ordered_candidates']))[:3])
        llms[0]['ranking']=[llms[0]['ranking'][0]]*10;llmp.write_bytes(canonical(llms))
        args[args.index('--llm-sha256')+1]=sha(llmp.read_bytes());args[-1]=str(self.root/'rejected.json')
        with self.assertRaises(ValueError):bundle.main(args)
        self.assertFalse((self.root/'rejected.json').exists())

    def test_replay_exact_lf_source_materialization_and_tamper(self):
        from .test_run import ReplayTests
        from . import run
        fixture=ReplayTests();fixture.setUp()
        payloads={'users.txt':b'001\n','eligible.json':canonical(fixture.pool),'inputs.json':canonical(dict(records=fixture.p))}
        for n,b in payloads.items():(self.root/n).write_bytes(b)
        inv=canonical({n:dict(bytes=len(b),sha256=sha(b)) for n,b in payloads.items()});(self.root/'INPUT-INVENTORY.json').write_bytes(inv)
        cp=canonical(fixture.c[0]);lp=canonical(fixture.l);(self.root/'rankings.full50.jsonl').write_bytes(cp);(self.root/'rankings.json').write_bytes(lp)
        expected,_=fixture.run_assembly();source=Path(run.fusion.__file__).read_bytes().replace(b'\r\n',b'\n')
        fake=self.root/'fusion.py';fake.write_bytes(source.replace(b'\n',b'\r\n'))
        cfg=dict(users=1,eligible_assets=50,method='test',sha256=dict(cpu_input_inventory=sha(inv),users=sha(payloads['users.txt']),cpu_full50=sha(cp),llm_rankings=sha(lp),fusion_source=sha(source),predictions=sha(expected)))
        with patch.object(run.fusion,'__file__',str(fake)):
            raw,summary=run.replay(self.root,self.root/'rankings.json',cfg)
            self.assertEqual(raw,expected);self.assertTrue(summary['fusion_source_binding']['lf_materialized_in_memory'])
            fake.write_bytes(source+b'\n# semantic/source drift\n')
            with self.assertRaisesRegex(ValueError,'fusion source'):run.replay(self.root,self.root/'rankings.json',cfg)

    def llm_config(self):
        c=json.loads(Path(llm.__file__).with_name('mlx-v1.example.json').read_bytes())
        c.update(python=str(self.root/'python'),source_checkout=str(self.root/'frozen'),
                 model_snapshot=str(self.root/'.cache/huggingface/hub/models--Qwen--Qwen3-4B-MLX-4bit/snapshots'/llm.MODEL_REVISION),
                 archive=str(self.root/'inputs.zip'),profiles=str(self.root/'preflight'),run=str(self.root/'native'),
                 permit=str(self.root/'native-permit.json'),permit_sha256='1'*64,run_inventory_sha256='2'*64)
        return c

    def test_llm_command_configures_path_without_importing_model(self):
        c=self.llm_config();a,env=llm.command(c,'preflight')
        self.assertIn('individual.chenfengru.final_official433_production_v1.preparation',a)
        self.assertEqual(env['HOME'],str(self.root));self.assertEqual(env['HF_HUB_OFFLINE'],'1')
        a,_=llm.command(c,'full');self.assertIn('--permit-sha256',a)

    def test_llm_rejects_unverified_layout_and_historical_permit(self):
        c=self.llm_config();c['model_snapshot']=str(self.root/'arbitrary-model')
        with self.assertRaises(ValueError):llm.command(c,'preflight')
        c=self.llm_config();c['permit_sha256']=llm.HISTORICAL_PERMIT
        with self.assertRaises(ValueError):llm.command(c,'full')

    def test_llm_plan_only_reports_platform_and_missing_materials(self):
        c=self.llm_config();p=self.root/'mlx.json';p.write_bytes(canonical(c))
        with patch.object(llm.platform,'system',return_value='Windows'):
            issues=llm.readiness(c,'full')
            self.assertTrue(any('Apple Silicon' in x for x in issues))
            with patch.object(llm.subprocess,'run',side_effect=AssertionError('launched')):
                llm.main(['--config',str(p),'--config-sha256',sha(p.read_bytes()),'--phase','preflight'])

    def test_llm_execute_cannot_start_without_new_authority(self):
        c=self.llm_config();p=self.root/'mlx.json';p.write_bytes(canonical(c))
        with patch.object(llm.subprocess,'run',side_effect=AssertionError('launched')):
            with self.assertRaises(ValueError):llm.main(['--config',str(p),'--config-sha256',sha(p.read_bytes()),'--phase','full','--execute'])

    def test_dispatch_authority_schema_config_output_binding(self):
        out=self.root/'receipt';p=dict(schema='portable-mlx-dispatch-authorization-v1',operation='full',
            config_sha256='1'*64,interface_sha256=sha(Path(llm.__file__).read_bytes()),
            receipt_directory=str(out.resolve()),owner_reference='owner-current',review_reference='review-current',input_access_reference='access-current')
        raw=canonical(p);llm.authorize(raw,sha(raw),'1'*64,'full',out)
        with self.assertRaises(ValueError):llm.authorize(raw,sha(raw),'2'*64,'full',out)
        with self.assertRaises(ValueError):llm.authorize(raw,sha(raw),'1'*64,'full',self.root/'wrong')

    def test_materials_byte_only_and_no_private_path_in_report(self):
        p=self.root/'checkpoint';p.write_bytes(b'invented-model')
        m=dict(schema='private-reproduction-materials-v1',materials=[dict(name='Booster',path=str(p),sha256=sha(p.read_bytes()),owner='Yuqi',access='proposed instructor only',purpose='CPU replay')])
        r=materials.inventory(m);self.assertNotIn(str(p),canonical(r).decode());self.assertFalse(r['transfer_performed'])
        p.write_bytes(b'tampered')
        with self.assertRaises(ValueError):materials.inventory(m)


if __name__=='__main__':unittest.main()
