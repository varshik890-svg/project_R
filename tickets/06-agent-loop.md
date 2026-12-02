# 06 (T6): Tool-using agent loop (core)

**Time:** 16:50–17:40

**What to build:** an agent that extracts information with tools: search_corpus(query) [BM25Plus] · check_eligibility() [rules.match; agent never decides eligibility] · why_not(scheme) · fetch_official_page(url_or_query) [allowlist only via capture(), quarantine, ≤3 pages, 10 s, badged 'Live, unreviewed', never used by rules] · update_profile(field, value, evidence_span) [profile_store.merge] · ask_user(question). Loop: plan → tool calls → draft {claims:[text, chunk_id, quote]} → verify.claims (checks 1–5) → dropped claims + reasons fed back → may search/fetch again → max 3 rounds → only verified claims (render_check again) or 'Not in my sources'. Memory: living profile + per-session tool scratchpad. Trace of every tool call, round, kept/dropped claim.

**Blocked by:** 02, 04, 05

**Status:** ready-for-agent

- [ ] tool allowlist enforced (unknown tool name → error result, not executed)
- [ ] planted-injection page has no effect
- [ ] fabricated claim is dropped and triggers a retry round
- [ ] loop stops at 3 rounds
- [ ] check_eligibility output equals rules.match
