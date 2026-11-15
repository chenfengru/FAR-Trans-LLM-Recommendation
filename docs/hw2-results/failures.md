# Failure and fallback analysis

Strict validation accepted 77 of 100 raw model outputs (77%). It rejected 23 (23%): 22 outputs contained out-of-pool IDs and one contained duplicate IDs. These recorded structural categories account for this run's failures. All generations reached the recorded stop/EOS condition; none hit the token cap. EOS completion therefore did not imply semantic validity.

Every user received exactly one model generation attempt. A valid output required a JSON ranking with exactly ten distinct string IDs from that user's original frozen 50 candidates. Invalid rankings were not repaired, truncated into validity or silently retried. Their raw attempts were retained privately, their failure reasons recorded, and their final response used that user's already frozen deterministic Control Top-10.

The hash-linked append-only journal contains 201 events for 100 reservations and sealed outcomes plus initialization. Independent replay checked user order, attempt identity, configuration and response hashes. There were 100 final Starter envelopes and 100 adapter events, each with ten distinct in-pool IDs. Final Starter invalid-response count was zero because fallback is an explicit system policy; raw LLM failure count remains 23.

No prompt or parameter was changed after full-run outputs or quality were observed. The published method is Qwen plus deterministic fallback, not pure Qwen. Failure handling affects both coverage and measured quality and must remain part of the result definition.
