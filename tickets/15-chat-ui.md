# 15 (T15): Chat-first UI

**Time:** 17:25–18:45 (owner-approved 17:25)

**What to build:** chat-first assistant (Claude/Gemini-style): chat + input + Send, 4 starters, slim "What I know about your business" panel with Undo, privacy line. One handler: guard → intake/merge → route (simple → agent at once; eligibility → ≤3 questions in one message, then rules). Answers: template from verified quotes; every fact answer ends with a numbered Sources list matching its [n] markers.

**Blocked by:** 06, 07, 08

**Status:** done

- [x] Fresh page: empty chat, 4 starters, empty profile panel, privacy line
- [x] Simple question → no follow-up; eligibility on empty profile → ≤ 3 questions in one message, then results
- [x] Every fact answer ends with Sources matching its [n] markers (`chat_ui.facts_cited_ok`)
- [x] Tests: simple, eligibility, sources, privacy variants, two sessions isolated, "women workers" ≠ woman owner

## Deferred
- Per-fact Undo: the panel lists every fact with its source and time; a single "↩ Undo last change" button undoes the latest chat update.
- Answer ranking: "What does PM-FME give?" can quote a true but secondary PM-FME sentence (training support) instead of the capital-subsidy sentence; BM25 has no record-level boost.
- Two prompt tweaks outside app.py (agent: answer general questions without asking; intake: map workers→employees, pickles→food_processing, monthly sales×12) were needed for the starters to behave; logic of agent/intake unchanged.
