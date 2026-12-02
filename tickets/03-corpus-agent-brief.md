# T3 corpus agent brief (shared by all corpus agents)

Repo: C:/Users/varsh/Projects/project_R (cwd). Do NOT commit; do NOT edit src/ or tests/. Write only your own files.

1. Find official URLs with WebSearch (URL discovery only). NEVER use WebFetch or any model-summarised text as source content.
2. Capture each source ONLY with: `uv run python -m harness.capture <url>` → writes sources/<slug>.txt (+ .quarantine.txt). Only allowlisted official domains work (data/allowlist.yaml). Prefer English text PDFs/HTML. Skip scanned PDFs and list them in your report. Max 2 concurrent fetches per domain.
3. Read the captured sources/<slug>.txt and write ONE record per file: data/records/<id>.yaml, schema = src/harness/schema.py `Record`. Rules:
   - every `quote` is copied VERBATIM from the captured .txt (copy-paste, keep wording; one or two whole sentences);
   - prose fields (summary_plain ≤60 words, benefit.text, consequence_plain, unmodelled.text, documents/steps text) restate ONE quote each: same numbers, same negators/limiters (not/only/unless/except/subject to), same categories, reuse the quote's nouns, no widening. When unsure, make the prose a near-copy of the quote;
   - `conditions[].field` ∈ Profile fields or derived (enterprise_size, block_category); allowed values are the Literals in schema.py (founder_category women/sc/st/obc/…, activity manufacturing/services/trading, enterprise_size micro/small/medium, block_category A/B/C/D). Numbers in INR as plain numbers (35 lakh = 3500000) and the same number must appear in the quote (lakh/crore phrasing ok). Conditions you can't express go to `unmodelled_conditions`;
   - `sources: [{url, file: "<slug>.txt", sha256_text, fetched_on, tier: official}]` (sha256/fetched_on as printed by capture or computed from the file: sha256 of file text);
   - `valid_to: unknown` unless the source states an end date; `checked_on: 2026-12-02`; `level: central|haryana`;
   - glossary records: kind glossary, `term`, summary_plain restating the defining quote, `sources`, no conditions.
4. Validate when available: `uv run python -m harness.loader --check` (may not exist yet; then self-check that each quote is a substring of the .txt).
5. NEVER invent facts, numbers, URLs or quotes. If a source can't be captured, say so. Report: files written, URLs captured, anything skipped.
Hero persona (for relevance): woman-owned micro food-processing unit, proprietorship, Karnal district, Assandh block, turnover ~₹35 lakh, investment ~₹20 lakh, 6 employees, existing unit.
