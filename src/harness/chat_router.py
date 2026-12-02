"""Chat routing (T7): eligibility questions go straight to the rule engine (no LLM);
everything else goes to the research agent."""
from __future__ import annotations

import re
from typing import TYPE_CHECKING, Literal

from harness import guard, rules
from harness.schema import AskResult, MatchResult, TraceEvent

if TYPE_CHECKING:
    from harness.agent import AgentSession

_WHY_NOT = re.compile(r"\bwhy\s+(not|am\s+i\s+not|can'?t\s+i|cannot\s+i)\b", re.I)
_ELIGIBILITY = re.compile(
    r"\b(am\s+i\s+eligible|which\s+schemes?\s+(can|do)\s+i|what\s+(am\s+i|can\s+i)\s+(get|apply)|eligible\s+for)\b", re.I)
_STOP = {"why", "not", "am", "i", "can", "cant", "can't", "cannot", "eligible", "for", "the", "a", "an", "of",
         "scheme", "schemes", "get", "apply", "to", "is", "my", "me", "under", "in", "yojana"}


def route(question: str) -> Literal["eligibility", "why_not", "agent"]:
    if _WHY_NOT.search(question):
        return "why_not"
    if _ELIGIBILITY.search(question):
        return "eligibility"
    return "agent"


def _words(s: str) -> set[str]:
    return set(re.findall(r"[\w']+", s.lower())) - _STOP


def answer(session: AgentSession, question: str) -> AskResult:
    refused, reason = guard.check(question)
    if refused:
        return AskResult(refused=True, reason=reason, trace=[TraceEvent(round=0, kind="refusal", name="guard", detail={"reason": reason})])
    kind = route(question)
    if kind == "eligibility":
        m = rules.match(session.profile, session.records, session.blocks)
        return AskResult(eligibility=m, trace=[TraceEvent(round=0, kind="tool_call", name="check_eligibility",
                                                          detail={"routed": "rules", "eligible": len(m.eligible)})])
    if kind == "why_not":
        q = _words(question)
        score, rec = max(((len(q & (_words(r.title) | {r.id.lower()})), r) for r in session.records),
                         key=lambda t: t[0], default=(0, None))
        if rec is not None and score > 0:
            rr = rules.why_not(rec.id, session.profile, session.records, session.blocks)
            m = MatchResult()
            getattr(m, rr.bucket).append(rr)
            return AskResult(eligibility=m, trace=[TraceEvent(round=0, kind="tool_call", name="why_not",
                                                              detail={"routed": "rules", "record_id": rec.id})])
    from harness import agent  # lazy: the rules routes must not need the agent's verifier stack
    return agent.ask(session, question)  # includes why_not with no matching title: the agent can search
