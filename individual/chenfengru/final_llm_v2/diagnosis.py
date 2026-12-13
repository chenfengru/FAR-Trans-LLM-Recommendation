"""Describe raw synthetic outputs without repairing or accepting duplicates."""
import json
from individual.chenfengru.final_llm_v1 import prompt_contract as v1
from individual.chenfengru.final_llm_v1 import synthetic_stress as stress

OBSERVED_RECEIPT_SHA256='9f1825169ed228348f8352d8e74457f0ca26b313eed8109daa9d22cedd76f35e'
OBSERVED_PATTERNS={
 20:['C46','C13','C03','C49','C20','C29','C19','C37','C46','C13'],
 21:['C18','C16','C33','C42','C23','C10','C30','C20','C18','C16'],
 60:['C37','C32','C04','C40','C34','C17','C11','C49','C37','C32'],
}


def describe(raw,prepared):
    try:
        v1.decode_alias_top10(raw,prepared)
        strict=True;error=None
    except (ValueError,RecursionError) as exc:
        strict=False;error=str(exc)
    user=json.loads(prepared.user_message)
    bought={row['alias'] for row in user['candidate_rows'] if row['historical_buy_count']>0}
    allowed=set(prepared.aliases_in_display)
    value=None
    try:
        value=json.loads(raw)
    except (ValueError,TypeError,RecursionError):
        pass
    result=dict(strict_raw_valid=strict,parse_error=error,list_length=None,unique_alias_count=None,
                duplicate_count=None,historically_purchased_unique_recommended=None,
                unpurchased_unique_recommended=None,historically_purchased_recommendation_slots=None,
                unpurchased_recommendation_slots=None,unknown_alias_slots=None,
                purchased_candidate_count=len(bought),unique_set_equals_purchased_set=None,
                eight_unique_then_first_two_repeated=False)
    if type(value) is list and all(type(x) is str for x in value):
        unique=set(value)
        result.update(list_length=len(value),unique_alias_count=len(unique),duplicate_count=len(value)-len(unique),
            historically_purchased_unique_recommended=len(unique&bought),
            unpurchased_unique_recommended=len((unique&allowed)-bought),
            historically_purchased_recommendation_slots=sum(x in bought for x in value),
            unpurchased_recommendation_slots=sum(x in allowed-bought for x in value),
            unknown_alias_slots=sum(x not in allowed for x in value),
            unique_set_equals_purchased_set=unique==bought,
            eight_unique_then_first_two_repeated=len(value)==10 and len(set(value[:8]))==8
                and value[8:]==value[:2])
    return result


def diagnose_receipt(raw_bytes):
    from . import prompt_variant
    from individual.chenfengru.final_llm_v1.preflight import sha_bytes
    if sha_bytes(raw_bytes)!=OBSERVED_RECEIPT_SHA256:
        raise ValueError('Original observed synthetic receipt hash differs')
    receipt=json.loads(raw_bytes)
    if (receipt.get('synthetic_only') is not True or receipt.get('status')!='completed'
            or receipt.get('model_revision')!=stress.PINNED_REVISION
            or receipt.get('model_config_sha256')!=stress.EXPECTED_CONFIG_SHA256
            or receipt.get('fallback_used') is not False or len(receipt.get('attempts',[]))!=8):
        raise ValueError('Original synthetic receipt contract differs')
    rows=[]
    for index,((events,prepared),attempt) in enumerate(zip(stress.cases(),receipt['attempts'])):
        if attempt['case_index']!=index or attempt['invented_event_count']!=events:
            raise ValueError('Original synthetic case identity differs')
        d=describe(attempt['raw_synthetic_output'],prepared)
        if d['strict_raw_valid']!=attempt['strict_raw_valid']:
            raise ValueError('Independent strict parser disagrees with saved validity')
        if events in OBSERVED_PATTERNS and json.loads(attempt['raw_synthetic_output'])!=OBSERVED_PATTERNS[events]:
            raise ValueError('Observed duplicate pattern differs')
        rows.append(dict(events=events,**d,native_eos=attempt['native_eos'],finish_reason=attempt['finish_reason'],
            method_accepted=attempt['method_accepted'],input_tokens=attempt['input_tokens'],
            output_tokens=attempt['output_tokens'],generation_seconds=attempt['generation_seconds'],
            mlx_allocator_peak_bytes=attempt['memory']['mlx_peak_bytes_since_worker_start']))
    return dict(schema='synthetic-v1-failure-diagnosis-v1',original_receipt_sha256=OBSERVED_RECEIPT_SHA256,
        fixture_source_commit=prompt_variant.V1_SOURCE_COMMIT,cases=rows,
        strict_accepted=sum(row['method_accepted'] for row in rows),native_eos=sum(row['native_eos'] for row in rows),
        observations='Failed 20/21/60 cases each repeat the first two aliases after exactly eight distinct purchased aliases.',
        causal_limit='Consistent with history-only selection plus list filling; wording ambiguity is a hypothesis, not a proven cause. V1 already explicitly required uniqueness. The 19 and 300 cases also have eight purchased assets and passed.',
        evidence_limit='Saved receipt pins token-profile digest and model/config identity but has no original source-commit or message preimage; fixture provenance is the user-reported commit checked separately.',
        peak_scope='Cumulative MLX allocator high-water mark since worker start, not per-case isolated peak or total macOS memory.',
        v2_status='NOT RUN')
