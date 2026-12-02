"""project R: Haryana business schemes research agent (RTY Buildathon #2, roadtoycmu). Chat-first UI (T15).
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


def new_state() -> chat_ui.ChatState:
    return chat_ui.ChatState(session=agent.AgentSession(records=RECORDS, blocks=BLOCKS, index=INDEX))


def on_send(message, state):
    state = state or new_state()
    if not (message or "").strip():
        return state, state.history, chat_ui.render_profile(state.session.profile), "", gr.update()
    state.history.append({"role": "user", "content": message})
    try:
        reply = chat_ui.respond(state, message)
    except Exception as e:  # no provider reachable / quota: never show an unverified answer
        reply = f"⚠️ The research model is unavailable right now ({type(e).__name__}). Try again in a minute."
    state.history.append({"role": "assistant", "content": reply})
    return state, state.history, chat_ui.render_profile(state.session.profile), "", gr.update(visible=False)


def on_undo(state):
    state = state or new_state()
    chat_ui.undo_last(state)
    return state, chat_ui.render_profile(state.session.profile)


with gr.Blocks(title="project R · Haryana business schemes & rules") as demo:
    state = gr.State(None)
    gr.Markdown("# project R · Haryana business schemes & rules\n"
                "Every fact comes with the government's own words and a numbered official source. If I can't verify it, I say so. "
                "Not legal or tax advice.")
    with gr.Row():
        with gr.Column(scale=4):
            with gr.Row(visible=True) as starters:
                starter_btns = [gr.Button(s, size="sm") for s in chat_ui.STARTERS]
            chat = gr.Chatbot(height=560, label="Chat")
            with gr.Row():
                box = gr.Textbox(placeholder="Ask about Haryana business schemes, GST, Udyam…", show_label=False, scale=8)
                send = gr.Button("Send", variant="primary", scale=1)
            gr.Markdown(f"<small>{chat_ui.privacy_line()}</small>")
        with gr.Column(scale=1, min_width=260):
            profile_md = gr.Markdown(chat_ui.render_profile(new_state().session.profile))
            undo = gr.Button("↩ Undo last change", size="sm")

    outs = [state, chat, profile_md, box, starters]
    send.click(on_send, [box, state], outs)
    box.submit(on_send, [box, state], outs)
    for b, text in zip(starter_btns, chat_ui.STARTERS):
        b.click(lambda s, t=text: on_send(t, s), [state], outs)
    undo.click(on_undo, [state], [state, profile_md])

if __name__ == "__main__":
    demo.launch(server_name=os.getenv("HOST", "127.0.0.1"), server_port=int(os.getenv("PORT", "7860")))
