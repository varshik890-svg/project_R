# 04 (T4): LLM client

**Time:** 16:25–16:50

**What to build:** llm.complete/chat with tool calling: Groq (ZDR) → local Ollama fallback; scrub() (PAN, GSTIN, Aadhaar, phone, email, Udyam no.) inside every call and the log helper; JSON schema repair retry; pin_provider; per-session call limit; FAKE_LLM scripted mode; DEMO_CACHE record/replay.

**Blocked by:** 01

**Status:** ready-for-agent

- [ ] scrub unit tests for all 6 identifier kinds
- [ ] fallback to Ollama when Groq fails; pin_provider raises instead
- [ ] FAKE_LLM returns scripted tool calls
