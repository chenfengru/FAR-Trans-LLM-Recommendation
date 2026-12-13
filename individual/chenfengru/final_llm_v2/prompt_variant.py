"""Change only system wording AFTER V1 creates mappings and presentation."""
from dataclasses import fields, replace
import hashlib
from pathlib import Path
from individual.chenfengru.final_llm_v1 import prompt_contract as v1
from individual.chenfengru.final_llm_v1 import synthetic_stress as stress

VARIANT = 'chen-history-aware-system-v2-synthetic-experimental'
CLARIFICATION = (
    'Previously purchased assets remain eligible for recommendation. '
    'Both previously purchased and unpurchased supplied candidates are eligible. '
    'Historical repurchase eligibility does not allow duplicates in this recommendation list: '
    'each asset may appear at most once in the current list. '
    'If fewer than ten distinct candidates have historical purchases, complete the ranking '
    'with distinct eligible candidates from the remaining pool, including unpurchased candidates. '
    'Return exactly ten different supplied aliases, each appearing once, as only the JSON array.'
)
SYSTEM_MESSAGE = v1.SYSTEM_MESSAGE.replace('Past purchases may be recommended again.', CLARIFICATION)
SYSTEM_SHA256 = hashlib.sha256(SYSTEM_MESSAGE.encode()).hexdigest()
V1_SOURCE_COMMIT = 'f682ccf155748a90b83cc9be3624adb20a5bb108'

V1_SOURCE_PINS = {'individual/chenfengru/final_llm_v1/__init__.py': 'dc987e5f4122a6d7e15928c9197a84bf761a30c6151c9954fcdca4d0e312081c', 'individual/chenfengru/final_llm_v1/preflight.py': 'af71a23125944bc755990cc29c7cc2e2f8ca2788629b584199007ed9d0eae380', 'individual/chenfengru/final_llm_v1/prompt_contract.py': '625950307dcdc6321d980925b4ed892402666da704529c2f932f939f4fc0df99', 'individual/chenfengru/final_llm_v1/synthetic_stress.py': '4906dce649f2fccb8835e8a26232a95466bb9655eed2a049df788fdd1f14bfa0', 'individual/chenfengru/final_llm_v1/test_preflight.py': '3236a30cdbfff67424515c7d7e1494f8735186903044bbc7090caaf572da2d53', 'individual/chenfengru/final_llm_v1/test_prompt_contract.py': 'c5642ff0b41253a64826edaae7f9bdcff9d8166fa606248648b117ed14e715f6', 'individual/chenfengru/final_llm_v1/test_synthetic_stress.py': '82831f4d0458ef65ccbdb7c2e010fa08ea2e31020dfc18276d527dde37f0e14a', 'hw2/inference/output_validation.py': '908afceba0b419ee8c090bf405194ced50243fe28158eda9ad2caaf6848d6510'}


def verify_v1_source():
    root = Path(__file__).resolve().parents[3]
    for name,pin in V1_SOURCE_PINS.items():
        if hashlib.sha256((root/name).read_bytes()).hexdigest() != pin:
            raise ValueError('Frozen V1 source changed: '+name)


def prepare_v2(original):
    if type(original) is not v1.PreparedPrompt or original.system_message != v1.SYSTEM_MESSAGE:
        raise ValueError('Require unchanged V1 PreparedPrompt')
    messages = original.to_messages()
    if v1.digest(messages) != original.prompt_sha256:
        raise ValueError('V1 message hash differs')
    messages[0] = dict(role='system', content=SYSTEM_MESSAGE)
    changed = replace(original, schema=VARIANT, system_message=SYSTEM_MESSAGE,
                      prompt_sha256=v1.digest(messages))
    for field in fields(original):
        if field.name not in {'schema','system_message','prompt_sha256'}:
            if getattr(original,field.name) != getattr(changed,field.name):
                raise ValueError('Non-system content drift')
    if original.to_messages()[1] != changed.to_messages()[1]:
        raise ValueError('User message changed')
    return changed


def pairs():
    verify_v1_source()
    # Do NOT modify v1.SCHEMA: it participates in alias/display hash namespaces.
    return [(events, original, prepare_v2(original)) for events,original in stress.cases()]


def schedule():
    # Same eight cases; balanced order within each pair, one attempt per version.
    result=[]
    for index,(events,left,right) in enumerate(pairs()):
        arms=[('v1',left),('v2',right)]
        if index % 2:
            arms.reverse()
        result.extend((index,events,variant,prompt) for variant,prompt in arms)
    return result
