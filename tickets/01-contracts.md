# 01 (T1): Contracts, normaliser, loader

**Time:** 16:05–16:25

**What to build:** shared data contract (schema.py: Record, Condition, Threshold, Profile, Chunk, result models), normalise.py implementing the five verification checks (verbatim + sentence expansion, numbers bound to noun, polarity/negators, containment, clean/not-quarantined), and `python -m harness.loader --check` that rejects any record whose quote or prose field fails checks 1–5 against its own sources. Fixtures for tests.

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [ ] normalise.verify_span(span, source_text) returns (ok, reason) for checks 1–5, each with a passing and failing test
- [ ] loader --check exits non-zero on a record with a twisted number, dropped negator, widened scope or quarantined quote
- [ ] fixtures: 3 records + 1 source text in tests/fixtures
