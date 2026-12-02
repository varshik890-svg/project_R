"""LLM client (ticket T4): Groq -> Ollama via the openai SDK, scrub() on every call and log,
tool calling, JSON-schema repair retry, per-session call limit, FAKE_LLM script, DEMO_CACHE."""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

LOG_PATH = Path("logs/llm.jsonl")
CACHE_PATH = Path(".demo_cache/llm.json")
TIMEOUT_S = 25

# Order matters: GSTIN contains a PAN; Udyam and email before the digit patterns.
_SCRUB = [
    (re.compile(r"\bUDYAM-[A-Z]{2}-\d{2}-\d{7}\b", re.I), "[UDYAM]"),
    (re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "[EMAIL]"),
    (re.compile(r"\b\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]\b"), "[GSTIN]"),
    (re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b"), "[PAN]"),
    (re.compile(r"(?<![\d₹])[2-9]\d{3}(?:[ -]?\d{4}){2}(?!\d)"), "[AADHAAR]"),
    # shortcut: a bare 10-digit ₹ figure starting 6-9 without a ₹ sign would be scrubbed; fine for logs/prompts.
    (re.compile(r"(?<![\w₹+])(?<!₹ )(?:\+91[ -]?|0)?[6-9](?:[ -]?\d){9}(?!\d)"), "[PHONE]"),
]


def scrub(text: str) -> str:
    for pat, repl in _SCRUB:
        text = pat.sub(repl, text)
    return text


def _scrub_obj(obj: Any) -> Any:
    if isinstance(obj, str):
        return scrub(obj)
    if isinstance(obj, dict):
        return {k: _scrub_obj(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_scrub_obj(v) for v in obj]
    return obj


def log(event: str, **fields: Any) -> None:
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    rec = _scrub_obj({"ts": time.time(), "event": event, **fields})
    with LOG_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict


@dataclass
class LLMResponse:
    content: str
    tool_calls: list[ToolCall]
    provider: str
    cached: bool = False
    parsed: Any = None  # the validated pydantic object when chat(json_schema=...) is used


class LLMError(RuntimeError):
    pass


class SessionLimit(LLMError):
    pass


class SchemaError(LLMError):
    pass


@dataclass
class Session:
    calls: int = 0
    limit: int = field(default_factory=lambda: int(os.getenv("SESSION_CALL_LIMIT", "20")))
    exempt: bool = False

    def tick(self) -> None:
        if not self.exempt and self.calls >= self.limit:
            raise SessionLimit(f"session call limit {self.limit} reached")
        self.calls += 1


# ---- providers ----
def _clean(v: str | None) -> str:
    """Pasted secrets often carry a newline, spaces or quotes; httpx rejects them as an illegal header (APIConnectionError)."""
    return (v or "").strip().strip("'\"").strip()


def _config(provider: str) -> tuple[str, str, str]:
    if provider == "groq":
        return ("https://api.groq.com/openai/v1", _clean(os.getenv("GROQ_API_KEY")),
                _clean(os.getenv("GROQ_MODEL")) or "openai/gpt-oss-120b")
    return (os.getenv("OLLAMA_BASE_URL") or "http://localhost:11434/v1", "ollama",
            os.getenv("OLLAMA_MODEL") or "gemma4:e4b")


def available_providers() -> list[str]:
    local = [] if (os.getenv("NO_OLLAMA") or os.getenv("RENDER")) else ["ollama"]  # hosted: no local model exists
    return (["groq"] if _clean(os.getenv("GROQ_API_KEY")) else []) + local


def _call(provider: str, messages: list[dict], tools: list[dict] | None, model: str | None = None) -> LLMResponse:
    base, key, cfg_model = _config(provider)
    model = model or cfg_model
    client = OpenAI(base_url=base, api_key=key, timeout=TIMEOUT_S, max_retries=0)
    # Groq's free tier counts max_tokens against an 8k tokens/minute budget: keep the reservation small
    kw: dict[str, Any] = {"model": model, "messages": messages, "max_tokens": int(os.getenv("MAX_TOKENS", "800"))}
    if provider == "groq" and os.getenv("GROQ_REASONING", "low"):
        kw["reasoning_effort"] = os.getenv("GROQ_REASONING", "low")
    if tools:
        kw["tools"] = tools
    if provider == "ollama":
        kw["extra_body"] = {"reasoning_effort": "none"}
    msg = client.chat.completions.create(**kw).choices[0].message
    calls = []
    for tc in msg.tool_calls or []:
        try:
            args = json.loads(tc.function.arguments or "{}")
            if not isinstance(args, dict):
                raise ValueError("arguments not an object")
        except ValueError as e:  # JSONDecodeError is a ValueError
            log("bad_tool_args", provider=provider, name=tc.function.name, error=str(e))
            continue
        calls.append(ToolCall(tc.id, tc.function.name, args))
    return LLMResponse(msg.content or "", calls, provider)


# ---- FAKE_LLM ----
_fake_script: list[LLMResponse | Callable[[list[dict], list[dict] | None], LLMResponse]] = []


def set_fake_script(items: list) -> None:
    _fake_script[:] = list(items)


def _fake(messages: list[dict], tools: list[dict] | None) -> LLMResponse:
    if not _fake_script:
        return LLMResponse(content='{"claims": []}', tool_calls=[], provider="fake")
    item = _fake_script.pop(0)
    return item(messages, tools) if callable(item) else item


# ---- DEMO_CACHE ----
def _cache_key(messages: list[dict], tools: list[dict] | None) -> str:
    return hashlib.sha256(json.dumps([messages, tools], sort_keys=True, default=str).encode()).hexdigest()


def _cache_load() -> dict:
    return json.loads(CACHE_PATH.read_text(encoding="utf-8")) if CACHE_PATH.exists() else {}


def _from_dict(d: dict) -> LLMResponse:
    return LLMResponse(d["content"], [ToolCall(**t) for t in d["tool_calls"]], d["provider"], cached=True)


# ---- core ----
def _complete(messages: list[dict], tools: list[dict] | None, pin_provider: str | None) -> LLMResponse:
    if os.getenv("FAKE_LLM") == "1":
        return _fake(messages, tools)
    mode = os.getenv("DEMO_CACHE", "off")
    key = _cache_key(messages, tools)
    if mode == "replay" and (hit := _cache_load().get(key)):
        log("llm_call", provider=hit["provider"], cached=True)
        return _from_dict(hit)

    pin_provider = pin_provider or os.getenv("PIN_PROVIDER") or None  # evals pin the whole run, incl. agent calls
    if pin_provider:
        if pin_provider not in ("groq", "ollama"):
            raise ValueError(f"unknown provider {pin_provider!r}")
        if pin_provider not in available_providers():
            raise LLMError(f"pinned provider {pin_provider} is not configured")
        providers = [pin_provider]
    else:
        providers = available_providers()

    last: Exception | None = None
    for p in providers:
        model = _config(p)[2]
        t0 = time.perf_counter()
        try:
            try:
                resp = _call(p, messages, tools)
            except Exception as e:  # free-tier 429s clear in seconds: one short wait beats a weaker fallback model
                if type(e).__name__ != "RateLimitError":
                    raise
                resp = None
                alt = _clean(os.getenv("GROQ_ALT_MODEL")) or "openai/gpt-oss-20b"
                if p == "groq" and not os.getenv("PIN_PROVIDER") and alt != model:  # evals stay on one model
                    try:  # Groq's free tier meters tokens/minute per model: a sibling model has its own bucket
                        resp = _call(p, messages, tools, model=alt)
                        log("llm_call", provider=p, model=alt, ok=True, n_tool_calls=len(resp.tool_calls), note="alt model after 429")
                    except Exception as e3:
                        if type(e3).__name__ != "RateLimitError":
                            raise
                for attempt in range(0 if resp is not None else int(os.getenv("RATE_LIMIT_RETRIES", "3"))):
                    time.sleep(float(os.getenv("RATE_LIMIT_WAIT", "6")))
                    try:
                        resp = _call(p, messages, tools)
                        break
                    except Exception as e2:
                        if type(e2).__name__ != "RateLimitError" or attempt == int(os.getenv("RATE_LIMIT_RETRIES", "3")) - 1:
                            raise
        except Exception as e:  # network, timeout, API error: try the next provider
            log("llm_call", provider=p, model=model, ok=False, error=type(e).__name__, cause=type(e.__cause__).__name__ if e.__cause__ else None,
                latency_ms=round((time.perf_counter() - t0) * 1000))
            last = e
            continue
        log("llm_call", provider=p, model=model, ok=True, n_tool_calls=len(resp.tool_calls),
            latency_ms=round((time.perf_counter() - t0) * 1000))
        if mode == "record":
            cache = _cache_load()
            cache[key] = asdict(resp)
            CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
            CACHE_PATH.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
        return resp
    raise LLMError(f"all providers failed ({', '.join(providers)}): {type(last).__name__}") from last


def _parse_json(text: str) -> Any:
    start = text.find("{")  # skips ```json fences and any prose before the object
    if start < 0:
        raise ValueError("no JSON object in reply")
    return json.JSONDecoder().raw_decode(text[start:])[0]


def chat(messages: list[dict], *, tools: list[dict] | None = None, session: Session | None = None,
         pin_provider: str | None = None, json_schema: type | None = None) -> LLMResponse:
    msgs = _scrub_obj(messages)
    tools = _scrub_obj(tools) if tools else None
    if session:
        session.tick()
    resp = _complete(msgs, tools, pin_provider)
    if json_schema is None:
        return resp
    for attempt in (0, 1):
        try:
            resp.parsed = json_schema.model_validate(_parse_json(resp.content))
            return resp
        except ValueError as e:  # pydantic ValidationError is a ValueError
            log("schema_fail", attempt=attempt, error=str(e)[:500])
            if attempt == 1:
                raise SchemaError(f"reply failed {json_schema.__name__} validation: {e}") from e
            msgs = msgs + [
                {"role": "assistant", "content": resp.content},
                {"role": "user", "content": scrub(
                    f"That reply failed validation:\n{e}\nReply with only a JSON object matching this schema:\n"
                    + json.dumps(json_schema.model_json_schema()))},
            ]
            if session:
                session.tick()
            resp = _complete(msgs, tools, pin_provider)
    raise AssertionError("unreachable")
