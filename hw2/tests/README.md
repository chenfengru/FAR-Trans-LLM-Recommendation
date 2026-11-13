# Student test module — planned work

Add tests for: strict pre-cutoff feature availability; as-of categories; duplicate/negative-ID rules; repeat-purchase eligibility; fixed candidate order and tie-breaking; ten valid unique outputs; logged failures and fallbacks; full protocol hash equality; binary nDCG@10 with empty truth = 0.

The teacher's existing synthetic test suite is already copied under `third_party/teacher_far_trans/test_starter.py` and can be invoked from repo root:

```bash
python3 -m unittest discover -s third_party/teacher_far_trans -p 'test_*.py' -v
```

This README is only a design placeholder; no student test results are claimed.
