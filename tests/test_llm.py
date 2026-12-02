import json

import pytest
from pydantic import BaseModel

from harness import llm
from harness.llm import LLMResponse, ToolCall


@pytest.fixture(autouse=True)
def _env(tmp_path, monkeypatch):
    monkeypatch.setattr(llm, "LOG_PATH", tmp_path / "logs" / "llm.jsonl")
    monkeypatch.setattr(llm, "CACHE_PATH", tmp_path / ".demo_cache" / "llm.json")
    monkeypatch.setenv("DEMO_CACHE", "off")
    monkeypatch.delenv("FAKE_LLM", raising=False)
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    llm.set_fake_script([])


@pytest.mark.parametrize("raw,tag", [
    ("PAN ABCDE1234F here", "[PAN]"),
    ("GSTIN 06ABCDE1234F1Z5 here", "[GSTIN]"),
    ("Aadhaar 2345 6789 0123 here", "[AADHAAR]"),
    ("Aadhaar 234567890123 here", "[AADHAAR]"),
    ("call +91 98765 43210 now", "[PHONE]"),
    ("call 09876-543210 now", "[PHONE]"),
    ("call 9876543210 now", "[PHONE]"),
    ("mail a.b+x@example.co.in now", "[EMAIL]"),
    ("udyam UDYAM-HR-05-0012345 here", "[UDYAM]"),
    ("udyam udyam-hr-05-0012345 here", "[UDYAM]"),
])
def test_scrub_kinds(raw, tag):
    out = llm.scrub(raw)
    assert out.count(tag) == 1 and out.count("[") == 1
    assert not any(c.isdigit() for c in out.replace("+91", ""))  # nothing of the identifier left


def test_gstin_not_left_as_pan():
    assert llm.scrub("06ABCDE1234F1Z5") == "[GSTIN]"


@pytest.mark.parametrize("text", [
    "investment ₹3500000 and turnover 4000000", "₹35,00,000 limit", "in 2024 and 2025-26",
    "₹ 40,00,000 up to 2030", "₹9876543210 crore-ish",
])
def test_scrub_leaves_amounts_and_years(text):
    assert llm.scrub(text) == text


def test_fake_scripted_tool_call_round_trip(monkeypatch):
    monkeypatch.setenv("FAKE_LLM", "1")
    seen = {}

    def second(messages, tools):
        seen["last"] = messages[-1]
        return LLMResponse("done", [], "fake")

    llm.set_fake_script([LLMResponse("", [ToolCall("c1", "search", {"q": "pmegp"})], "fake"), second])
    tools = [{"type": "function", "function": {"name": "search", "parameters": {"type": "object"}}}]
    r1 = llm.chat([{"role": "user", "content": "find schemes"}], tools=tools)
    assert r1.tool_calls[0].name == "search" and r1.tool_calls[0].arguments == {"q": "pmegp"}
    msgs = [{"role": "user", "content": "find schemes"},
            {"role": "assistant", "content": "", "tool_calls": [{"id": "c1", "type": "function",
             "function": {"name": "search", "arguments": json.dumps({"q": "pmegp"})}}]},
            {"role": "tool", "tool_call_id": "c1", "content": "result for ABCDE1234F"}]
    r2 = llm.chat(msgs, tools=tools)
    assert r2.content == "done" and seen["last"]["content"] == "result for [PAN]"
    assert llm.chat([{"role": "user", "content": "x"}]).content == '{"claims": []}'  # empty queue default


def test_messages_scrubbed_before_provider(monkeypatch):
    got = []
    monkeypatch.setattr(llm, "_call", lambda p, m, t: got.append(m) or LLMResponse("ok", [], p))
    llm.chat([{"role": "user", "content": "my PAN ABCDE1234F, mail me@x.com, ph 9876543210"}])
    sent = json.dumps(got[0])
    assert "ABCDE1234F" not in sent and "me@x.com" not in sent and "9876543210" not in sent


def _groq_fails(p, m, t):
    if p == "groq":
        raise TimeoutError("groq down")
    return LLMResponse("from ollama", [], p)


def test_fallback_groq_to_ollama(monkeypatch):
    monkeypatch.setattr(llm, "_call", _groq_fails)
    assert llm.chat([{"role": "user", "content": "hi"}]).provider == "ollama"


def test_pin_provider_raises_instead_of_fallback(monkeypatch):
    monkeypatch.setattr(llm, "_call", _groq_fails)
    with pytest.raises(llm.LLMError):
        llm.chat([{"role": "user", "content": "hi"}], pin_provider="groq")


def test_pin_groq_without_key_raises(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY")
    assert llm.available_providers() == ["ollama"]
    with pytest.raises(llm.LLMError):
        llm.chat([{"role": "user", "content": "hi"}], pin_provider="groq")


class Out(BaseModel):
    n: int


def test_json_schema_repair_retry(monkeypatch):
    monkeypatch.setenv("FAKE_LLM", "1")
    seen = []

    def fixed(messages, tools):
        seen.append(messages[-1]["content"])
        return LLMResponse('```json\n{"n": 3}\n```', [], "fake")

    llm.set_fake_script([LLMResponse('{"n": "three"}', [], "fake"), fixed])
    r = llm.chat([{"role": "user", "content": "count"}], json_schema=Out)
    assert r.parsed == Out(n=3) and "validation" in seen[0]

    llm.set_fake_script([LLMResponse("nope", [], "fake"), LLMResponse('{"n": "x"}', [], "fake")])
    with pytest.raises(llm.SchemaError):
        llm.chat([{"role": "user", "content": "count"}], json_schema=Out)


def test_session_limit(monkeypatch):
    monkeypatch.setenv("FAKE_LLM", "1")
    s = llm.Session(limit=2)
    llm.chat([{"role": "user", "content": "a"}], session=s)
    llm.chat([{"role": "user", "content": "b"}], session=s)
    with pytest.raises(llm.SessionLimit):
        llm.chat([{"role": "user", "content": "c"}], session=s)
    ex = llm.Session(limit=0, exempt=True)
    llm.chat([{"role": "user", "content": "d"}], session=ex)


def test_log_has_no_raw_pan(monkeypatch):
    monkeypatch.setattr(llm, "_call", lambda p, m, t: LLMResponse("ok", [], p))
    llm.log("note", user={"pan": "ABCDE1234F", "list": ["GSTIN 06ABCDE1234F1Z5"]})
    llm.chat([{"role": "user", "content": "ABCDE1234F"}])
    text = llm.LOG_PATH.read_text(encoding="utf-8")
    assert "ABCDE1234F" not in text and "[PAN]" in text and "llm_call" in text


def test_demo_cache_record_then_replay(monkeypatch):
    monkeypatch.setattr(llm, "_call", lambda p, m, t: LLMResponse("live", [ToolCall("1", "f", {"a": 1})], p))
    monkeypatch.setenv("DEMO_CACHE", "record")
    llm.chat([{"role": "user", "content": "q"}])
    monkeypatch.setattr(llm, "_call", lambda p, m, t: pytest.fail("should replay"))
    monkeypatch.setenv("DEMO_CACHE", "replay")
    r = llm.chat([{"role": "user", "content": "q"}])
    assert r.cached and r.content == "live" and r.tool_calls[0].arguments == {"a": 1}


def test_bad_tool_arguments_dropped(monkeypatch):
    from types import SimpleNamespace as NS

    def tc(i, args):
        return NS(id=i, function=NS(name="f", arguments=args))

    msg = NS(content=None, tool_calls=[tc("1", "{bad"), tc("2", '{"ok": true}')])
    fake_client = NS(chat=NS(completions=NS(create=lambda **kw: NS(choices=[NS(message=msg)]))))
    monkeypatch.setattr(llm, "OpenAI", lambda **kw: fake_client)
    r = llm._call("ollama", [{"role": "user", "content": "x"}], None)
    assert [c.id for c in r.tool_calls] == ["2"]
    assert "bad_tool_args" in llm.LOG_PATH.read_text(encoding="utf-8")


def test_pasted_key_whitespace_and_quotes_are_cleaned(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", ' "gsk_abc123"\n')
    assert llm._config("groq")[1] == "gsk_abc123"


def test_no_ollama_on_render(monkeypatch):
    monkeypatch.setenv("RENDER", "true")
    monkeypatch.setenv("GROQ_API_KEY", "k")
    assert llm.available_providers() == ["groq"]


def test_rate_limit_tries_sibling_groq_model_first(monkeypatch):
    class RateLimitError(Exception):
        pass
    seen = []

    def fake_call(provider, messages, tools, model=None):
        seen.append(model)
        if model is None:
            raise RateLimitError()
        return llm.LLMResponse(content="ok", tool_calls=[], provider=provider)

    monkeypatch.setenv("FAKE_LLM", "0")
    monkeypatch.setenv("GROQ_API_KEY", "k")
    monkeypatch.setenv("RENDER", "1")
    monkeypatch.delenv("PIN_PROVIDER", raising=False)
    monkeypatch.setattr(llm, "_call", fake_call)
    assert llm.chat([{"role": "user", "content": "hi"}]).content == "ok"
    assert seen == [None, "openai/gpt-oss-20b"]
