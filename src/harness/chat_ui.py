"""T15 chat-first UI logic (pure functions; app.py is a thin Gradio shell). Presentation only: every fact still comes from
rules (eligibility) or verified + render-checked claims (agent), and every fact carries a numbered official source."""
from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))  # the server may run in UTC; users are in Haryana
from urllib.parse import urlparse

from harness import agent, chat_router, guard, intake, llm, profile_store, rules
from harness.schema import NOT_IN_SOURCES, AskResult, MatchResult, Profile, ProfileUpdate

PRIVACY_CLOUD = ("🔒 Nothing is saved. Your chat lives only in this browser tab and disappears when you close it. PAN, GSTIN, Aadhaar, "
                 "phone numbers and emails are removed before anything reaches the AI. The AI provider keeps zero data and does not train on it.")
PRIVACY_LOCAL = "🔒 Runs entirely on your computer. Nothing is saved."
STARTERS = ["What schemes can my business get?", "What does PM-FME give?", "Do I need GST registration?",
            "I make pickles in Assandh, Karnal with 4 women workers, sales about 3 lakh a month. What can I get?"]
BADGE = {"official": "🟢 Official source", "mirror": "🔵 Mirror", "live": "🟠 Live, unreviewed", "validity_not_stated": "⚪ Validity not stated",
         "superseded": "⛔ Superseded (not current)", "expired": "⌛ Expired (not current)"}
QUESTIONS = {  # one short question per profile field the rules can't decide without
    "is_new_unit": "Is this a new business you're setting up, or an existing one?",
    "sector": "What does the business make or do (e.g. food processing)?",
    "employees": "How many people work in it?",
    "entity_type": "Is it a sole proprietorship, a partnership or a company?",
    "founder_category": "Is the owner a woman, or from SC/ST? (only needed for schemes the government targets at these groups)",
    "udyam_registered": "Is it registered on Udyam?",
    "district": "Which district and block is it in?", "block": "Which district and block is it in?",
    "turnover_inr": "Roughly what yearly turnover?", "investment_inr": "Roughly how much is invested in machinery?",
    "activity": "Manufacturing, services or trading?", "needs_credit": "Do you need a loan?",
}
_ELIG_EXTRA = re.compile(r"\b(what|which)\b.*\b(schemes?|can)\b.*\b(get|apply|avail|qualify)\b|\bschemes? (can|could) (my|i|we)\b", re.I)
_FACT_SIGNAL = re.compile(r"\b(i|we|my|our)\b.*\b(make|run|own|have|sell|employ|registered|manufactur|process)|\d|\blakh|\bcrore|"
                          r"\bdistrict|\bblock|\bworkers?|\bemployees|\bturnover|\bsales|\bwoman|\bwomen|\bproprietor|\bnew (unit|business)|existing", re.I)
_WORKER_SPAN = re.compile(r"\b(workers?|employees?|staff|labou?r|helpers?)\b", re.I)


@dataclass
class ChatState:
    session: agent.AgentSession
    pending: str | None = None  # "eligibility" after we asked follow-up questions
    history: list[dict] = field(default_factory=list)


def privacy_line() -> str:
    return PRIVACY_CLOUD if "groq" in llm.available_providers() else PRIVACY_LOCAL


def esc(s) -> str:
    return html.escape(str(s), quote=False)


# ---------- sources ----------
class Sources:
    """Numbered list of exactly the official sources cited in one answer."""

    def __init__(self):
        self.items: list[dict] = []

    def cite(self, url: str, title: str, checked: str, badge: str | None) -> int:
        for i, it in enumerate(self.items, 1):
            if it["url"] == url:
                return i
        self.items.append({"url": url, "title": title, "checked": checked, "badge": badge})
        return len(self.items)

    def render(self) -> str:
        if not self.items:
            return ""
        lines = ["**Sources**"]
        for i, it in enumerate(self.items, 1):
            lines.append(f"{i}. [{i}] {esc(it['title'])} · {esc(urlparse(it['url']).netloc)} · <{it['url']}> · checked {esc(it['checked'])}"
                         f"{' · ' + BADGE.get(it['badge'], '') if it['badge'] else ''}")
        return "\n".join(lines)


def _cite_record(src: Sources, rec, badge: str | None) -> int:
    s = rec.sources[0]
    return src.cite(s.url, rec.title, rec.checked_on or s.fetched_on, badge)


# ---------- profile ----------
def learn(state: ChatState, message: str) -> list[ProfileUpdate]:
    """Facts mentioned in passing -> profile_store.merge (evidence spans, Undo). No LLM call when the message states no facts."""
    if not _FACT_SIGNAL.search(message):
        return []
    try:
        proposed, evidence, _ = intake.intake(message, state.session.llm_session)
    except Exception as e:  # LLM down: chat still works, profile just doesn't learn
        llm.log("learn_failed", error=type(e).__name__)
        return []
    applied = []
    for f, span in evidence.items():
        if f == "founder_category" and _WORKER_SPAN.search(span):  # "4 women workers" says nothing about the owner
            continue
        upd = ProfileUpdate(field=f, value=getattr(proposed, f), evidence_span=span, source="chat")
        state.session.profile, upd = profile_store.merge(state.session.profile, upd, message=message)
        if upd.action == "applied" and upd.previous != upd.value:
            state.session.last_updates.append(upd)
            applied.append(upd)
    return applied


def render_profile(p: Profile) -> str:
    known = [(f, v) for f, v in p.model_dump(exclude={"provenance"}).items() if v is not None]
    if not known:
        return "### What I know about your business\nNothing yet. I learn from what you tell me."
    rows = []
    for f, v in known:
        prov = p.provenance.get(f)
        when = ""
        if prov:
            try:
                when = datetime.fromisoformat(prov.at).astimezone(IST).strftime("%H:%M")
            except ValueError:
                when = ""
        src = f"your message {when}".strip() if prov and prov.source in ("chat", "text") else (prov.source if prov else "")
        val = ", ".join(v) if isinstance(v, list) else v
        rows.append(f"- **{f.replace('_inr', '').replace('_', ' ')}**: {esc(val)} · <small>{esc(src)}</small>")
    return "### What I know about your business\n" + "\n".join(rows)


# ---------- eligibility ----------
def is_eligibility(message: str) -> bool:
    return chat_router.route(message) == "eligibility" or bool(_ELIG_EXTRA.search(message))


def missing_questions(state: ChatState, limit: int = 3) -> list[str]:
    """The unknown fields that change the most current schemes (expired/superseded don't count), as <= limit questions."""
    s = state.session
    m = rules.match(s.profile, s.records, s.blocks)
    counts: dict[str, int] = {}
    for rr in m.possibly + m.near_miss + m.eligible:
        for c in rr.conditions:
            if c.state == "unknown":
                counts[c.field] = counts.get(c.field, 0) + 1
    order = list(QUESTIONS)
    ranked = sorted((f for f in counts if f in QUESTIONS), key=lambda f: (-counts[f], order.index(f)))
    out = []
    for f in ranked:
        q = QUESTIONS[f]
        if q not in out:
            out.append(q)
    return out[:limit]


def render_match(m: MatchResult, state: ChatState) -> str:
    by_id = {r.id: r for r in state.session.records}
    src = Sources()
    current = lambda rr: by_id[rr.record_id].kind == "scheme"
    elig, near, exp = [x for x in m.eligible if current(x)], [x for x in m.near_miss], [x for x in m.expired]
    summary = f"**{len(elig)} eligible · {len(near)} one step away · {len(m.possibly)} need more info · {len(exp)} expired**"

    def item(rr) -> str:
        rec = by_id[rr.record_id]
        badge = "superseded" if rec.superseded_by else ("expired" if rr.bucket == "expired" else rr.badges[0] if rr.badges else "official")
        n = _cite_record(src, rec, badge)
        lines = [f"**{esc(rec.title)}** [{n}] · {BADGE.get(badge, '')}"]
        if rec.superseded_by and rec.superseded_by in by_id:
            succ = by_id[rec.superseded_by]
            sn = _cite_record(src, succ, "official")
            lines.append(f"⛔ Superseded by {esc(succ.title.split(' (')[0].replace(',', ''))} [{sn}]: “{esc(rec.superseded_quote)}”")
        if rec.benefit:
            lines.append(f"> “{esc(rec.benefit.quote)}” [{n}]")
        for c in rr.conditions:
            icon = {"pass": "✅", "fail": "❌", "unknown": "❔"}[c.state]
            lines.append(f"- {icon} {esc(c.field.replace('_', ' '))}: “{esc(c.quote[:160])}” [{n}]")
        return "\n".join(lines)

    def section(title, rows, open_=False) -> str:
        if not rows:
            return ""
        body = "\n\n".join(item(r) for r in rows)
        return f"<details{' open' if open_ else ''}><summary><b>{title} ({len(rows)})</b></summary>\n\n{body}\n\n</details>"

    parts = [summary, section("✅ Eligible", elig, True), section("🎯 One step away", near, True),
             section("❔ Need more info", m.possibly), section("⌛ Expired / Superseded", exp)]
    radar = [x for x in m.radar if x.status in ("applies", "near")]
    if radar:
        rl = []
        for x in radar:
            n = _cite_record(src, by_id[x.record_id], "official")
            extra = f", ₹{x.distance:,.0f} away" if x.status == "near" and x.distance is not None else ""
            rl.append(f"- **{x.status.upper()}{extra}**: {esc(by_id[x.record_id].title)}: “{esc(x.quote[:200])}” [{n}]")
        parts.append("<details open><summary><b>📡 Rules & thresholds</b></summary>\n\n" + "\n".join(rl) + "\n\n</details>")
    if m.also_check:
        parts.append("<details><summary><b>🔎 Also check</b></summary>\n\n" + "\n".join(f"- {esc(t.text)}" for t in m.also_check) + "\n\n</details>")
    parts.append(src.render())
    return "\n\n".join(p for p in parts if p)


# ---------- simple words (checked paraphrase) ----------
SIMPLE_PROMPT = ("You explain government schemes to someone who knows nothing about them, as simply as you would to a 5-year-old. "
                 "Using ONLY the official text below, write 2-4 very short sentences: what this scheme or rule is, who it is for, "
                 "and what they get. Swap hard words for everyday ones (instead of 'subsidy' say 'the government pays part of the cost for you'; instead of 'eligible' say 'allowed'), written as natural sentences. Copy every number, rupee amount, percentage and scheme name exactly as the text writes it. "
                 "Leave out anything the text does not say. Plain sentences, no lists, no markdown.")
_NAME = re.compile(r"\b[A-Z][A-Z0-9]+(?:-[A-Z0-9]+)*\b")  # acronyms and scheme codes: PM-FME, PMEGP, GST, MSME


def simple_check(simple: str, official: str) -> str | None:
    """None if every number and every acronym/scheme code in `simple` also appears in `official`; else the reason."""
    from harness.normalise import numbers
    have = set(numbers(official))
    for n in numbers(simple):
        if n not in have:
            return f"number {n[0]} not in the official text"
    up = official.upper()
    for name in _NAME.findall(simple):
        if len(name) > 1 and name not in up:
            return f"name {name} not in the official text"
    return None


def simple_words(state: ChatState, quotes: list[str]) -> str:
    """A very simple explanation built only from verified quotes; dropped (empty) unless simple_check passes."""
    official = "\n".join(q for q in quotes if q)
    if not official.strip():
        return ""
    try:
        resp = llm.chat([{"role": "system", "content": SIMPLE_PROMPT},
                         {"role": "user", "content": f"Official text:\n{official}"}], session=state.session.llm_session)
    except Exception as e:
        llm.log("simple_failed", error=type(e).__name__)
        return ""
    text = (resp.content or "").strip()
    if len(text) < 20 or "{" in text or len(text) > 700:
        return ""
    if reason := simple_check(text, official):
        llm.log("simple_dropped", reason=reason)
        return ""
    return text


# ---------- agent answers ----------
def render_ask(r: AskResult, state: ChatState) -> str:
    if r.refused:
        return f"🚫 {esc(r.reason or '')}"
    s = state.session
    by_id = {x.id: x for x in s.records}
    src = Sources()

    def cite(c) -> int:
        ch = s.scratchpad.get(c.chunk_id)
        rec = next((by_id[i] for i in (ch.record_ids if ch else []) if i in by_id and by_id[i].kind != "glossary"), None) or \
            next((by_id[i] for i in (ch.record_ids if ch else []) if i in by_id), None)
        title = rec.title if rec else urlparse(c.source_url or "").netloc
        checked = c.fetched_at or (rec.checked_on if rec else "")
        return src.cite(c.source_url or "", title, checked, c.badge)

    out = []
    if r.pending_question:
        out.append(f"❓ {esc(r.pending_question)}")
    simple = simple_words(state, [c.quote for c in r.claims]) if r.claims else ""
    if simple:
        out.append(f"**In simple words**\n\n{esc(simple)}\n\n<small>AI explanation, checked against the official text below: "
                   f"every number and scheme name in it appears in the government's words.</small>")
        out.append("**The government's exact words**")
    for c in r.claims:
        n = cite(c)
        out.append(f"{esc(c.text)} [{n}]\n> “{esc(c.quote)}” · {BADGE.get(c.badge, '')}")
    if r.eligibility:
        out.append(render_match(r.eligibility, state))
    if r.answer_text:
        out.append(f"**{esc(r.answer_text)}**")
    if r.related:
        out.append("**Related, but doesn't answer your question:**")
        for c in r.related:
            n = cite(c)
            out.append(f"> “{esc(c.quote)}” [{n}] · {BADGE.get(c.badge, '')}")
    trace = []
    for e in r.trace:
        d = e.detail
        if e.kind == "tool_call":
            trace.append(f"- round {e.round}: 🔧 {esc(e.name)}({esc(d.get('arguments'))})")
        elif e.kind == "verify":
            trace += [f"- round {e.round}: ✅ kept “{esc(t[:100])}”" for t in d.get("kept", [])]
            trace += [f"- round {e.round}: ❌ dropped “{esc(x['text'][:100])}”: {esc(x['reason'])}" for x in d.get("dropped", [])]
        elif e.kind in ("relevance", "error", "refusal"):
            trace.append(f"- round {e.round}: {e.kind} {esc(str(d)[:160])}")
    if trace:
        out.append("<details><summary>How I checked this</summary>\n\n" + "\n".join(trace) + "\n\n</details>")
    out.append(src.render())
    return "\n\n".join(x for x in out if x)


# ---------- the one handler ----------
def respond(state: ChatState, message: str) -> str:
    message = (message or "").strip()
    refused, reason = guard.check(message)
    if refused:
        return f"🚫 {esc(reason)}"
    learned = learn(state, message)
    note = ("🧾 Noted: " + ", ".join(f"{u.field.replace('_inr', '').replace('_', ' ')} = {esc(u.value)}" for u in learned)) if learned else ""
    if state.pending == "eligibility" or is_eligibility(message):
        asked_before = state.pending == "eligibility"
        qs = [] if asked_before else missing_questions(state)
        if qs:
            state.pending = "eligibility"
            body = "To check this properly I need " + ("one detail" if len(qs) == 1 else f"{len(qs)} details") + ":\n" + \
                   "\n".join(f"{i}. {q}" for i, q in enumerate(qs, 1))
        else:
            state.pending = None
            body = render_match(rules.match(state.session.profile, state.session.records, state.session.blocks), state)
        return "\n\n".join(x for x in (note, body) if x)
    state.pending = None
    card = scheme_card(state, message)
    if card:
        return "\n\n".join(x for x in (note, card) if x)
    r = chat_router.answer(state.session, message)
    return "\n\n".join(x for x in (note, render_ask(r, state)) if x)


# ---------- named scheme: answer from its own verified record ----------
_CARD_KINDS = {"scheme", "regulation", "threshold"}


def _squash(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def find_named_record(state: ChatState, message: str):
    """The scheme/rule the user names (by its short code in the title, e.g. PM-FME, or its id), if exactly one."""
    msg = _squash(message)
    hits = []
    for rec in state.session.records:
        if str(getattr(rec.kind, "value", rec.kind)) not in _CARD_KINDS:
            continue
        names = {rec.id}
        names |= set(re.findall(r"\(([^)]+)\)", rec.title))
        parts = rec.id.split("-")
        names |= {"-".join(parts[:k]) for k in range(2, len(parts))}  # gst-registration-threshold -> "gst registration"
        if any(len(_squash(n)) >= 4 and _squash(n) in msg for n in names):
            hits.append(rec)
    return hits[0] if len(hits) == 1 else None


def scheme_card(state: ChatState, message: str) -> str | None:
    """'What does PM-FME give?' -> the record's own verified quotes (benefit, who can get it), simple words on top, Sources."""
    rec = find_named_record(state, message)
    if rec is None or not (rec.benefit or rec.conditions or rec.thresholds):
        return None
    if rec.thresholds and not rec.benefit:  # a rule, not a scheme: show the rule itself
        src = Sources()
        n = _cite_record(src, rec, "official")
        rule = [t.quote for t in rec.thresholds] + [u.quote for u in rec.unmodelled_conditions]
        out = [f"### {esc(rec.title)} [{n}] · {BADGE['official']}"]
        simple = simple_words(state, [rec.title] + rule)
        if simple:
            out.append(f"**In simple words**\n\n{esc(simple)}\n\n<small>AI explanation, checked against the official text below: "
                       f"every number and scheme name in it appears in the government's words.</small>")
        out.append("**The government's exact words**\n" + "\n".join(f"> “{esc(q)}” [{n}]" for q in rule))
        out.append("<small>Want me to check it for *your* business? Tell me your yearly turnover.</small>")
        out.append(src.render())
        return "\n\n".join(out)
    src = Sources()
    status = "superseded" if rec.superseded_by else (
        "expired" if rec.valid_to not in ("unknown", "", None) and str(rec.valid_to) < datetime.now(IST).strftime("%Y-%m-%d") else "official")
    n = _cite_record(src, rec, status)
    quotes = [rec.benefit.quote] if rec.benefit else []
    who = []
    for q in [c.quote for c in rec.conditions] + [u.quote for u in rec.unmodelled_conditions]:
        if q and q not in who and q not in quotes:
            who.append(q)
    out = [f"### {esc(rec.title)} [{n}] · {BADGE.get(status, '')}"]
    if status != "official":
        out.append("⚠️ **This is not current.** " + (f"“{esc(rec.superseded_quote)}” [{n}]" if rec.superseded_quote else
                                                    f"The official source says it was valid until {esc(rec.valid_to)}."))
    simple = simple_words(state, [rec.title] + quotes + who[:4])
    if simple:
        out.append(f"**In simple words**\n\n{esc(simple)}\n\n<small>AI explanation, checked against the official text below: "
                   f"every number and scheme name in it appears in the government's words.</small>")
    out.append("**The government's exact words**")
    if quotes:
        out.append(f"**What you get**\n> “{esc(quotes[0])}” [{n}]")
    if who:
        out.append("**Who can get it**\n" + "\n".join(f"- “{esc(q)}” [{n}]" for q in who))
    if rec.apply_url:
        out.append(f"**Where to apply:** <{rec.apply_url}>")
    out.append("<small>Want to know if *your* business qualifies? Ask: “Am I eligible for this?”</small>")
    out.append(src.render())
    return "\n\n".join(out)


def undo_last(state: ChatState) -> None:
    if state.session.last_updates:
        state.session.profile = profile_store.undo(state.session.profile, state.session.last_updates.pop())


def facts_cited_ok(text: str) -> bool:
    """Every [n] marker has a matching Sources item and every Sources item is cited."""
    markers = {int(x) for x in re.findall(r"\[(\d+)\](?!\()", text.split("**Sources**")[0])}
    listed = {int(x) for x in re.findall(r"^\d+\. \[(\d+)\]", text.split("**Sources**")[1], re.M)} if "**Sources**" in text else set()
    return markers == listed
