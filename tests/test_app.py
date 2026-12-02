"""T15 chat-first UI: behaviour on the real corpus with a scripted (fake) LLM."""
import json

import pytest

from harness import chat_ui, llm
from harness.llm import LLMResponse, ToolCall

PMFME_Q = ("Individual micro food processing units would be provided credit-linked capital subsidy @35% of the eligible project "
           "cost with a maximum ceiling of Rs.10.0 lakh per unit.")


@pytest.fixture
def app_mod(monkeypatch):
    monkeypatch.setenv("FAKE_LLM", "1")
    import app
    return app


def _submit_pmfme(state):
    def fn(messages, tools):
        cid = next(k for k, c in state.session.scratchpad.items() if "credit-linked capital" in c.text)
        return LLMResponse(content="", provider="fake", tool_calls=[ToolCall(id="f", name="submit_claims", arguments={
            "claims": [{"text": PMFME_Q, "chunk_id": cid, "quote": "4.1 " + PMFME_Q}]})])
    return fn


def test_page_builds_with_starters_and_privacy(app_mod):
    assert len(chat_ui.STARTERS) == 4 and app_mod.demo is not None
    assert "Nothing yet. I learn from what you tell me." in chat_ui.render_profile(app_mod.new_state().session.profile)


def test_simple_question_answers_without_follow_up(app_mod):
    st = app_mod.new_state()
    llm.set_fake_script([LLMResponse(content="", provider="fake", tool_calls=[ToolCall(id="s", name="search_corpus",
                                                                                        arguments={"query": "PM-FME credit-linked capital subsidy individual micro food processing"})]),
                         _submit_pmfme(st)])
    reply = chat_ui.respond(st, "What does PM-FME give?")
    assert "To check this properly" not in reply and st.pending is None
    assert "[1]" in reply and "**Sources**" in reply and chat_ui.facts_cited_ok(reply)


def test_eligibility_on_empty_profile_asks_at_most_three_then_results(app_mod):
    st = app_mod.new_state()
    first = chat_ui.respond(st, "What schemes can my business get?")
    assert "To check this properly" in first and 1 <= first.count("?") <= 3 and st.pending == "eligibility"
    reply = "It is an existing unit doing food processing with 6 employees."
    llm.set_fake_script([LLMResponse(provider="fake", tool_calls=[], content=json.dumps({"fields": [
        {"field": "is_new_unit", "value": False, "evidence_span": "existing unit"},
        {"field": "sector", "value": "food_processing", "evidence_span": "food processing"},
        {"field": "employees", "value": 6, "evidence_span": "6 employees"}]}))])
    second = chat_ui.respond(st, reply)
    assert "To check this properly" not in second and "one step away" in second and st.pending is None
    assert "**Sources**" in second and chat_ui.facts_cited_ok(second)
    assert st.session.profile.employees == 6


def test_women_workers_do_not_set_founder_category(app_mod):
    st = app_mod.new_state()
    msg = "I make pickles in Assandh, Karnal with 4 women workers, sales about 3 lakh a month. What can I get?"
    llm.set_fake_script([LLMResponse(provider="fake", tool_calls=[], content=json.dumps({"fields": [
        {"field": "founder_category", "value": "women", "evidence_span": "4 women workers"},
        {"field": "district", "value": "Karnal", "evidence_span": "Karnal"}]}))])
    chat_ui.respond(st, msg)
    assert st.session.profile.founder_category is None and st.session.profile.district == "Karnal"


def test_privacy_line_variants(monkeypatch):
    monkeypatch.setattr(llm, "available_providers", lambda: ["groq", "ollama"])
    assert chat_ui.privacy_line() == chat_ui.PRIVACY_CLOUD
    monkeypatch.setattr(llm, "available_providers", lambda: ["ollama"])
    assert chat_ui.privacy_line() == "🔒 Runs entirely on your computer. Nothing is saved."


def test_two_sessions_do_not_share_state(app_mod):
    a, b = app_mod.new_state(), app_mod.new_state()
    llm.set_fake_script([LLMResponse(provider="fake", tool_calls=[], content=json.dumps({"fields": [
        {"field": "employees", "value": 6, "evidence_span": "6 employees"}]}))])
    app_mod.on_send("We have 6 employees.", a)
    assert a.session.profile.employees == 6 and b.session.profile.employees is None
    assert a.history and not b.history and a.session is not b.session


def test_refusal_and_sources_rule():
    assert chat_ui.facts_cited_ok("x [1]\n\n**Sources**\n1. [1] t · d · <https://a.gov.in> · checked 2026-12-02")
    assert not chat_ui.facts_cited_ok("x [2]\n\n**Sources**\n1. [1] t")


def test_simple_words_check_keeps_faithful_and_drops_invented():
    official = "credit-linked capital subsidy @35% of the eligible project cost with a maximum ceiling of Rs.10.0 lakh per unit under PM-FME"
    assert chat_ui.simple_check("PM-FME helps small food makers. The government pays 35% of the cost, up to ₹10 lakh.", official) is None
    assert chat_ui.simple_check("You get 2 lakh free.", official) is not None
    assert chat_ui.simple_check("PMEGP pays 35%.", official) is not None


def test_simple_words_dropped_when_llm_invents(app_mod):
    st = app_mod.new_state()
    llm.set_fake_script([LLMResponse(content="This scheme gives you 50 lakh for free, which is a lot of money.", provider="fake", tool_calls=[])])
    assert chat_ui.simple_words(st, ["maximum ceiling of Rs.10.0 lakh per unit"]) == ""
    llm.set_fake_script([LLMResponse(content="The government helps pay for your machine, up to 10 lakh rupees.", provider="fake", tool_calls=[])])
    assert "10 lakh" in chat_ui.simple_words(st, ["maximum ceiling of Rs.10.0 lakh per unit"])


def test_named_scheme_answers_from_its_own_record(app_mod):
    st = app_mod.new_state()
    llm.set_fake_script([LLMResponse(content="PM-FME is money the government gives food makers: 35% of the cost, up to Rs.10.0 lakh.", provider="fake", tool_calls=[])])
    out = chat_ui.respond(st, "What does PM-FME give?")
    assert "credit-linked" in out and "In simple words" in out and "**Sources**" in out and chat_ui.facts_cited_ok(out)
    assert "Not in my sources" not in out


def test_named_expired_scheme_is_flagged(app_mod):
    st = app_mod.new_state()
    rec = chat_ui.find_named_record(st, "what is heep-women-entrepreneurs")
    if rec is not None:
        out = chat_ui.scheme_card(st, "what is heep-women-entrepreneurs")
        assert "not current" in out


def test_gst_question_answers_with_the_rule(app_mod):
    st = app_mod.new_state()
    out = chat_ui.respond(st, "Do I need GST registration?")
    assert "40" in out and "**Sources**" in out and chat_ui.facts_cited_ok(out) and "gstcouncil" in out
