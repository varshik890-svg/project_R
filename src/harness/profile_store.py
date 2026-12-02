"""Profile store (T7): the only way a Profile changes. Every value carries an evidence span
checked against the scrubbed user message; confirmed values are never silently overwritten."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Optional

from harness.llm import scrub
from harness.schema import PROFILE_FIELDS, Profile, ProfileUpdate, Provenance

_UNITS = {"lakh": 1e5, "lakhs": 1e5, "lac": 1e5, "lacs": 1e5, "crore": 1e7, "crores": 1e7, "cr": 1e7,
          "thousand": 1e3, "k": 1e3}
_AMOUNT = re.compile(r"(?:₹|rs\.?|inr)?\s*(\d+(?:\.\d+)?)\s*([a-z]+)?\s*(?:rupees|rs\.?|inr)?")
_ENUM_FIELDS = ("activity", "entity_type", "founder_category")
_SYNONYMS = {"woman": "women", "female": "women", "sole proprietor": "proprietorship",
             "sole proprietorship": "proprietorship", "ex-servicemen": "ex_servicemen", "ex_serviceman": "ex_servicemen"}


def _norm(s: str) -> str:
    return " ".join(s.lower().split())


def check_span(span: Optional[str], message: str) -> bool:
    n = _norm(span or "")
    return bool(n) and n in _norm(scrub(message))


def _amount(v: Any) -> float:
    if isinstance(v, bool):
        raise ValueError("amount cannot be a boolean")
    if isinstance(v, (int, float)):
        return float(v)
    m = _AMOUNT.fullmatch(_norm(str(v)).replace(",", ""))
    if not m or (m.group(2) and m.group(2) not in _UNITS):
        raise ValueError(f"not an amount: {v!r}")
    return float(m.group(1)) * _UNITS.get(m.group(2) or "", 1)


def _enum(v: Any) -> Any:
    if isinstance(v, str):
        v = _norm(v)
        return _SYNONYMS.get(v, v)
    return v


def coerce(field: str, value: Any) -> Any:
    """Convert value to the Profile type of field. Raises ValueError for unknown fields or bad values."""
    if field not in PROFILE_FIELDS:
        raise ValueError(f"unknown profile field {field!r}")
    if field.endswith("_inr"):
        value = _amount(value)
    elif field == "founder_category":
        value = [_enum(x) for x in (value if isinstance(value, list) else [value])]
    elif field in _ENUM_FIELDS:
        value = _enum(value)
    elif isinstance(value, str) and field in ("district", "block", "sector"):
        value = value.strip()
    return getattr(Profile.model_validate({field: value}), field)  # ValidationError is a ValueError


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def merge(profile: Profile, update: ProfileUpdate, *, message: str,
          now: Optional[str] = None) -> tuple[Profile, ProfileUpdate]:
    """Apply one update. Returns (new profile, update with action/previous set). Never mutates the input."""
    upd = update.model_copy(deep=True)
    try:
        if not check_span(upd.evidence_span, message):
            raise ValueError("evidence span not in message")
        value = coerce(upd.field, upd.value)
    except ValueError:
        upd.action = "rejected"
        return profile, upd
    old = getattr(profile, upd.field)
    prov = profile.provenance.get(upd.field)
    upd.value, upd.previous = value, old
    if old == value:
        upd.action = "applied"  # no-op
        return profile, upd
    if old is not None and prov is not None and prov.confirmed:
        upd.action = "needs_confirm"
        return profile, upd
    new = profile.model_copy(deep=True)
    setattr(new, upd.field, value)
    new.provenance[upd.field] = Provenance(source=upd.source, at=now or _now(),
                                           evidence_span=upd.evidence_span, confirmed=False)
    upd.action = "applied"
    return new, upd


def undo(profile: Profile, update: ProfileUpdate) -> Profile:
    new = profile.model_copy(deep=True)
    setattr(new, update.field, update.previous)
    if update.previous is None:
        new.provenance.pop(update.field, None)
    return new


def confirm(profile: Profile, field: str, value: Any = None, now: Optional[str] = None) -> Profile:
    """User edit: optionally set the value, and mark it confirmed."""
    new = profile.model_copy(deep=True)
    if value is not None:
        setattr(new, field, coerce(field, value))
    elif field not in PROFILE_FIELDS:
        raise ValueError(f"unknown profile field {field!r}")
    new.provenance[field] = Provenance(source="user_edit", at=now or _now(), confirmed=True)
    return new
