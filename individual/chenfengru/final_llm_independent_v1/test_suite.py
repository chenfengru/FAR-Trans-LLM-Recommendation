import collections
from pathlib import Path
import json
import unittest
from . import suite,runner
from individual.chenfengru.final_llm_constrained_v1.constraint import State
from individual.chenfengru.final_llm_v1 import prompt_contract as v1


class SuiteTests(unittest.TestCase):
    def test_frozen_hashes_and_factorial(self):
        manifest=suite.verify_manifest();self.assertEqual(manifest['case_count'],32)
        cells=collections.Counter((m['distinct_purchased'],m['total_events']) for m in manifest['cases'])
        self.assertEqual(len(cells),16);self.assertEqual(set(cells.values()),{2})
        self.assertEqual(manifest,suite.manifest())

    def test_history_visible_counts_features_and_dates(self):
        for m,p in suite.cases():
            user=json.loads(p.user_message);rows=user['candidate_rows'];visible=user['recent_candidate_buy_events_oldest_to_newest']
            purchased={r['alias'] for r in rows if r['historical_buy_count']>0}
            self.assertEqual(len(purchased),m['distinct_purchased'])
            self.assertEqual(sum(r['historical_buy_count'] for r in rows),m['total_events'])
            self.assertEqual(len({r['alias'] for r in visible}),m['visible_distinct'])
            self.assertEqual(len(visible),20)
            self.assertTrue(all(e['timestamp']<'2021-05-01' for e in visible))
            self.assertEqual(p.system_message,v1.SYSTEM_MESSAGE)
            if m['total_events']==20:self.assertEqual(m['visible_distinct'],m['distinct_purchased'])
            else:self.assertEqual(m['visible_distinct'],m['distinct_purchased'] if m['replicate']==0 else m['distinct_purchased']//2)

    def test_new_ids_features_and_independent_permutations(self):
        cases=suite.cases()
        for key in ['case_id','record_sha256','sequence_sha256','features_sha256','alias_sha256','display_sha256']:
            self.assertEqual(len({m[key] for m,p in cases}),32)
        self.assertTrue(all(m['case_id'].startswith('INVENTED-INDEPENDENT-') for m,p in cases))
        self.assertGreater(len({tuple(p.aliases_in_display) for m,p in cases}),24)

    def test_sixty_four_pairs_and_same_messages(self):
        entries=suite.schedule();self.assertEqual(len(entries),64)
        for i in range(32):
            a,b=entries[2*i:2*i+2]
            self.assertEqual(a[0],i);self.assertEqual(b[0],i)
            self.assertEqual(a[3],b[3]);self.assertEqual({a[2],b[2]},{'free','constrained'})

    def test_fake_saved_evidence_and_free_failures_retained(self):
        profiles=[];attempts=[]
        for i,n,arm,p in suite.schedule():
            aliases=list(p.aliases_in_display[:10])
            if arm=='free':aliases=aliases[:8]+aliases[:2]
            raw=json.dumps(aliases,separators=(',',':'))
            metrics=runner.describe(raw,p)
            attempts.append(dict(case_index=i,events=n,arm=arm,raw=raw,**metrics,
                status='completed',accepted=arm=='constrained',fallback_used=False,native_eos=True,
                eos_completion='constraint_enforced' if arm=='constrained' else 'free_form_observed',
                finish_reason='stop',generation_seconds=4.0))
        evidence=dict(status='completed',token_profiles=profiles,attempts=attempts,policy=runner.POLICY,
            model_revision=runner.stress.PINNED_REVISION,model_config_sha256=runner.stress.EXPECTED_CONFIG_SHA256)
        result=runner.validate(evidence,profiles)
        self.assertEqual(result['counts'],{'free':0,'constrained':32});self.assertTrue(result['runtime_gate'])
        evidence['attempts'][0]['case_index']=999
        with self.assertRaises(ValueError):runner.validate(evidence,profiles)

    def test_worker_and_policy_preserved(self):
        import inspect
        from individual.chenfengru.final_llm_constrained_v1 import runner as original
        self.assertEqual(inspect.getsource(runner.worker),inspect.getsource(original.worker))
        self.assertIs(runner.Processor,original.Processor)
        self.assertEqual(runner.POLICY,original.POLICY)
        self.assertEqual(runner.TOKENIZER_SHA,original.TOKENIZER_SHA)

    def test_actual_tokenizer_all_cases_fit_and_same_paired_tokens(self):
        from transformers import AutoTokenizer
        p=runner.snapshot(runner.stress.DEFAULT_MODEL)
        tokenizer=AutoTokenizer.from_pretrained(str(p),local_files_only=True,trust_remote_code=False)
        profiles,_=runner.token_profiles(tokenizer,suite.schedule(),8192)
        self.assertEqual(len(profiles),64)
        for i in range(0,64,2):
            self.assertEqual(profiles[i]['rendered_token_ids_sha256'],profiles[i+1]['rendered_token_ids_sha256'])
            self.assertLessEqual(profiles[i]['input_tokens'],8192)

    def test_sixty_four_fake_worker_attempts(self):
        from unittest.mock import patch
        from individual.chenfengru.final_llm_constrained_v1 import test_worker as harness
        with patch.object(harness,'runner',runner):
            code,evidence,model,profiles=harness.WorkerTests().execute()
        self.assertEqual(code,0,evidence.get('error'))
        self.assertEqual(model.stream_generate.call_count,64)
        self.assertEqual(len(evidence['attempts']),64)
        summary=runner.validate(evidence,profiles)
        self.assertEqual(summary['counts']['constrained'],32)
