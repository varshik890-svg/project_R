# Agent guide (project R)

Haryana business schemes & regulations research agent. Track 02 Research, RTY Buildathon #2 (roadtoycmu).
Working rules: [docs/ponytail-AGENTS.md](docs/ponytail-AGENTS.md) (smallest complete change; never cut validation, security, privacy; small test for branching logic).
Tickets: [tickets/](tickets/). Contract: `src/harness/schema.py` (do not change field names without the coordinator).

## Main rule
Every fact shown is a verbatim, code-verified quote from an official source (checks 1–5 in `harness.normalise`). Unverifiable → not shown → "Not in my sources."

## Invariants
- Rules decide eligibility (pure Python, `harness.rules`). The LLM never does. Live pages never feed rules or the index.
- Sources are written only by `harness.capture` (allowlist + quarantine). Never use WebFetch or model-summarised text for sources.
- `scrub()` runs inside every LLM call and log: PAN, GSTIN, Aadhaar, phone, email, Udyam number.
- Profile changes only via `profile_store.merge`. Per-user `gr.State`; nothing global mutated by a user.
- Never copy code, tests, data, sources or index from any other folder. Everything is built today.
- No secrets in the repo; `.env` only. Ask the owner before deploying or posting anything public.
- Commands: `uv run pytest`, `uv run python -m harness.loader --check`, `uv run python app.py`.
