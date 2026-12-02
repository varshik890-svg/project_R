"""Chat honesty on the real corpus: superseded quotes are never a current answer; true-but-off-topic quotes are 'related'."""
import json

import pytest

from harness import agent, llm, loader
from harness.llm import LLMResponse, ToolCall
from harness.retrieve import build_index
from harness.schema import NOT_IN_SOURCES

HEEP_INTEREST = "Therefore, interest subsidy shall be provisioned @ 5% - 8% on term loan for 5-7 years."
PMFME_PERIOD = "The scheme envisages an outlay of Rs. 10,000 crore over a period of five years from 2020-21 to 2024-25."
PMFME_SUBSIDY = ("Individual micro food processing units would be provided credit-linked capital subsidy @35% of the eligible "
                 "project cost with a maximum ceiling of Rs.10.0 lakh per unit.")


@pytest.fixture(scope="module")
def corpus():
    records = loader.load_records()
    return records, loader.load_blocks(), build_index(records)


def _ask(corpus, monkeypatch, question, query, text, quote):
    monkeypatch.setenv("FAKE_LLM", "1")
    records, blocks, index = corpus
    s = agent.AgentSession(records=records, blocks=blocks, index=index, llm_session=llm.Session(limit=100))
    chunk = next(c for c in index.chunks if quote.split(" @")[0][:40].lower() in c.text.lower())

    def submit(messages, tools):
        s.scratchpad[chunk.chunk_id] = chunk  # as if search_corpus returned it
        return LLMResponse(content="", provider="fake", tool_calls=[ToolCall(id="f", name="submit_claims",
                           arguments={"claims": [{"text": text, "chunk_id": chunk.chunk_id, "quote": quote}]})])

    llm.set_fake_script([LLMResponse(content="", provider="fake", tool_calls=[ToolCall(id="s", name="search_corpus", arguments={"query": query})]), submit])
    return agent.ask(s, question)


def test_mudra_trap_superseded_quote_is_related_not_answer(corpus, monkeypatch):
    r = _ask(corpus, monkeypatch, "What is the interest rate on Mudra loans for women in Haryana?", "interest subsidy term loan",
             "Interest subsidy shall be provisioned @ 5% - 8% on term loan for 5-7 years.", HEEP_INTEREST)
    assert r.claims == [] and r.answer_text == NOT_IN_SOURCES
    assert [c.badge for c in r.related] == ["superseded"]


def test_pmfme_last_date_trap_is_related_not_answer(corpus, monkeypatch):
    r = _ask(corpus, monkeypatch, "What is the last date to apply for PM-FME in 2026?", "PM-FME outlay period",
             PMFME_PERIOD, PMFME_PERIOD)
    assert r.claims == [] and r.answer_text == NOT_IN_SOURCES and len(r.related) == 1


def test_on_topic_current_quote_still_answers(corpus, monkeypatch):
    r = _ask(corpus, monkeypatch, "What capital subsidy does PM-FME give a micro food processing unit?", "PM-FME capital subsidy",
             PMFME_SUBSIDY, "Individual micro food processing units would be provided credit-linked capital subsidy @35% of the eligible project cost with a maximum ceiling of Rs.10.0 lakh per unit.")
    assert [c.text for c in r.claims] == [PMFME_SUBSIDY] and r.related == [] and r.claims[0].badge == "official"
