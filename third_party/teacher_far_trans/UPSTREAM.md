# Instructor starter provenance

- Upstream: https://github.com/dryjins/RecSys-LLMs/tree/51337032503c56e3a28ef646a24aa016782e1bd3/project/far-trans
- Pinned commit: `51337032503c56e3a28ef646a24aa016782e1bd3`
- Copied verbatim: `starter.py`, `extensions.py`, `test_starter.py`, `README.md`, `ANNOUNCEMENT.md`.
- Keep these **unmodified**; student work belongs in `hw2/`. The supplied `extensions.py` is an identity encoder example, NOT an LLM.

From the repository root:

```bash
python3 -m unittest discover -s third_party/teacher_far_trans -p 'test_*.py' -v
python3 third_party/teacher_far_trans/starter.py run --data-dir data --output-dir outputs/hw2/baseline
```

Teaching defaults: deterministic 100-user warm cohort; 2021-06-01 cutoff; following 30 days; prior buys can be recommended; 50 CBF-based reranker candidates. Do not treat those as final benchmark rules. Outputs are local only; do not claim results until your own run is complete. Existing CSVs stay at repository root `data/`; do not duplicate them.
