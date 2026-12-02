"""Intake (T7): free text -> proposed Profile. One LLM call extracts facts with evidence spans;
every fact goes through profile_store.merge, so an unverifiable span leaves the field unknown."""
from __future__ import annotations

import re
from typing import Any, Optional

from pydantic import BaseModel

from harness import llm, profile_store
from harness.schema import PROFILE_FIELDS, Profile, ProfileUpdate


class _Fact(BaseModel):
    field: str
    value: Any
    evidence_span: str


class _Extraction(BaseModel):
    fields: list[_Fact] = []


SYSTEM = f"""Extract facts about the user's business from their text into JSON: {{"fields":[{{"field":"...","value":...,"evidence_span":"..."}}]}}
- Allowed fields: {", ".join(PROFILE_FIELDS)}.
- Extract ONLY facts the text states. If a fact is not stated, leave it out. Do not guess.
- evidence_span = the exact words copied from the text that state the fact.
- Amounts (*_inr) in rupees as written (e.g. "35 lakh"). If only monthly sales are given, turnover_inr = 12 x the monthly figure (span = the monthly phrase).
- employees = the number of workers/employees/staff mentioned. sector = "food_processing" for food, pickles, spices, papad, snacks, dairy, bakery or similar processing.
- activity: manufacturing, services or trading ("I make ..." = manufacturing).
- is_new_unit: false for "existing unit" / "already running" / "operating for N years"; true for "new unit" / "setting up". entity_type: proprietorship for "I own it alone" / "sole proprietor".
  entity_type: proprietorship, partnership, llp, private_limited, public_limited, cooperative, shg, other.
- NEVER infer gender, caste or category from personal names. Never output religion.
  founder_category (women, sc, st, obc, minority, ex_servicemen, pwd, general) only if the text states it,
  e.g. "I am a woman entrepreneur" or "woman-owned".
Reply with only the JSON object."""

# A category claim must be stated in words, never read off a name.
_CATEGORY_WORD = re.compile(
    r"\b(wom[ae]n|female|lady|ladies|sc|st|scheduled (castes?|tribes?)|obc|ex-?servicem[ae]n|disabled|pwd|divyang|minority)\b",
    re.I)


def intake(text: str, session: Optional[llm.Session] = None) -> tuple[Profile, dict[str, str], list[str]]:
    """Returns (profile, evidence {field: span}, unknown_fields = PROFILE_FIELDS still None)."""
    resp = llm.chat([{"role": "system", "content": SYSTEM}, {"role": "user", "content": text}],
                    session=session, json_schema=_Extraction)
    profile, evidence = Profile(), {}
    for f in resp.parsed.fields:
        if f.field == "founder_category" and not _CATEGORY_WORD.search(f.evidence_span or ""):
            llm.log("intake_rejected", field=f.field, reason="no explicit category word")
            continue
        upd = ProfileUpdate(field=f.field, value=f.value, evidence_span=f.evidence_span, source="text")
        profile, upd = profile_store.merge(profile, upd, message=text)
        if upd.action == "applied":
            evidence[f.field] = f.evidence_span
        else:
            llm.log("intake_rejected", field=f.field, reason=upd.action)
    unknown = [k for k in PROFILE_FIELDS if getattr(profile, k) is None]
    return profile, evidence, unknown
