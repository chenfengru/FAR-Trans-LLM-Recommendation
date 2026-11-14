"""A versioned output-format clarification; no ranking formula or new evidence."""

REVISION = "format-only-v1"
CLARIFICATION = (
    "\n\nOutput format requirement: Respond with exactly one JSON array of ten "
    "distinct supplied candidate_id strings. Do not include explanations, "
    "reasoning, calculations, scores, headings, Markdown, or code fences. "
    "Begin your response with [ and end it with ]. After the array, stop."
)


def clarify(payload):
    return payload + CLARIFICATION


def synthetic_fixture():
    ids = [f"SYN{i:03d}" for i in range(50)]
    rows = [dict(candidate_id=cid, prior_asset_buys=i % 4,
                 category_affinity=(i % 5) / 4,
                 normalized_popularity=(50-i)/50)
            for i, cid in enumerate(ids)]
    return ids, rows
