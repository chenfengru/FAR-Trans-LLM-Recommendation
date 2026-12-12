import json
import math
from pathlib import Path
import random
import unittest
from .constraint import State,Vocabulary,Processor,ALPHABET
from . import runner
from individual.chenfengru.final_llm_v2.diagnosis import OBSERVED_PATTERNS
from individual.chenfengru.final_llm_v1 import prompt_contract,synthetic_stress


def toy_vocab():
    pieces={i:c for i,c in enumerate(sorted(ALPHABET))}
    pieces.update({30:'["C0',31:'","C',32:'"]',33:'01","C01"'})
    return Vocabulary(pieces,{99})


class StateTests(unittest.TestCase):
    def test_exact_language_and_fused_fragments(self):
        text=json.dumps([f'C{i:02}' for i in range(1,11)],separators=(',',':'))
        self.assertEqual(len(text),61)
        state=State().advance(text)
        self.assertEqual(state.phase,'done');self.assertEqual(len(state.used),10)
        for bad in ['[]','["C00"','["C51"','["C01","C01"','[ "C01"',text+' ',text+',']:
            with self.subTest(bad=bad),self.assertRaises(ValueError):State().advance(bad)
        with self.assertRaises(ValueError):State().advance('')
        with self.assertRaises(ValueError):State().advance('["C01"]')

    def test_all_observed_patterns_rejected(self):
        patterns=dict(OBSERVED_PATTERNS)
        patterns['v2-19']=['C34','C22','C46','C33','C05','C49','C29','C07','C34','C22']
        patterns['v2-60']=['C17','C04','C32','C34','C11','C49','C37','C40','C17','C32']
        for name,value in patterns.items():
            with self.subTest(name=name),self.assertRaises(ValueError):State().advance(json.dumps(value,separators=(',',':')))

    def test_prefix_collisions_and_cross_boundary_duplicates(self):
        state=State().advance('["C01","C0')
        with self.assertRaises(ValueError):state.advance('1"')
        self.assertEqual(state.advance('2"').used,frozenset({'C01','C02'}))
        with self.assertRaises(ValueError):State().advance('["C010"')
        with self.assertRaises(ValueError):State().advance('["C01","C01"')

    def test_callback_boundary_repeat_rewind_and_skip(self):
        p=Processor(toy_vocab(),prompt_tail=[777]);allowed=p.legal([777])
        self.assertEqual(allowed,p.legal([777]))
        token=p.vocab.single['['];p.legal([777,token])
        self.assertEqual(p.state.text,'[')
        for tokens in [[888],[777],[777,token,1,2]]:
            with self.assertRaises(ValueError):p.legal(tokens)
        with self.assertRaises(ValueError):Processor(toy_vocab(),prompt_tail=[777]).legal([123])

    def test_lookahead_and_terminal_eos(self):
        vocab=toy_vocab();p=Processor(vocab,prompt_tail=[777]);history=[777];p.legal(history)
        text='['+','.join('"C%02d"'%i for i in range(1,11))+']'
        for char in text:
            history.append(vocab.single[char]);p.legal(history)
        # Callback for EOS runs before the outer consumer receives EOS.
        self.assertEqual(set(p.last_allowed),{99})
        p.legal(history+[99]);p.legal(history+[99])
        self.assertTrue(p.terminal);p.validate_final(text,True)
        with self.assertRaises(ValueError):p.validate_final(text,False)
        with self.assertRaises(ValueError):p.validate_final(text+' ',True)
        p2=Processor(vocab,prompt_tail=[777]);p2.legal([777])
        with self.assertRaises(ValueError):p2.legal([777,99])
        self.assertEqual(p2.state,State())

    def test_mask_preserves_legal_values_and_fails_closed(self):
        p=Processor(toy_vocab(),prompt_tail=[777]);logits=[float(i) for i in range(100)]
        masked=p.mask_list([777],logits)
        for i,v in enumerate(masked):self.assertEqual(v,logits[i] if i in p.last_allowed else -math.inf)
        illegal=next(iter(p.last_allowed));logits[illegal]=float('nan')
        with self.assertRaises(ValueError):p.mask_list([777],logits)
        with self.assertRaises(ValueError):Processor(toy_vocab(),61,prompt_tail=[777])
        p.state=State(phase='broken')
        with self.assertRaises(ValueError):p.legal([777])
        with self.assertRaises(ValueError):Vocabulary({0:''},{99})

    def test_empty_masks_fail_closed(self):
        vocab=toy_vocab();vocab.by_first['[']=[]
        with self.assertRaisesRegex(ValueError,'empty reachable'):
            Processor(vocab,prompt_tail=[777]).legal([777])

    def test_same_v1_messages_and_raw_divergence(self):
        suite=runner.schedule()
        for i,(n,original) in enumerate(synthetic_stress.cases()):
            self.assertEqual(suite[2*i][3],original);self.assertEqual(suite[2*i+1][3],original)
        self.assertEqual(runner.first_divergence('["A","B"]','["A","C"]'),2)
        self.assertIsNone(runner.first_divergence('["A"]','["A"]'))


class OfflineTokenizerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # CPU tokenizer only: never load Transformers, MLX or model weights.
        from tokenizers import Tokenizer
        path=Path(synthetic_stress.DEFAULT_MODEL).expanduser()/'tokenizer.json'
        if not path.is_file():raise RuntimeError('Pinned local tokenizer required for offline verification')
        import hashlib
        if hashlib.sha256(path.read_bytes()).hexdigest()!=runner.TOKENIZER_SHA:raise ValueError('tokenizer pin differs')
        data=json.loads(path.read_bytes());raw=Tokenizer.from_file(str(path))
        class Adapter:
            def get_vocab(self):return raw.get_vocab()
            def get_added_vocab(self):return {x['content']:x['id'] for x in data['added_tokens']}
            def decode(self,ids,**kw):return raw.decode(ids,**kw)
        cls.raw=raw;cls.vocab=Vocabulary.from_tokenizer(Adapter(),runner.EOS)

    def test_actual_encoded_paths_and_every_alias_completion(self):
        rng=random.Random(713)
        for i in range(100):
            aliases=rng.sample([f'C{x:02}' for x in range(1,51)],10)
            text=json.dumps(aliases,separators=(',',':'));ids=self.raw.encode(text,add_special_tokens=False).ids
            p=Processor(self.vocab,prompt_tail=[777]);history=[777];p.legal(history)
            for token in ids:
                self.assertIn(token,p.last_allowed);history.append(token);p.legal(history)
            p.legal(history+[151645]);p.validate_final(text,True)
            self.assertLessEqual(len(ids)+1,62)
        self.assertEqual(self.raw.encode('C01',add_special_tokens=False).tokens,['C','0','1'])

    def test_fake_worker_adversarial_logits_guaranteed_progress(self):
        # Callback timing reproduces MLX lookahead; all logits favor repeated aliases.
        for case,prepared in synthetic_stress.cases():
            p=Processor(self.vocab,prompt_tail=[777]);history=[777];generated=[]
            for step in range(62):
                allowed=p.legal(history)
                token=max(allowed)  # Arbitrary legal choice: no extra ranking in production.
                generated.append(token);history.append(token)
                if token==151645:
                    p.legal(history)  # EOS lookahead callback before the stream yields EOS.
                    break
            else:self.fail('reachable path exceeded verified budget')
            text=self.raw.decode(generated[:-1],skip_special_tokens=False)
            p.validate_final(text,True)
            self.assertEqual(len(prompt_contract.decode_alias_top10(text,prepared)),10)

    def test_single_character_fallback_proof_and_isolation(self):
        # Cover each possible alias in a reachable first-item state, then completion.
        for i in range(1,51):
            aliases=[f'C{i:02}']+[f'C{x:02}' for x in range(1,51) if x!=i][:9]
            text=json.dumps(aliases,separators=(',',':'));state=State()
            for char in text:
                token=self.vocab.single[char];self.assertIn(token,self.vocab.allowed(state))
                state=state.advance(self.vocab.fragments[token])
            self.assertEqual(state.phase,'done')
        a=Processor(self.vocab,prompt_tail=[1]);b=Processor(self.vocab,prompt_tail=[2])
        a.legal([1]);b.legal([2]);a.legal([1,self.vocab.single['[']])
        self.assertEqual(b.state,State())
