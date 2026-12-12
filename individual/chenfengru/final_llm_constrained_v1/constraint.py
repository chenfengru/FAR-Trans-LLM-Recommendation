"""Finite compact-JSON language for exactly ten different C01–C50 aliases."""
from dataclasses import dataclass, replace
import math
import time

POLICY='compact-distinct-c01-c50-v1'
ALIASES=frozenset(f'C{i:02}' for i in range(1,51))
ALPHABET=frozenset('[]",C0123456789')


@dataclass(frozen=True)
class State:
    phase: str='start'
    prefix: str=''
    used: frozenset=frozenset()
    text: str=''

    def advance(self,fragment):
        if not fragment:
            raise ValueError('zero-progress fragment')
        s=self
        for char in fragment:
            phase,prefix,used=s.phase,s.prefix,s.used
            if phase=='start' and char=='[':phase='quote'
            elif phase=='quote' and char=='"':phase='alias';prefix=''
            elif phase=='alias':
                if char=='"':
                    if prefix not in ALIASES or prefix in used:raise ValueError('invalid/repeated alias')
                    used=used|{prefix};prefix='';phase='close' if len(used)==10 else 'comma'
                else:
                    prefix+=char
                    if not any(a.startswith(prefix) for a in ALIASES-used):raise ValueError('unreachable alias prefix')
            elif phase=='comma' and char==',':phase='quote'
            elif phase=='close' and char==']':phase='done'
            else:raise ValueError('illegal JSON transition')
            s=State(phase,prefix,used,s.text+char)
        return s

    def validate(self):
        expected = State().advance(self.text) if self.text else State()
        if self != expected:
            raise ValueError('invalid constraint state')

    @property
    def remaining_bound(self):
        # Exactly 61 ASCII characters, followed by one EOS. Every content token advances.
        return 61-len(self.text)+1


class Vocabulary:
    def __init__(self,fragments,eos):
        self.fragments=dict(fragments);self.eos=frozenset(eos)
        if not self.eos or self.eos & self.fragments.keys():raise ValueError('invalid EOS vocabulary')
        self.single={}
        for char in ALPHABET:
            matches=[i for i,f in self.fragments.items() if f==char]
            if not matches:raise ValueError('no single-character completion token')
            self.single[char]=min(matches)
        self.by_first={c:[] for c in ALPHABET}
        for token,fragment in self.fragments.items():
            if not fragment or not set(fragment)<=ALPHABET:raise ValueError('unsafe token fragment')
            self.by_first[fragment[0]].append((token,fragment))

    @classmethod
    def from_tokenizer(cls,tokenizer,eos):
        added=set(tokenizer.get_added_vocab().values())
        fragments={}
        for piece,index in tokenizer.get_vocab().items():
            if index not in added and piece and set(piece)<=ALPHABET:
                # Restrict to identity-decoding ASCII tokens; no byte fallback/space loops.
                if tokenizer.decode([index],skip_special_tokens=False)==piece:
                    fragments[index]=piece
        return cls(fragments,eos)

    def allowed(self,state):
        if state.phase=='done':return {token:state for token in self.eos}
        next_chars=[]
        for c in ALPHABET:
            try:state.advance(c);next_chars.append(c)
            except ValueError:pass
        allowed={}
        for c in next_chars:
            for token,fragment in self.by_first[c]:
                try:allowed[token]=state.advance(fragment)
                except ValueError:pass
        if not allowed:raise ValueError('empty reachable token mask')
        return allowed


class Processor:
    """One instance per attempt. State follows callback tokens, never stream yields."""
    def __init__(self,vocabulary,budget=256,*,prompt_tail):
        if budget<62:raise ValueError('budget cannot guarantee compact completion plus EOS')
        self.vocab=vocabulary;self.budget=budget;self.state=State()
        self.prompt_tail=tuple(prompt_tail)
        if not self.prompt_tail:raise ValueError("missing expected prompt tail")
        self.history=None;self.boundary=None;self.generated=0;self.terminal=False
        self.last_allowed=None;self.calls=0;self.seconds=0.;self.forced_steps=0;self.interventions=0

    def observe(self,tokens):
        tokens=tuple(int(x) for x in tokens)
        if self.history is None:
            if tokens!=self.prompt_tail:raise ValueError('unexpected prefill tail')
            self.boundary=len(tokens);self.history=tokens
            return
        if tokens[:len(self.history)]!=self.history or len(tokens)<len(self.history):
            raise ValueError('processor history rewound or changed')
        if len(tokens)-len(self.history)>1:raise ValueError('unexpected skipped callback')
        for token in tokens[len(self.history):]:
            if self.last_allowed is None or token not in self.last_allowed:raise ValueError('sample outside previous mask')
            if token in self.vocab.eos:
                if self.state.phase!='done':raise ValueError('early EOS')
                self.terminal=True  # Absorbing EOS supports MLX lookahead.
            else:
                if self.terminal:raise ValueError('content after EOS')
                self.state=self.state.advance(self.vocab.fragments[token]);self.generated+=1
        self.history=tokens

    def legal(self,tokens):
        self.state.validate()
        self.observe(tokens)
        if not self.terminal and self.generated+self.state.remaining_bound>self.budget:
            raise ValueError('insufficient remaining token budget')
        self.last_allowed=self.vocab.allowed(self.state)
        return sorted(self.last_allowed)

    def mask_list(self,tokens,logits):
        """Pure fake-worker counterpart, sharing state and legal-token calculation."""
        allowed=self.legal(tokens)
        if any(t>=len(logits) or not math.isfinite(logits[t]) for t in allowed):
            raise ValueError('non-finite or absent legal logits')
        return [v if i in self.last_allowed else -math.inf for i,v in enumerate(logits)]

    def __call__(self,tokens,logits):
        import mlx.core as mx
        began=time.perf_counter()
        allowed=self.legal(tokens.tolist())
        if logits.ndim!=2 or logits.shape[0]!=1 or max(allowed)>=logits.shape[-1]:
            raise ValueError('unexpected logits shape')
        ids=mx.array(allowed)
        if not bool(mx.all(mx.isfinite(logits[0,ids])).item()):raise ValueError('non-finite legal logits')
        winner=int(mx.argmax(logits[0]).item())
        self.interventions+=winner not in self.last_allowed
        self.forced_steps+=len(allowed)==1
        mask=mx.zeros((logits.shape[-1],),dtype=mx.bool_)
        mask[ids]=True
        result=mx.where(mask[None,:],logits,-float('inf'))
        mx.eval(result)
        self.calls+=1;self.seconds+=time.perf_counter()-began
        return result

    def validate_final(self,raw,eos):
        if self.state.phase!='done' or raw!=self.state.text or not eos:
            raise ValueError('raw bytes/constraint completion/EOS disagree')

    def telemetry(self):
        return dict(policy=POLICY,callback_calls=self.calls,processor_seconds=self.seconds,
                    masked_argmax_interventions=self.interventions,forced_steps=self.forced_steps,
                    terminal_eos_is_constraint_enforced=True)
