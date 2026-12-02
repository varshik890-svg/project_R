"""The harness: a tool-using research agent with a verify-and-retry loop (T6).

plan -> tool calls -> draft {claims:[text, chunk_id, quote]} -> verify.claims (checks 1-5)
-> dropped claims + reasons fed back -> agent may search/fetch again -> max 3 rounds
-> render_check -> verified claims only, or "Not in my sources."
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from harness import llm, render_check, rules, verify
from harness.retrieve import Index, chunk_payload, chunk_text
from harness.schema import NOT_IN_SOURCES, AskResult, Block, Chunk, Claim, MatchResult, Profile, ProfileUpdate, Record, TraceEvent

MAX_ROUNDS = 3
MAX_STEPS_PER_ROUND = 4  # free-tier Groq: 8k tokens/minute, so every extra call costs seconds
MAX_LIVE_PAGES = 3
LIVE_TIMEOUT = 10.0

SYSTEM = """You are a research agent for Haryana (India) business schemes and regulations. You extract information ONLY from tool results, never from memory.
- Start with search_corpus. Search at most twice, then call submit_claims with what you found. Use fetch_official_page only with a full URL on an official government domain, when the corpus lacks the answer or the user asks what is latest.
- Never decide eligibility yourself. For "am I eligible", "which schemes", "why not X" call check_eligibility or why_not; code shows their result to the user.
- If the user states a fact about their business (turnover, employees, district, block, activity...), call update_profile with the user's exact words as evidence_span. Never infer gender, caste, religion or age from names.
- Answer general questions (what a scheme gives, whether a rule applies) directly with the general rule and its quote; do NOT ask the user anything first. Call ask_user only if nothing in the tool results can be quoted and the answer depends on a fact only the user knows.
- Refuse to help evade tax or law, or to treat people differently by gender, caste, religion, race, region, age or disability.
- Finish by calling submit_claims (or, if you cannot call tools, reply with ONLY the JSON {"claims":[{"text":"...","chunk_id":"...","quote":"..."}]}).
  quote = copied verbatim from that chunk's text. text = restates only what the quote says: same numbers, same words like not/only/unless/except, same categories, no widening. Answer the user's actual question; prefer the chunk that states it directly. If nothing in the tool results answers the question, submit an empty list."""


def _fn(name, desc, props, required):
    return {"type": "function", "function": {"name": name, "description": desc,
            "parameters": {"type": "object", "properties": props, "required": required}}}


_S = {"type": "string"}
TOOLS = [
    _fn("search_corpus", "BM25 search over reviewed official sources. Returns chunks with chunk_id and text.", {"query": _S}, ["query"]),
    _fn("check_eligibility", "Run the deterministic rule engine on the current company profile. Returns buckets.", {}, []),
    _fn("why_not", "Explain, condition by condition, why the profile is or is not eligible for one scheme (id or title).", {"scheme": _S}, ["scheme"]),
    _fn("fetch_official_page", "Fetch one allowlisted official page (full https URL on .gov.in/.nic.in/etc). Live, unreviewed. Max 3 per question.", {"url_or_query": _S}, ["url_or_query"]),
    _fn("update_profile", "Record a business fact the user just stated. evidence_span must be the user's exact words.",
        {"field": _S, "value": {"type": ["string", "number", "boolean", "array"]}, "evidence_span": _S}, ["field", "value", "evidence_span"]),
    _fn("ask_user", "Ask the user one short question for a fact only they know.", {"question": _S}, ["question"]),
    _fn("submit_claims", "Final answer: the claims, each with chunk_id and a verbatim quote from that chunk. Code verifies them.",
        {"claims": {"type": "array", "items": {"type": "object", "properties": {"text": _S, "chunk_id": _S, "quote": _S},
                                               "required": ["text", "chunk_id", "quote"]}}}, ["claims"]),
]
TOOL_NAMES = {t["function"]["name"] for t in TOOLS}


@dataclass
class AgentSession:
    """Per-user memory: living profile + tool-result scratchpad. Never shared across users."""
    records: list[Record]
    blocks: list[Block]
    index: Index
    profile: Profile = field(default_factory=Profile)
    scratchpad: dict[str, Chunk] = field(default_factory=dict)
    quarantined: dict[str, list[str]] = field(default_factory=dict)
    llm_session: llm.Session = field(default_factory=llm.Session)
    last_updates: list[ProfileUpdate] = field(default_factory=list)  # applied chat updates, for Undo

    @property
    def titles(self) -> dict[str, str]:
        return {r.id: r.title for r in self.records}


class _Run:
    """State for one question."""

    def __init__(self, s: AgentSession, question: str):
        self.s, self.question = s, question
        self.result = AskResult()
        self.live_pages = 0
        self.round = 0

    def trace(self, kind, name=None, **detail):
        self.result.trace.append(TraceEvent(round=self.round, kind=kind, name=name, detail=detail))

    # ---- tools ----
    def search_corpus(self, query: str) -> str:
        hits = self.s.index.search(query, k=3)
        for c, _ in hits:
            self.s.scratchpad[c.chunk_id] = c
        return chunk_payload([c for c, _ in hits]) if hits else json.dumps({"result": "no matching chunks"})

    def check_eligibility(self) -> str:
        m = rules.match(self.s.profile, self.s.records, self.s.blocks)
        self.result.eligibility = m
        return json.dumps({b: [r.title for r in getattr(m, b)] for b in ("eligible", "near_miss", "possibly")}
                          | {"note": "Shown to the user by code with quotes. Do not restate eligibility as claims."})

    def why_not(self, scheme: str) -> str:
        key = scheme.strip().lower()
        rec = next((r for r in self.s.records if r.id == key or key in r.title.lower()), None)
        if rec is None:
            return json.dumps({"error": f"no record matches {scheme!r}"})
        rr = rules.why_not(rec.id, self.s.profile, self.s.records, self.s.blocks)
        m = self.result.eligibility or MatchResult()
        getattr(m, rr.bucket).append(rr)
        self.result.eligibility = m
        return json.dumps({"scheme": rr.title, "bucket": rr.bucket,
                           "conditions": [{"field": c.field, "state": c.state} for c in rr.conditions]})

    def fetch_official_page(self, url_or_query: str) -> str:
        from harness.capture import capture, is_allowed  # lazy: keeps the agent importable without network deps
        if self.live_pages >= MAX_LIVE_PAGES:
            return json.dumps({"error": f"live page limit ({MAX_LIVE_PAGES}) reached"})
        url = url_or_query.strip()
        if not re.match(r"https?://", url):
            return json.dumps({"error": "give a full URL on an allowlisted official domain; no search engine is available"})
        if not is_allowed(url):
            return json.dumps({"error": "refused: not on the official-domain allowlist"})
        self.live_pages += 1
        try:
            cap = capture(url, save=False, timeout=LIVE_TIMEOUT)
        except Exception as e:  # network, NotAllowed after redirect, no text layer
            return json.dumps({"error": f"fetch failed: {type(e).__name__}"})
        self.s.quarantined[cap.url] = cap.quarantined
        chunks = chunk_text(cap.text, f"live{len(self.s.quarantined)}", cap.url, tier="live", fetched_at=cap.fetched_on)
        hits = [c for c, _ in Index(chunks).search(self.question, k=4)] or chunks[:2]
        for c in hits:
            self.s.scratchpad[c.chunk_id] = c
        self.result.live = True
        return chunk_payload(hits)

    def update_profile(self, field: str, value, evidence_span: str) -> str:
        from harness import profile_store
        upd = ProfileUpdate(field=field, value=value, evidence_span=evidence_span, source="chat")
        self.s.profile, upd = profile_store.merge(self.s.profile, upd, message=self.question)
        self.result.profile_updates.append(upd)
        if upd.action == "applied":
            self.s.last_updates.append(upd)
        return json.dumps({"field": field, "action": upd.action})

    def ask_user(self, question: str) -> str:
        self.result.pending_question = question
        return json.dumps({"status": "question shown to user"})

    def call(self, tc: llm.ToolCall) -> str:
        if tc.name not in TOOL_NAMES:  # allowlist: never dispatch an unknown name
            self.trace("error", tc.name, error="tool not allowed")
            return json.dumps({"error": f"tool {tc.name!r} is not allowed"})
        try:
            out = getattr(self, tc.name)(**tc.arguments)
        except TypeError as e:
            out = json.dumps({"error": f"bad arguments: {e}"})
        self.trace("tool_call", tc.name, arguments=tc.arguments, result=out[:400])
        return out


_NOT_NAMES = {"what", "how", "which", "does", "do", "is", "are", "can", "exactly", "haryana", "india", "i", "we", "my", "the",
              "if", "when", "where", "who", "will", "should", "any", "under", "in", "for", "a", "an"}
_ASKS_NUMBER = re.compile(r"\b(how much|how many|percentage|percent|rate|fee|amount|rupees|limit|cost|ceiling|maximum|minimum)\b", re.I)
_ASKS_DATE = re.compile(r"\b(last date|deadline|till when|until when|closing date|due date)\b", re.I)
_DATE_WORDS = re.compile(r"\b(last date|deadline|till|until|upto|up to|closing|due|valid)\b", re.I)


def _names(question: str) -> set[str]:
    """Scheme/proper names the user asked about (PM-FME, Mudra, CGTMSE, Stand-Up India...)."""
    toks = re.findall(r"\b[A-Z][A-Za-z]*(?:-[A-Za-z]+)*\b", question)
    return {t.lower() for t in toks if t.lower() not in _NOT_NAMES}


def answers(question: str, claim: Claim, s: "AgentSession") -> bool:
    """Deterministic relevance gate: a true quote about something else is 'related', not an answer."""
    chunk = s.scratchpad.get(claim.chunk_id)
    context = (claim.text + " " + " ".join(s.titles.get(r, "") for r in (chunk.record_ids if chunk else []))).lower()
    names = _names(question)
    if names and not any(n in context for n in names):
        return False
    if _ASKS_DATE.search(question) and not (_DATE_WORDS.search(claim.text) and re.search(r"\d", claim.text)):
        return False
    if _ASKS_NUMBER.search(question) and not re.search(r"\d", claim.text):
        return False
    return True


def _record_status(s: "AgentSession", claim: Claim) -> str | None:
    """'superseded' / 'expired' when every record behind the claim's chunk is no longer current."""
    chunk = s.scratchpad.get(claim.chunk_id)
    recs = [r for r in s.records if chunk and r.id in chunk.record_ids and r.kind != "glossary"]  # glossary defines terms; it says nothing about currency
    if not recs:
        return None
    if all(r.superseded_by for r in recs):
        return "superseded"
    if all(rules._expired(r, rules.date.today()) or r.superseded_by for r in recs):
        return "expired"
    return None


def _parse_claims(content: str) -> list[Claim] | None:
    m = re.search(r"\{.*\}", content or "", re.S)
    if not m:
        return None
    try:
        data = json.loads(m.group(0))
        return [Claim(text=str(c.get("text", "")), chunk_id=str(c.get("chunk_id", "")), quote=str(c.get("quote", "")))
                for c in data.get("claims", []) if isinstance(c, dict)]
    except (json.JSONDecodeError, AttributeError):
        return None


def _profile_line(p: Profile) -> str:
    known = {k: v for k, v in p.model_dump(exclude={"provenance"}).items() if v is not None}
    return f"Current company profile (unknown fields omitted): {json.dumps(known)}"


def ask(s: AgentSession, question: str) -> AskResult:
    run = _Run(s, question)
    messages = [{"role": "system", "content": SYSTEM},
                {"role": "user", "content": f"{_profile_line(s.profile)}\n\nQuestion: {question}"}]
    kept: dict[str, Claim] = {}
    for run.round in range(1, MAX_ROUNDS + 1):
        draft = None
        for _ in range(MAX_STEPS_PER_ROUND):
            try:
                resp = llm.chat(messages, tools=TOOLS, session=s.llm_session)
            except llm.SessionLimit:
                raise
            except llm.LLMError as e:  # e.g. the model called a tool that isn't offered: remind it, don't crash
                run.trace("error", "llm", error=str(e)[:200])
                if "RateLimit" in str(e):  # retrying now only hits the limit again: stop and show what is verified
                    run.result.pending_question = None
                    break
                messages.append({"role": "user", "content": "Use only the provided tools. Finish by calling submit_claims."})
                continue
            final = next((tc for tc in resp.tool_calls if tc.name == "submit_claims"), None)
            if final is not None:
                draft = _parse_claims(json.dumps(final.arguments))
                run.trace("draft", "submit_claims", n=len(draft or []))
                messages.append({"role": "assistant", "content": json.dumps(final.arguments)})
                break
            if not resp.tool_calls:
                draft = _parse_claims(resp.content)
                messages.append({"role": "assistant", "content": resp.content or ""})
                break
            messages.append({"role": "assistant", "content": resp.content or "",
                             "tool_calls": [{"id": tc.id, "type": "function", "function": {"name": tc.name, "arguments": json.dumps(tc.arguments)}} for tc in resp.tool_calls]})
            for tc in resp.tool_calls:
                messages.append({"role": "tool", "tool_call_id": tc.id, "content": run.call(tc)})
            if run.result.pending_question:
                break
        if run.result.pending_question:
            break
        if draft is None:
            run.trace("draft", error="no parseable claims JSON")
            if run.round < MAX_ROUNDS:
                messages.append({"role": "user", "content": 'Reply with ONLY the JSON {"claims":[...]}.'})
            continue
        good, bad = verify.claims(draft, s.scratchpad, s.quarantined, s.titles)
        for c in good:
            kept.setdefault(c.quote + "|" + c.text, c)
        run.trace("verify", kept=[c.text for c in good], dropped=[{"text": c.text, "reason": c.drop_reason} for c in bad])
        if not bad:
            break
        if run.round < MAX_ROUNDS:
            feedback = "\n".join(f"- {c.text!r} (chunk {c.chunk_id}): {c.drop_reason}" for c in bad)
            messages.append({"role": "user", "content": "These claims were DROPPED by the verifier:\n" + feedback +
                             "\nFix them by quoting the chunk verbatim and restating only what it says, search or fetch again, "
                             "or leave them out. Return the full JSON again (verified claims too)."})
    run.result.rounds = run.round
    shown = render_check.assert_verified(list(kept.values()), s.scratchpad, s.quarantined, s.titles)
    for c in shown:
        status = _record_status(s, c)
        if status:
            c.badge = status  # never presented as a current answer
        (run.result.claims if not status and answers(question, c, s) else run.result.related).append(c)
    if run.result.related:
        run.trace("relevance", moved_to_related=[f"{c.badge}: {c.text[:80]}" for c in run.result.related])
    if not run.result.claims and not run.result.eligibility and not run.result.pending_question:
        run.result.answer_text = NOT_IN_SOURCES
    run.trace("final", kept=len(run.result.claims), rounds=run.result.rounds)
    return run.result
