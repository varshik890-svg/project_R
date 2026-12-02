"""project R: Haryana business schemes research agent (RTY Buildathon #2, roadtoycmu). Chat-first UI (T15), restyled (T16).
Run: uv run python app.py"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))  # hosted runs start app.py without installing the package
os.chdir(Path(__file__).parent)  # data/ and sources/ are relative paths

import gradio as gr

from harness import agent, chat_ui, loader
from harness.retrieve import build_index

RECORDS = loader.load_records()
BLOCKS = loader.load_blocks()
INDEX = build_index(RECORDS)  # read-only and shared; all user state lives in gr.State
print(f"[project R] providers={__import__('harness.llm').llm.available_providers()} records={len(RECORDS)} blocks={len(BLOCKS)}", flush=True)  # no secrets

STARTER_ICONS = ["🧭", "🏭", "🧾", "🫙"]  # presentation only; the text sent is chat_ui.STARTERS


def new_state() -> chat_ui.ChatState:
    return chat_ui.ChatState(session=agent.AgentSession(records=RECORDS, blocks=BLOCKS, index=INDEX))


def on_send(message, state):
    state = state or new_state()
    if not (message or "").strip():
        return state, gr.update(), chat_ui.render_profile(state.session.profile), "", gr.update(), gr.update()
    state.history.append({"role": "user", "content": message})
    try:
        reply = chat_ui.respond(state, message)
    except Exception as e:  # no provider reachable / quota: never show an unverified answer
        reply = f"⚠️ The research model is unavailable right now ({type(e).__name__}). Try again in a minute."
    state.history.append({"role": "assistant", "content": reply})
    return (state, gr.update(value=state.history, visible=True), chat_ui.render_profile(state.session.profile), "",
            gr.update(visible=False), gr.update(visible=False))


def on_new_chat():
    s = new_state()
    return (s, gr.update(value=[], visible=False), chat_ui.render_profile(s.session.profile), "",
            gr.update(visible=True), gr.update(visible=True))


def on_undo(state):
    state = state or new_state()
    chat_ui.undo_last(state)
    return state, chat_ui.render_profile(state.session.profile)


HEAD = ('<link rel="preconnect" href="https://fonts.googleapis.com">'
        '<link href="https://fonts.googleapis.com/css2?family=Figtree:wght@300;400;500;600&display=swap" rel="stylesheet">')

JS = "() => { document.documentElement.classList.add('dark'); document.body.classList.add('dark'); }"  # always dark

CSS = """
:root, .dark {
  --pr-page: #0f1115; --pr-side: #16181e; --pr-surface: #1e2129; --pr-surface-2: #262a33;
  --pr-text: #e7e9ee; --pr-muted: #9ba1ad; --pr-line: #2a2e37; --pr-wheat: #d9b45f; --pr-glow: #1d2d63;
}
body, gradio-app, .gradio-container { background: var(--pr-page) !important; color: var(--pr-text);
  font-family: 'Figtree', system-ui, sans-serif !important; }
.gradio-container { max-width: none !important; padding: 0 !important; margin: 0 !important; }
footer { display: none !important; }
#shell { gap: 0 !important; min-height: 100vh; flex-wrap: nowrap !important; }

/* sidebar */
#side { background: var(--pr-side); border-right: 1px solid var(--pr-line); padding: 18px 14px !important;
  min-height: 100vh; gap: 10px !important; flex: 0 0 290px !important; max-width: 290px; }
#brand { font-size: 19px; font-weight: 500; padding: 2px 8px 10px; color: var(--pr-text); }
#brand .dot { display: inline-block; width: 11px; height: 11px; border-radius: 50%; background: var(--pr-wheat);
  margin-right: 10px; box-shadow: 0 0 14px rgba(217,180,95,.55); vertical-align: 1px; }
#newchat { justify-content: flex-start !important; background: var(--pr-surface) !important; border: 0 !important;
  color: var(--pr-text) !important; border-radius: 999px !important; font-weight: 500 !important; padding: 10px 16px !important; }
#newchat:hover { background: var(--pr-surface-2) !important; }
#profile { font-size: 14px; color: var(--pr-muted); padding: 6px 8px; }
#profile h1, #profile h2, #profile h3, #profile strong { color: var(--pr-text); font-size: 14px; font-weight: 600; }
#undo { background: transparent !important; border: 1px solid var(--pr-line) !important; color: var(--pr-muted) !important;
  border-radius: 999px !important; font-size: 13px !important; }
#privacy { margin-top: auto; font-size: 12px; line-height: 1.5; color: var(--pr-muted); padding: 8px; }
#privacy p { font-size: 12px !important; color: var(--pr-muted) !important; }

/* main area with the soft glow */
#main { padding: 0 28px 18px !important; min-height: 100vh;
  background: radial-gradient(ellipse 55% 45% at 50% 46%, var(--pr-glow) 0%, rgba(29,45,99,.35) 40%, transparent 75%) !important; }
#main > * { width: 100%; max-width: 820px; margin-left: auto !important; margin-right: auto !important; }
#hero { margin-top: 28vh !important; text-align: center; }
#hero h1 { font-size: 40px; font-weight: 300; letter-spacing: -.01em; color: var(--pr-text); margin: 0 0 26px; }

/* composer pill */
#composer { background: var(--pr-surface) !important; border-radius: 30px !important; padding: 8px 8px 8px 22px !important;
  border: 1px solid var(--pr-line) !important; align-items: center !important; gap: 6px !important; flex-wrap: nowrap !important;
  box-shadow: 0 8px 30px rgba(0,0,0,.35); }
#composer:focus-within { border-color: #3a4152 !important; }
#box, #box > *, #box textarea { background: transparent !important; border: 0 !important; box-shadow: none !important; }
#box textarea { color: var(--pr-text) !important; font-size: 16px !important; padding: 10px 0 !important; }
#box textarea::placeholder { color: var(--pr-muted); }
#send { flex: 0 0 42px !important; min-width: 42px !important; max-width: 42px; height: 42px; border-radius: 50% !important;
  background: var(--pr-text) !important; color: var(--pr-page) !important; border: 0 !important; font-size: 18px !important; padding: 0 !important; }

/* starters: quiet text rows */
#starters { gap: 2px !important; margin-top: 22px !important; padding: 0 12px; background: transparent !important; }
#starters button { justify-content: flex-start !important; text-align: left !important; background: transparent !important;
  border: 0 !important; box-shadow: none !important; color: var(--pr-text) !important; font-size: 15px !important;
  font-weight: 400 !important; padding: 10px 14px !important; border-radius: 12px !important; }
#starters button:hover { background: rgba(255,255,255,.05) !important; }

/* conversation */
#chat { background: transparent !important; border: 0 !important; margin-top: 18px !important; }
#chat .bubble-wrap, #chat > div { background: transparent !important; border: 0 !important; }
#chat .message-row { background: transparent !important; border: 0 !important; }
#chat .user-row .message, #chat .message.user { background: var(--pr-surface-2) !important; border: 0 !important;
  border-radius: 22px !important; padding: 10px 18px !important; color: var(--pr-text) !important; max-width: 70%; }
#chat .bot-row .message, #chat .message.bot { background: transparent !important; border: 0 !important; box-shadow: none !important;
  color: var(--pr-text) !important; font-size: 15.5px; line-height: 1.65; max-width: 100% !important; }
#chat .avatar-container { display: none !important; }
#chat details { background: var(--pr-side); border: 1px solid var(--pr-line); border-radius: 12px; padding: 8px 14px; margin: 8px 0; }
#chat summary { cursor: pointer; color: var(--pr-text); font-weight: 500; }
#chat blockquote { border-left: 3px solid var(--pr-wheat); color: #cfd3da; margin: 6px 0; padding-left: 12px; }
#chat a { color: #9cbcff; }
#note { text-align: center; font-size: 12px; color: var(--pr-muted); margin-top: 8px !important; }
#note p { font-size: 12px !important; color: var(--pr-muted) !important; }
"""

THEME = gr.themes.Base(font=[gr.themes.GoogleFont("Figtree"), "system-ui", "sans-serif"]).set(
    body_background_fill="#0f1115", body_background_fill_dark="#0f1115",
    body_text_color="#e7e9ee", body_text_color_dark="#e7e9ee",
    body_text_color_subdued="#9ba1ad", body_text_color_subdued_dark="#9ba1ad",
    block_background_fill="transparent", block_background_fill_dark="transparent",
    background_fill_primary="#0f1115", background_fill_primary_dark="#0f1115",
    background_fill_secondary="#16181e", background_fill_secondary_dark="#16181e",
    input_background_fill="transparent", input_background_fill_dark="transparent",
    border_color_primary="#2a2e37", border_color_primary_dark="#2a2e37",
)

with gr.Blocks(title="project R · Haryana business schemes & rules") as demo:
    state = gr.State(None)
    with gr.Row(elem_id="shell", equal_height=False):
        with gr.Column(elem_id="side", scale=0, min_width=290):
            gr.HTML('<div id="brand"><span class="dot"></span>project R</div>')
            newchat = gr.Button("＋  New chat", elem_id="newchat")
            profile_md = gr.Markdown(chat_ui.render_profile(new_state().session.profile), elem_id="profile")
            undo = gr.Button("↩ Undo last change", elem_id="undo", size="sm")
            gr.Markdown(chat_ui.privacy_line(), elem_id="privacy")
        with gr.Column(elem_id="main", scale=1):
            hero = gr.HTML("<h1>What can your business get in Haryana?</h1>", elem_id="hero")
            chat = gr.Chatbot(elem_id="chat", show_label=False, height="72vh", visible=False, buttons=[])
            with gr.Row(elem_id="composer"):
                box = gr.Textbox(placeholder="Ask about Haryana schemes, GST, Udyam…", show_label=False, container=False,
                                 scale=1, lines=1, max_lines=6, elem_id="box")
                send = gr.Button("↑", elem_id="send", scale=0, min_width=42)
            with gr.Column(elem_id="starters") as starters:
                starter_btns = [gr.Button(f"{icon}   {s}") for icon, s in zip(STARTER_ICONS, chat_ui.STARTERS)]
            gr.Markdown("Answers quote official sources only. Not legal or tax advice.", elem_id="note")

    outs = [state, chat, profile_md, box, starters, hero]
    send.click(on_send, [box, state], outs)
    box.submit(on_send, [box, state], outs)
    for b, text in zip(starter_btns, chat_ui.STARTERS):
        b.click(lambda s, t=text: on_send(t, s), [state], outs)
    newchat.click(on_new_chat, None, outs)
    undo.click(on_undo, [state], [state, profile_md])

if __name__ == "__main__":
    demo.launch(server_name=os.getenv("HOST", "127.0.0.1"), server_port=int(os.getenv("PORT", "7860")),
                theme=THEME, css=CSS, head=HEAD, js=JS, footer_links=[])
