"""Strict completion validation. No model imports or evaluation labels."""
import json


def parse_ranking(text, candidate_ids):
    if type(text) is not str:
        raise ValueError("Completion must be text")
    try:
        ranking = json.loads(text)
    except (json.JSONDecodeError, ValueError) as error:
        raise ValueError("Completion is not a complete JSON value") from error
    if (type(ranking) is not list or len(ranking) != 10
            or any(type(i) is not str for i in ranking)
            or len(set(ranking)) != 10 or not set(ranking) <= set(candidate_ids)):
        raise ValueError("Require exactly ten distinct string IDs from the frozen pool")
    return ranking
