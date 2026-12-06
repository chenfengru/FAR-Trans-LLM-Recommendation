"""Invented-only tests. No real tokenizer, MLX model, labels or datasets."""
from dataclasses import fields
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from individual.chenfengru.final_llm_v1 import prompt_contract as v1, synthetic_stress as stress
from . import prompt_variant as variant, paired_stress as runner
from .diagnosis import describe,OBSERVED_PATTERNS,diagnose_receipt


def fake_evidence():
    attempts=[]
    for i,n,v,p in variant.schedule():
        raw=json.dumps(list(p.aliases_in_display[:10]));metrics=describe(raw,p)
        attempts.append(dict(case_index=i,events=n,variant=v,raw_synthetic_output=raw,
            **metrics,finish_reason='stop',native_eos=True,method_accepted=True,fallback_used=False))
    return dict(status='completed',attempts=attempts,synthetic_only=True,fallback_used=False,
                model_revision=stress.PINNED_REVISION,model_config_sha256=stress.EXPECTED_CONFIG_SHA256)


class VariantTests(unittest.TestCase):
    def test_only_system_content_changes_for_all_eight_cases(self):
        self.assertEqual(len(variant.pairs()),8)
        for n,a,b in variant.pairs():
            with self.subTest(events=n):
                self.assertEqual(a.to_messages()[1],b.to_messages()[1])
                self.assertNotEqual(a.system_message,b.system_message)
                self.assertNotEqual(a.prompt_sha256,b.prompt_sha256)
                self.assertEqual(v1.digest(b.to_messages()),b.prompt_sha256)
                for field in fields(a):
                    if field.name not in {'schema','system_message','prompt_sha256'}:
                        self.assertEqual(getattr(a,field.name),getattr(b,field.name))

    def test_namespace_and_mapping_are_original_v1(self):
        self.assertEqual(v1.SCHEMA,'chen-history-aware-prompt-v1-proposed')
        self.assertEqual(v1.ALIAS_SEED,20261207);self.assertEqual(v1.DISPLAY_SEED,20261206)
        for original,(n,a,b) in zip(stress.cases(),variant.pairs()):
            self.assertEqual(original[1],a)
            self.assertEqual(a.alias_assignment_sha256,b.alias_assignment_sha256)
            self.assertEqual(a.display_sha256,b.display_sha256)
            self.assertEqual(len(dict(b.alias_to_asset)),50)
            self.assertEqual(b.original_sequence_length,n)
            self.assertEqual(b.selected_sequence_length,min(n,20))
            self.assertIs(json.loads(b.user_message)['repeat_buys_allowed'],True)

    def test_system_includes_required_clarifications(self):
        for phrase in ['Previously purchased assets remain eligible','unpurchased supplied candidates are eligible',
                       'each asset may appear at most once','fewer than ten distinct candidates',
                       'remaining pool','exactly ten different supplied aliases','only the JSON array']:
            self.assertIn(phrase,variant.SYSTEM_MESSAGE)
        self.assertIn('Past purchases may be recommended again.',v1.SYSTEM_MESSAGE)
        self.assertEqual(variant.SYSTEM_MESSAGE.replace(variant.CLARIFICATION,
            'Past purchases may be recommended again.'),v1.SYSTEM_MESSAGE)

    def test_balanced_pairs_exactly_once_and_original_cases(self):
        schedule=variant.schedule()
        self.assertEqual(len(schedule),16)
        self.assertEqual([n for n,_,_ in variant.pairs()],list(stress.CASE_COUNTS))
        for i in range(8):
            block=schedule[2*i:2*i+2]
            self.assertEqual([x[2] for x in block],['v1','v2'] if i%2==0 else ['v2','v1'])
        self.assertEqual(len({(i,v) for i,_,v,_ in schedule}),16)

    def assert_pattern(self,events):
        n,a,b=next(x for x in variant.pairs() if x[0]==events)
        raw=json.dumps(OBSERVED_PATTERNS[events])
        for prepared in (a,b):
            d=describe(raw,prepared)
            self.assertFalse(d['strict_raw_valid']);self.assertEqual(d['unique_alias_count'],8)
            self.assertEqual(d['duplicate_count'],2)
            self.assertEqual(d['historically_purchased_unique_recommended'],8)
            self.assertEqual(d['historically_purchased_recommendation_slots'],10)
            self.assertEqual(d['unpurchased_unique_recommended'],0)
            self.assertTrue(d['unique_set_equals_purchased_set'])
            self.assertTrue(d['eight_unique_then_first_two_repeated'])
            decoded={dict(prepared.alias_to_asset)[alias] for alias in OBSERVED_PATTERNS[events]}
            self.assertEqual(decoded,{f'INVENTED-ASSET-{i:02}' for i in range(8)})
            with self.assertRaises(ValueError):v1.decode_alias_top10(raw,prepared)
    def test_observed_case20_duplicates(self):self.assert_pattern(20)
    def test_observed_case21_duplicates(self):self.assert_pattern(21)
    def test_observed_case60_duplicates(self):self.assert_pattern(60)

    def test_valid_completion_can_include_unpurchased_candidates(self):
        _,_,p=variant.pairs()[4]
        rows=json.loads(p.user_message)['candidate_rows']
        bought=[r['alias'] for r in rows if r['historical_buy_count']>0]
        unbought=[r['alias'] for r in rows if not r['historical_buy_count']]
        raw=json.dumps(bought+unbought[:2]);d=describe(raw,p)
        self.assertTrue(d['strict_raw_valid']);self.assertEqual(d['duplicate_count'],0)
        self.assertEqual(d['historically_purchased_unique_recommended'],8)
        self.assertEqual(d['unpurchased_unique_recommended'],2)
        self.assertEqual(len(v1.decode_alias_top10(raw,p)),10)

    def test_no_history_control_and_invalid_outputs(self):
        _,_,p=variant.pairs()[0]
        d=describe(json.dumps(list(p.aliases_in_display[:10])),p)
        self.assertEqual(d['historically_purchased_unique_recommended'],0)
        self.assertEqual(d['unpurchased_unique_recommended'],10)
        for raw in ['[','{}','[]','null','[1]','```json\n[]\n```',
                    json.dumps(list(p.aliases_in_display[:9])+['UNKNOWN'])]:
            self.assertFalse(describe(raw,p)['strict_raw_valid'])

    def test_profile_tokenization_uses_same_roles_and_thinking_switch(self):
        class FakeTokenizer:
            chat_template='invented-template'
            def apply_chat_template(self,messages,**kwargs):
                self.messages=messages;self.kwargs=kwargs
                return {'input_ids':[1]*len(messages[0]['content'])}
        t=FakeTokenizer();suite=variant.schedule()
        profiles,tokens=runner.token_profiles(t,suite,8192)
        self.assertEqual(len(profiles),16);self.assertEqual(len(tokens),16)
        self.assertEqual([x['role'] for x in t.messages],['system','user'])
        self.assertIs(t.kwargs['enable_thinking'],False)
        _,a,b=variant.pairs()[0]
        self.assertEqual(a.to_messages()[1],b.to_messages()[1])
        self.assertGreater(profiles[1]['input_tokens'],profiles[0]['input_tokens'])

    def test_saved_evidence_requires_eos_and_strict_validity(self):
        evidence=fake_evidence();counts=runner.validate_evidence(evidence)
        self.assertEqual(counts['v2']['accepted'],8)
        a=evidence['attempts'][0];a['native_eos']=False;a['method_accepted']=False
        self.assertEqual(runner.validate_evidence(evidence)['v1']['accepted'],7)
        a['method_accepted']=True
        with self.assertRaises(ValueError):runner.validate_evidence(evidence)

    def test_reject_incomplete_repaired_or_wrong_identity_evidence(self):
        evidence=fake_evidence();evidence['attempts'].pop()
        with self.assertRaises(ValueError):runner.validate_evidence(evidence)
        evidence=fake_evidence();evidence['attempts'][0]['fallback_used']=True
        with self.assertRaises(ValueError):runner.validate_evidence(evidence)
        evidence=fake_evidence();evidence['attempts'][0]['events']=999
        with self.assertRaises(ValueError):runner.validate_evidence(evidence)
        with self.assertRaisesRegex(ValueError,'hash differs'):diagnose_receipt(b'{}')

    def test_supervisor_timeout_does_not_retry_and_confirms_exit(self):
        class FakeProcess:
            returncode=None
            def wait(self,timeout):
                if self.returncode is None:raise subprocess.TimeoutExpired('fake',timeout)
                return self.returncode
            def poll(self):return self.returncode
            def terminate(self):self.returncode=-15
            def kill(self):self.returncode=-9
        with tempfile.TemporaryDirectory() as d,patch.object(runner.subprocess,'Popen',return_value=FakeProcess()) as spawn:
            result=runner.supervise(['fake'],Path(d),600)
        self.assertEqual(spawn.call_count,1);self.assertEqual(result['status'],'timeout')
        self.assertTrue(result['termination_confirmed']);self.assertEqual(result['termination_actions'],['terminate'])

    def test_supervisor_kill_escalation_and_unconfirmed_stop(self):
        class FakeProcess:
            returncode=None
            def wait(self,timeout):raise subprocess.TimeoutExpired('fake',timeout)
            def poll(self):return None
            def terminate(self):pass
            def kill(self):pass
        with tempfile.TemporaryDirectory() as d,patch.object(runner.subprocess,'Popen',return_value=FakeProcess()) as spawn:
            result=runner.supervise(['fake'],Path(d),600)
        self.assertEqual(spawn.call_count,1);self.assertFalse(result['termination_confirmed'])
        self.assertEqual(result['status'],'termination_unconfirmed')
        self.assertEqual(result['termination_actions'],['terminate','terminate_error: TimeoutExpired','kill','kill_error: TimeoutExpired'])

    def test_worker_profile_and_model_identity(self):
        evidence=fake_evidence()
        with self.assertRaisesRegex(ValueError,'token profiles'):
            runner.validate_evidence(evidence,expected_profiles=[{'fake':True}])
        evidence['model_revision']='wrong'
        with self.assertRaisesRegex(ValueError,'identity differs'):
            runner.validate_evidence(evidence)

    def test_contract_phase_no_model_imports(self):
        with patch.object(stress,'_model_snapshot',side_effect=AssertionError('model touched')):
            summary=runner.contract_summary()
        self.assertFalse(summary['model_loaded']);self.assertEqual(len(summary['cases']),8)



class FakeWorkerTests(unittest.TestCase):
    def modules(self,broken=False):
        from types import ModuleType,SimpleNamespace
        from unittest.mock import Mock
        class Tokenizer:
            eos_token_ids={9};chat_template='invented-template'
            def apply_chat_template(self,messages,**kwargs):
                if kwargs['enable_thinking'] is not False:raise AssertionError('thinking switched')
                return {'input_ids':[1,2,3]}
        tokenizer=Tokenizer();mlx=ModuleType('mlx');mx=ModuleType('mlx.core');mlx.core=mx
        mx.random=SimpleNamespace(seed=Mock());mx.synchronize=Mock()
        mx.get_active_memory=lambda:100;mx.get_cache_memory=lambda:20;mx.get_peak_memory=lambda:200
        lm=ModuleType('mlx_lm');lm.load=Mock(return_value=(object(),tokenizer))
        cache=ModuleType('mlx_lm.models.cache');cache.make_prompt_cache=Mock(side_effect=lambda m:object())
        sample=ModuleType('mlx_lm.sample_utils');sample.make_sampler=Mock(return_value='greedy')
        call=[0]
        def stream(*args,**kwargs):
            index=call[0];call[0]+=1
            prepared=variant.schedule()[index][3]
            yield SimpleNamespace(text=json.dumps(list(prepared.aliases_in_display[:10])),
                                  token=9,finish_reason='stop',generation_tokens=42)
            if broken:raise RuntimeError('invented partial generation exception')
        lm.stream_generate=Mock(side_effect=stream)
        modules={'mlx':mlx,'mlx.core':mx,'mlx_lm':lm,'mlx_lm.models.cache':cache,'mlx_lm.sample_utils':sample}
        return modules,tokenizer,lm,mx,cache

    def execute(self,broken=False):
        from types import SimpleNamespace
        import sys
        modules,tok,lm,mx,cache=self.modules(broken)
        profiles,_=runner.token_profiles(tok,variant.schedule(),8192)
        with tempfile.TemporaryDirectory() as output:
            args=SimpleNamespace(output=output,expected_suite=runner.suite_pin(variant.schedule()),
                 expected_tokens=stress._suite_digest(profiles),model='/invented-model',
                 max_input_tokens=8192,max_output_tokens=256)
            with patch.dict(sys.modules,modules),patch.object(stress,'_model_snapshot',return_value=Path('/invented-model')):
                code=runner.worker(args)
            saved=json.loads((Path(output)/'paired_worker.json').read_text())
        return code,saved,lm,mx,cache,profiles

    def test_exact_generation_contract_and_all_sixteen_attempts(self):
        code,saved,lm,mx,cache,profiles=self.execute()
        self.assertEqual(code,0);self.assertEqual(lm.load.call_count,1)
        self.assertEqual(lm.stream_generate.call_count,16);self.assertEqual(cache.make_prompt_cache.call_count,16)
        self.assertEqual(mx.random.seed.call_count,16)
        for call in lm.stream_generate.call_args_list:
            self.assertEqual(call.kwargs,dict(max_tokens=256,sampler='greedy',
                prompt_cache=call.kwargs['prompt_cache'],kv_bits=None,max_kv_size=None,prefill_step_size=2048))
        self.assertEqual(len({id(c.kwargs['prompt_cache']) for c in lm.stream_generate.call_args_list}),16)
        counts=runner.validate_evidence(saved,profiles)
        self.assertEqual(counts['v2']['accepted'],8)
        self.assertTrue(all(a['memory']['mlx_peak_bytes_since_worker_start']==200 for a in saved['attempts']))

    def test_generation_exception_retains_raw_and_stops_without_retry(self):
        code,saved,lm,_,_,_=self.execute(broken=True)
        self.assertEqual(code,1);self.assertEqual(saved['status'],'error')
        self.assertEqual(lm.stream_generate.call_count,1);self.assertEqual(len(saved['attempts']),1)
        self.assertTrue(saved['attempts'][0]['raw_synthetic_output'])
        self.assertFalse(saved['attempts'][0]['method_accepted']);self.assertFalse(saved['fallback_used'])
        self.assertIn('invented partial generation exception',saved['error'])


if __name__=='__main__':unittest.main()
