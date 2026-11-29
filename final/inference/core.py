"""Pure proposed contract, strict parsing, prompts and CSV syntax."""
import csv
import hashlib
import io
import json
from dataclasses import dataclass
from datetime import date

from hw2.inference.format_recovery import clarify
from hw2.inference.output_validation import parse_ranking


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def fingerprint(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


@dataclass(frozen=True)
class Request:
    user_id: str
    candidate_ids: tuple
    feature_rows: tuple
    fallback_order: tuple
    cutoff: str
    synthetic: bool = True

    def validate(self):
        ids = self.candidate_ids
        date.fromisoformat(self.cutoff)
        if self.synthetic is not True or not self.user_id or not self.cutoff:
            raise ValueError("Require synthetic user and explicit cutoff")
        if (len(ids) < 10 or any(type(x) is not str or not x for x in ids)
                or len(set(ids)) != len(ids)):
            raise ValueError("Require at least ten distinct string candidates")
        if (len(self.fallback_order) != len(ids)
                or set(self.fallback_order) != set(ids)):
            raise ValueError("Fallback must be an explicit permutation of candidates")
        if len(self.feature_rows) != len(ids):
            raise ValueError("One feature row per candidate required")
        for cid, row in zip(ids, self.feature_rows):
            if set(row) != {"candidate_id", "as_of", "affinity", "popularity"}:
                raise ValueError("Unexpected proposed feature schema")
            date.fromisoformat(row["as_of"])
            if row["candidate_id"] != cid or row["as_of"] >= self.cutoff:
                raise ValueError("Row order or pre-cutoff timestamp violated")
            for key in ("affinity", "popularity"):
                if type(row[key]) not in (int, float) or not 0 <= row[key] <= 1:
                    raise ValueError("Features must be finite numbers in [0,1]")
        canonical(self.feature_rows)
        return self


def build_prompt(request):
    request.validate()
    return clarify(
        "Synthetic integration exercise. Rank assets by supplied affinity and popularity "
        "for this synthetic user. These are invented features, not investment advice.\n"
        + canonical({"user_id": request.user_id, "cutoff": request.cutoff,
                     "rows": request.feature_rows}))


def select(request, raw, complete):
    request.validate()
    try:
        if complete is not True:
            raise ValueError("Generation did not terminate with EOS")
        return parse_ranking(raw, request.candidate_ids), True, None
    except ValueError as exc:
        return list(request.fallback_order[:10]), False, str(exc)


def submission_csv(user_id, ranking, candidates, method="synthetic_qwen3_mlx"):
    """Validate official column syntax only; identifiers remain synthetic."""
    parse_ranking(json.dumps(ranking), candidates)
    if not user_id or not method:
        raise ValueError("Nonempty method and user required")
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["method", "user_id", "rank", "ISIN"])
    writer.writerows((method, user_id, rank, cid) for rank, cid in enumerate(ranking, 1))
    return output.getvalue()
