# 05 (T5): Deterministic rule engine

**Time:** 16:25–17:00

**What to build:** rules.derive (enterprise size from size_tier records, block category from blocks.yaml), 3-state condition evaluation, buckets (eligible / near-miss / possibly / not / expired), unlocks, thresholds radar, why_not(record_id). Pure Python, no LLM.

**Blocked by:** 01

**Status:** ready-for-agent

- [ ] each bucket has a test; unknown field → possibly, never fail
- [ ] radar 'near' = within 20% of limit
- [ ] match() is deterministic (same input → same output)
