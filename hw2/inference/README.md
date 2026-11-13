# LLM inference module — planned work

Proposed lead: Chen; prompt, model and fallback reviewed jointly.

Future code should use a **real publicly available open-weight instruction model**; document exact model version/revision, code, dependencies, generation parameters, hardware, latency and token usage.

Build a custom zero-shot ranking prompt containing **the identical fixed 50 candidate IDs and three numeric feature values** used by our deterministic control. The Starter's default exported prompt includes extra contextual information; using it unchanged would break our promised information parity.

Save genuine `ranker` response records compatible with the teacher Starter: `user_id`, `stage`, `protocol_hash`, `ranked_ids`. Enforce 10 unique candidate IDs. Track parsing errors, repairs and deterministic fallbacks independently of the Starter's optional **CBF** fallback. Run all 100 users, not only nonempty truth.

Never commit raw prompts, customer data, response JSONL or model weights. No LLM code or results yet.
