"""project R: Haryana business schemes research agent (RTY Buildathon #2, roadtoycmu). Run: uv run python app.py"""
from __future__ import annotations

import html
from datetime import date
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))  # Hugging Face Space runs app.py without installing the package
os.chdir(Path(__file__).parent)  # data/ and sources/ are relative paths

import gradio as gr

from harness import agent, chat_router, intake, loader, profile_store, rules
from harness.retrieve import build_index
from harness.schema import Profile

RECORDS = loader.load_records()
BLOCKS = loader.load_blocks()
INDEX = build_index(RECORDS)  # read-only, shared; all user state lives in gr.State
BY_ID = {r.id: r for r in RECORDS}
BADGE = {"official": "🟢 Official source", "mirror": "🔵 Mirror", "live": "🟠 Live, unreviewed", "validity_not_stated": "⚪ Validity not stated", "superseded": "⛔ Superseded (not current)", "expired": "⌛ Expired (not current)"}
ICON = {"pass": "✅", "fail": "❌", "unknown": "❔"}
EDITABLE = ["district", "block", "activity", "sector", "turnover_inr", "investment_inr", "employees", "entity_type",
            "founder_category", "years_operating", "is_new_unit", "udyam_registered", "gst_registered"]


def new_session() -> agent.AgentSession:
    return agent.AgentSession(records=RECORDS, blocks=BLOCKS, index=INDEX)


def esc(s) -> str:
    return html.escape(str(s), quote=False)


def render_profile(s: agent.AgentSession) -> str:
    p = s.profile
    rows = []
    for f in EDITABLE:
        v = getattr(p, f)
        prov = p.provenance.get(f)
        src = f" <small>({prov.source}{', confirmed' if prov.confirmed else ''}: “{esc(prov.evidence_span or '')}”)</small>" if prov else ""
        rows.append(f"- **{f}**: {'❔ unknown' if v is None else esc(v)}{src}")
    d = rules.derive(p, RECORDS, BLOCKS)
    rows.append(f"- *derived* enterprise_size: {d['enterprise_size'] or '❔'} · block_category: {d['block_category'] or '❔'}")
    return "### Company profile\n" + "\n".join(rows)


def render_record(rr) -> str:
    rec = BY_ID.get(rr.record_id)
    out = [f"#### {esc(rr.title)}  <small>{' · '.join(BADGE[b] for b in rr.badges if b != 'superseded')}</small>"]
    if rec and rec.superseded_by and rec.superseded_by in BY_ID:
        succ = BY_ID[rec.superseded_by]
        d = date.fromisoformat(succ.valid_from) if succ.valid_from else None
        name = succ.title.split(" (")[0].replace(",", "")
        when = f" ({d.day} {d:%B %Y})" if d else ""
        out.append(f"⛔ **Superseded by {esc(name)}{when}**\n\n> “{esc(rec.superseded_quote)}”")
    if rec and rec.benefit:
        out.append(f"> “{esc(rec.benefit.quote)}”\n\n{esc(rec.benefit.text)}")
    for c in rr.conditions:
        out.append(f"- {ICON[c.state]} `{c.field} {c.op} {c.value if c.value is not None else ''}` (you: {esc(c.actual)}) — “{esc(c.quote)}”")
    if rec and rec.sources:
        out.append(f"<small>Source: {esc(rec.sources[0].url)}</small>")
    return "\n".join(out)


def render_match(m) -> str:
    if m is None:
        return ""
    parts = []
    for name, label in [("eligible", "✅ Eligible"), ("near_miss", "🎯 One step away"), ("possibly", "❔ Possibly eligible (answer the ❔ fields)"),
                        ("not_eligible", "❌ Not eligible"), ("expired", "⌛ Expired")]:
        items = getattr(m, name)
        if items:
            parts.append(f"## {label} ({len(items)})\n" + "\n\n".join(render_record(r) for r in items))
    if m.unlocks:
        parts.append("## 🔓 Unlocks\n" + "\n".join(f"- **{esc(u.action)}** → {len(u.record_ids)} scheme(s): {', '.join(BY_ID[i].title for i in u.record_ids if i in BY_ID)}" for u in m.unlocks))
    radar = [x for x in m.radar if x.status in ("applies", "near", "unknown")]
    if radar:
        parts.append("## 📡 Rules & thresholds\n" + "\n".join(
            f"- **{x.status.upper()}** `{x.field}` limit {x.limit:,.0f} (you: {x.actual if x.actual is not None else '❔'})"
            f"{f', distance {x.distance:,.0f}' if x.distance is not None and x.status == 'near' else ''} — {esc(x.consequence_plain)}\n  > “{esc(x.quote)}”" for x in radar))
    if m.also_check:
        parts.append("## 🔎 Also check (not modelled by the rules)\n" + "\n".join(f"- {esc(t.text)} — “{esc(t.quote)}”" for t in m.also_check))
    return "\n\n".join(parts) or "No matching records."


def render_answer(r) -> str:
    if r.refused:
        return f"🚫 **Refused.** {esc(r.reason or '')}"
    out = []
    if r.pending_question:
        out.append(f"❓ **The agent needs to know:** {esc(r.pending_question)}")
    for c in r.claims:
        live = f" · fetched {esc(c.fetched_at)}" if c.badge == "live" else ""
        out.append(f"> “{esc(c.quote)}”\n\n{esc(c.text)}  \n<small>{BADGE.get(c.badge, '')} · {esc(c.source_url)}{live}</small>")
    if r.answer_text:
        out.append(f"**{esc(r.answer_text)}**")
    if r.related:
        out.append("**Related, but doesn't answer your question:**")
        for c in r.related:
            out.append(f"> “{esc(c.quote)}”\n\n<small>{BADGE.get(c.badge, '')} · {esc(c.source_url)}</small>")
    for u in r.profile_updates:
        out.append(f"🧾 Profile update **{u.field} = {esc(u.value)}** → *{u.action}* (from: “{esc(u.evidence_span)}”)")
    if r.eligibility:
        out.append("### Rule engine result (deterministic, not the LLM)\n" + render_match(r.eligibility))

    return "\n\n".join(out)


def render_trace(r) -> str:
    lines = []
    for e in r.trace:
        d = e.detail
        if e.kind == "tool_call":
            lines.append(f"- R{e.round} 🔧 `{e.name}({esc(d.get('arguments'))})`")
        elif e.kind == "verify":
            lines += [f"- R{e.round} ✅ kept: {esc(t)}" for t in d.get("kept", [])]
            lines += [f"- R{e.round} ❌ dropped: {esc(x['text'])} — *{esc(x['reason'])}*" for x in d.get("dropped", [])]
        else:
            lines.append(f"- R{e.round} {e.kind} {esc(e.name or '')} {esc(d)}")
    return "\n".join(lines)


# ---- handlers (pure functions of per-user state) ----
def on_describe(text, s):
    s = s or new_session()
    try:
        p, _, unknown = intake.intake(text, s.llm_session)
    except Exception as e:  # LLM down: user can still fill the form
        gr.Warning(f"Could not read the description ({type(e).__name__}); please fill the form.")
        p, unknown = s.profile, []
    s.profile = p
    return (s, render_profile(s), *[_form_value(p, f) for f in EDITABLE])


def _form_value(p: Profile, f):
    v = getattr(p, f)
    return ", ".join(v) if isinstance(v, list) else ("" if v is None else str(v))


def on_confirm(s, *values):
    s = s or new_session()
    p = s.profile
    for f, v in zip(EDITABLE, values):
        v = (v or "").strip() if isinstance(v, str) else v
        if v in ("", None):
            continue
        try:
            p = profile_store.confirm(p, f, profile_store.coerce(f, v))
        except ValueError as e:
            gr.Warning(f"{f}: {e}")
    s.profile = p
    return s, render_profile(s), render_match(rules.match(p, RECORDS, BLOCKS))


def on_ask(q, s):
    s = s or new_session()
    if not (q or "").strip():
        return s, "", "", render_profile(s), gr.update()
    try:
        r = chat_router.answer(s, q)
    except Exception as e:  # no provider reachable / quota: never show an unverified answer
        return s, f"⚠️ The research model is unavailable right now ({type(e).__name__}). Eligibility results above still work: they need no LLM.", "", render_profile(s), gr.update()
    m = rules.match(s.profile, RECORDS, BLOCKS) if any(u.action == "applied" for u in r.profile_updates) else None
    return s, render_answer(r), render_trace(r), render_profile(s), (render_match(m) if m else gr.update())


def on_undo(s):
    s = s or new_session()
    if s.last_updates:
        s.profile = profile_store.undo(s.profile, s.last_updates.pop())
    return s, render_profile(s), render_match(rules.match(s.profile, RECORDS, BLOCKS))


with gr.Blocks(title="project R · Haryana scheme research agent") as demo:
    state = gr.State(None)
    gr.Markdown("# project R · Haryana business schemes research agent\n"
                "Every fact shows its official source and badge, quoted word for word. If it can't be verified, it isn't shown. "
                "**Not legal or tax advice. Don't enter names, PAN, GSTIN or Aadhaar.**")
    with gr.Row():
        with gr.Column(scale=1, min_width=320):
            profile_md = gr.Markdown(render_profile(new_session()))
            undo_btn = gr.Button("↩ Undo last chat update", size="sm")
        with gr.Column(scale=3):
            desc = gr.Textbox(label="1 · Describe your business", lines=4, value=os.getenv("HERO_TEXT", ""),
                              placeholder="e.g. I run a pickle processing unit in Assandh block, Karnal. I am a woman, sole proprietor, turnover about 35 lakh…")
            fill_btn = gr.Button("Fill my profile", variant="primary")
            with gr.Accordion("2 · Confirm your profile (edit anything)", open=True):
                with gr.Row():
                    fields = [gr.Textbox(label=f, scale=1, min_width=150) for f in EDITABLE]
                confirm_btn = gr.Button("Confirm & check eligibility", variant="primary")
            results_md = gr.Markdown()
            gr.Markdown("### 3 · Ask the research agent")
            q = gr.Textbox(label="Question", placeholder="e.g. What does PM-FME give a micro food processor? · We now have 12 employees, anything new?")
            ask_btn = gr.Button("Ask", variant="primary")
            answer_md = gr.Markdown()
            with gr.Accordion("Trace: every tool call, round, kept/dropped claim", open=False):
                trace_md = gr.Markdown()

    fill_btn.click(on_describe, [desc, state], [state, profile_md, *fields])
    confirm_btn.click(on_confirm, [state, *fields], [state, profile_md, results_md])
    ask_btn.click(on_ask, [q, state], [state, answer_md, trace_md, profile_md, results_md])
    q.submit(on_ask, [q, state], [state, answer_md, trace_md, profile_md, results_md])
    undo_btn.click(on_undo, [state], [state, profile_md, results_md])

if __name__ == "__main__":
    demo.launch(server_name=os.getenv("HOST", "127.0.0.1"), server_port=int(os.getenv("PORT", "7860")))  # Render sets PORT; HOST=0.0.0.0 there only
