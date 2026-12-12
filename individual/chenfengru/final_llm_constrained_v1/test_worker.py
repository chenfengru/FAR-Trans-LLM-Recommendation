"""Fake model/MLX integration: real CPU tokenizer, no MLX or weight imports."""
import json
from pathlib import Path
import sys
import tempfile
from types import ModuleType,SimpleNamespace
import unittest
from unittest.mock import Mock,patch
import numpy as np
from . import runner
from . import test_constraint as fixture_tests
from individual.chenfengru.final_llm_v2.paired_stress import token_profiles,suite_pin
from individual.chenfengru.final_llm_v2.diagnosis import OBSERVED_PATTERNS


class WorkerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):fixture_tests.OfflineTokenizerTests.setUpClass();cls.raw=fixture_tests.OfflineTokenizerTests.raw

    def execute(self,broken=False):
        raw=self.raw
        class Tokenizer:
            eos_token_ids={151645};chat_template='invented-template'
            def apply_chat_template(self,messages,**kwargs):
                assert kwargs['enable_thinking'] is False
                return {'input_ids':[888,777]}
            def get_vocab(self):return raw.get_vocab()
            def get_added_vocab(self):return {'<|im_end|>':151645,'<|endoftext|>':151643}
            def decode(self,ids,**kwargs):return raw.decode(ids,**kwargs)
        tok=Tokenizer();suite=runner.schedule();profiles,_=token_profiles(tok,suite,8192)
        mx=ModuleType('mlx.core');mlx=ModuleType('mlx');mlx.core=mx
        for key in ['array','all','isfinite','argmax','zeros','where','bool_']:setattr(mx,key,getattr(np,key))
        mx.eval=lambda *args:None;mx.synchronize=lambda:None
        mx.random=SimpleNamespace(seed=Mock())
        mx.get_active_memory=lambda:100;mx.get_cache_memory=lambda:20;mx.get_peak_memory=lambda:200
        lm=ModuleType('mlx_lm');lm.load=Mock(return_value=(object(),tok))
        cache=ModuleType('mlx_lm.models.cache');cache.make_prompt_cache=Mock(side_effect=lambda m:object())
        sample=ModuleType('mlx_lm.sample_utils');sample.make_sampler=Mock(return_value='greedy')
        calls=[0]
        def stream(model,tokenizer,ids,**kwargs):
            index=calls[0];calls[0]+=1
            _,n,arm,p=suite[index]
            text=json.dumps(OBSERVED_PATTERNS.get(n,list(p.aliases_in_display[:10])),separators=(',',':'))
            planned=raw.encode(text,add_special_tokens=False).ids+[151645]
            history=[ids[-1]];proc=kwargs.get('logits_processors',[None])[0]
            generated=0
            def step():
                # Illegal desired tokens are rejected by the same production callable.
                logits=np.zeros((1,151669));logits[0,planned[min(generated,len(planned)-1)]]=10
                return int(np.argmax(proc(np.array(history),logits)[0])) if proc else planned[generated]
            current=step()
            for i in range(256):
                generated+=1;history.append(current)
                next_token=step() if proc or generated<len(planned) else 151645
                if broken:raise RuntimeError('invented worker failure')
                if current==151645:
                    yield SimpleNamespace(text='',token=current,finish_reason='stop',generation_tokens=generated)
                    return
                fragment=raw.decode([current],skip_special_tokens=False)
                yield SimpleNamespace(text=fragment,token=current,finish_reason=None,generation_tokens=generated)
                current=next_token
            raise AssertionError('budget exhausted in fake worker')
        lm.stream_generate=Mock(side_effect=stream)
        mods={'mlx':mlx,'mlx.core':mx,'mlx_lm':lm,'mlx_lm.models.cache':cache,'mlx_lm.sample_utils':sample}
        with tempfile.TemporaryDirectory() as output:
            args=SimpleNamespace(output=Path(output),model='/invented-model',expected_suite=suite_pin(suite),
                                 expected_tokens=runner.stress._suite_digest(profiles))
            with patch.dict(sys.modules,mods),patch.object(runner,'snapshot',return_value=Path('/invented-model')):
                code=runner.worker(args)
            saved=json.loads((Path(output)/'worker.json').read_text())
        return code,saved,lm,profiles

    def test_complete_fake_worker_uses_hook_and_exact_settings(self):
        code,w,lm,profiles=self.execute()
        self.assertEqual(code,0,w.get('error'))
        summary=runner.validate(w,profiles);self.assertEqual(summary['counts']['constrained'],8)
        self.assertEqual(lm.load.call_count,1);self.assertEqual(lm.stream_generate.call_count,16)
        processors=[]
        for call,(_,_,arm,_) in zip(lm.stream_generate.call_args_list,runner.schedule()):
            kw=call.kwargs
            self.assertEqual(kw['max_tokens'],256);self.assertEqual(kw['sampler'],'greedy')
            self.assertIsNone(kw['kv_bits']);self.assertIsNone(kw['max_kv_size']);self.assertEqual(kw['prefill_step_size'],2048)
            if arm=='constrained':processors.extend(kw['logits_processors'])
            else:self.assertNotIn('logits_processors',kw)
        self.assertEqual(len({id(p) for p in processors}),8)
        self.assertTrue(all(p.state.phase=='done' for p in processors))
        self.assertTrue(all(p.forced_steps>=1 and p.calls>0 for p in processors))

    def test_worker_failure_stops_and_persists_without_fallback(self):
        code,w,lm,_=self.execute(True)
        self.assertEqual(code,1);self.assertEqual(w['status'],'error')
        self.assertEqual(lm.stream_generate.call_count,1);self.assertEqual(len(w['attempts']),1)
        self.assertFalse(w['attempts'][0]['accepted']);self.assertFalse(w['fallback_used'])

    def test_actual_callable_masks_without_modifying_input_or_legal_logits(self):
        from .constraint import Processor
        vocab=fixture_tests.OfflineTokenizerTests.vocab;p=Processor(vocab,prompt_tail=[777])
        mx=ModuleType('mlx.core');mlx=ModuleType('mlx');mlx.core=mx
        for key in ['array','all','isfinite','argmax','zeros','where','bool_']:setattr(mx,key,getattr(np,key))
        mx.eval=lambda *args:None
        logits=np.arange(151669,dtype=float)[None,:];original=logits.copy()
        with patch.dict(sys.modules,{'mlx':mlx,'mlx.core':mx}):
            masked=p(np.array([777]),logits)
            self.assertTrue(np.array_equal(logits,original))
            for token in p.last_allowed:self.assertEqual(masked[0,token],original[0,token])
            self.assertTrue(all(np.isneginf(masked[0,i]) for i in range(151669) if i not in p.last_allowed))
            logits[0,next(iter(p.last_allowed))]=np.inf
            with self.assertRaises(ValueError):p(np.array([777]),logits)
