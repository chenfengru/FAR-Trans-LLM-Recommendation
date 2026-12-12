# Closed synthetic engineering — sanitized aggregate handoff

7 December 2026. Aggregate-only transcription of verified local closure reports.
No raw responses, case/user/asset identifiers, private machine paths, input rows
or receipts are included. No model calls or metric recomputation accompanied this
handoff. Original private evidence remains immutable and is not proposed for Git.

| Fixed experiment | Execution source | Free/V1 accepted | Intervention accepted | EOS | Disposition |
|---|---|---:|---:|---|---|
| Eight-case V1/V2 | 99751ed6e405a0ee48e6ae6cee2e4642d564499c | 5/8 | V2 4/8 | Both 8/8 observed | V2 unsuccessful; closed |
| Eight-case Free/Constrained pilot | 1edf6022f98562ab05d7d6fcbb7e3f7cb92fd1fd | 5/8 | 8/8 | Free observed; constrained enforced, 8/8 each | Fixed-suite engineering gate passed |
| Independent 32-case Free/Constrained | d6ac447dd489fed24412d4409d6954c3b77e7baf | 24/32 | 32/32 | Free observed; constrained enforced, 32/32 each | Every predeclared gate passed; development closed |

Independent suite: 64 expected attempts; 32 matched prompt/rendered-token pairs;
input lengths 2602–2772. Free had 18 duplicate slots and zero unknown aliases;
constrained had zero duplicates/unknowns. Zero operational failures. Transitions:
24 pass→pass, eight fail→pass, zero other transitions. Seventeen raw rankings
were identical. No fallback, retry or repair. No quality/effect claim follows.

Mean generation latency Free 4.663919604106923s, Constrained 4.694706744798168s;
relative aggregate overhead 0.0066011302304900266. Constrained median
4.660025333520025s, nearest-rank p95 4.904291540849954s, max 4.906921999994665s.
Worker wall time 302.2749258328695s. Gate limits mean8s/p9512s/worker600s passed.
Constraint processor time totaled 18.6489640774671s (already inside generation,
includes synchronization); mask counters cannot separate syntax from uniqueness.
MLX cumulative allocator peak was 3,303,138,900 bytes, not total machine memory.

All factors are descriptive: full/visible diversity, history length and replicate
are partially confounded. May real-cohort quality is unmeasured by these tests.
V2's negative result must stay visible; do not propose further prompt/decoder work.

The independent original comparison/worker receipt byte hashes recorded at closure
are `d9c3dac02a9d8dee33d75b881180d7f9a8480ece25f495c98d6ff81b4b74b7fb`
and `d2adb11f291a3da3fb5524215d0364deecc7f0c166eebc9c3603c4efaf3c6c9a`.
These are references to excluded private evidence, not uploaded receipts or a
cryptographic execution attestation. The fixture manifest is invented-only and
allowlisted separately: SHA-256
`6d3d808c0de51082ed85a3e0d1e1eb5b428b450ef2517cbff77990ef1cc32914`.
