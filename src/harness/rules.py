"""Deterministic rule engine (ticket T5). Pure Python: the LLM never decides eligibility."""
from __future__ import annotations

from datetime import date
from typing import Any, Optional

from harness.schema import (
    PROFILE_FIELDS, Block, Condition, ConditionResult, MatchResult, Profile, RadarItem, Record,
    RecordResult, TextQuote, Unlock,
)

BUCKETED_KINDS = ("scheme", "regulation", "procedure")
SIZE_ORDER = ("micro", "small", "medium", "large")
NEAR_FRACTION = 0.2  # radar "near" = within 20% of the limit


def _fits(value: Optional[float], limit: Optional[float]) -> Optional[bool]:
    if limit is None:
        return True
    return None if value is None else value <= limit


def _enterprise_size(profile: Profile, records: list[Record]) -> Optional[str]:
    tiers = sorted((r for r in records if r.kind == "size_tier" and r.size),
                   key=lambda r: SIZE_ORDER.index(r.size))
    if not tiers or (profile.investment_inr is None and profile.turnover_inr is None):
        return None
    for t in tiers:
        inv = _fits(profile.investment_inr, t.max_investment_inr)
        tur = _fits(profile.turnover_inr, t.max_turnover_inr)
        if inv is False or tur is False:
            continue  # a known value rules this tier out on its own
        return t.size if inv and tur else None  # an unknown value could still push it higher
    return "large" if tiers[-1].size != "large" else None


def _block_category(profile: Profile, blocks: list[Block]) -> Optional[str]:
    if not profile.district or not profile.block:
        return None
    key = (profile.district.strip().casefold(), profile.block.strip().casefold())
    for b in blocks:
        if (b.district.strip().casefold(), b.block.strip().casefold()) == key:
            return b.category
    return None


def derive(profile: Profile, records: list[Record], blocks: list[Block]) -> dict:
    return {"enterprise_size": _enterprise_size(profile, records),
            "block_category": _block_category(profile, blocks)}


def _actual(field: str, profile: Profile, derived: dict) -> Any:
    return getattr(profile, field) if field in PROFILE_FIELDS else derived.get(field)


def _is_num(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _check(op: str, actual: Any, value: Any) -> Optional[bool]:
    """True/False, or None when the types do not allow a decision."""
    if op in ("true", "false"):
        return actual is (op == "true") if isinstance(actual, bool) else None
    if op in ("in", "not_in"):
        if not isinstance(value, (list, tuple, set)):
            return None
        hit = bool(set(actual) & set(value)) if isinstance(actual, list) else actual in value
        return hit if op == "in" else not hit
    if op == "eq":
        return value in actual if isinstance(actual, list) else actual == value
    if not (_is_num(actual) and _is_num(value)):
        return None
    return {"lte": actual <= value, "gte": actual >= value, "lt": actual < value, "gt": actual > value}.get(op)


def eval_condition(cond: Condition, profile: Profile, derived: dict) -> ConditionResult:
    actual = _actual(cond.field, profile, derived)
    try:
        ok = None if actual is None else _check(cond.op, actual, cond.value)
    except TypeError:  # unhashable / incomparable values: unknown, never crash
        ok = None
    state = "unknown" if ok is None else ("pass" if ok else "fail")
    return ConditionResult(field=cond.field, op=cond.op, value=cond.value, actual=actual, state=state,
                           quote=cond.quote, actionable=cond.actionable)


def _expired(rec: Record, today: date) -> bool:
    try:
        return date.fromisoformat(rec.valid_to) < today
    except ValueError:  # "unknown" or malformed: never treat as expired
        return False


def _evaluate(rec: Record, profile: Profile, derived: dict, today: date) -> RecordResult:
    results = [eval_condition(c, profile, derived) for c in rec.conditions]
    fails = sum(r.state == "fail" for r in results)
    unknowns = sum(r.state == "unknown" for r in results)
    if _expired(rec, today) or rec.superseded_by:  # a quoted supersession wins even if an extension changed the date
        bucket = "expired"
    elif fails == 0 and unknowns == 0:
        bucket = "eligible"
    elif fails == 1 and unknowns == 0:
        bucket = "near_miss"
    elif fails == 0:
        bucket = "possibly"
    else:
        bucket = "not_eligible"
    badges = sorted({s.tier for s in rec.sources})
    if rec.valid_to == "unknown":
        badges.append("validity_not_stated")
    if rec.superseded_by:
        badges.append("superseded")
    return RecordResult(record_id=rec.id, title=rec.title, bucket=bucket, conditions=results, badges=badges)


def _radar(rec: Record, profile: Profile, derived: dict) -> list[RadarItem]:
    items = []
    for t in rec.thresholds:
        when = [eval_condition(c, profile, derived).state for c in t.applies_when]
        actual = _actual(t.field, profile, derived)
        num = actual if _is_num(actual) else None
        distance = None if num is None else t.limit - num
        if "fail" in when:
            status = "not_applicable"
        elif "unknown" in when or num is None:
            status = "unknown"
        else:
            holds = _check(t.op, num, t.limit)
            if holds:
                status = "applies"
            elif holds is False and abs(t.limit - num) <= NEAR_FRACTION * abs(t.limit):
                status = "near"
            else:
                status = "not_applicable" if holds is False else "unknown"
        items.append(RadarItem(record_id=rec.id, field=t.field, limit=t.limit, actual=num, distance=distance,
                               status=status, consequence_plain=t.consequence_plain, quote=t.quote))
    return items


def match(profile: Profile, records: list[Record], blocks: list[Block], today: Optional[date] = None) -> MatchResult:
    today = today or date.today()
    derived = derive(profile, records, blocks)
    out = MatchResult(derived=derived)
    also: set[tuple[str, str]] = set()
    groups: dict[tuple[str, str, str], tuple[Unlock, set[str]]] = {}

    for rec in records:
        radar = _radar(rec, profile, derived)
        out.radar.extend(radar)
        if any(i.status in ("applies", "near") for i in radar):
            also.update((u.text, u.quote) for u in rec.unmodelled_conditions)
        if rec.kind not in BUCKETED_KINDS or not rec.conditions:
            continue
        res = _evaluate(rec, profile, derived, today)
        getattr(out, res.bucket).append(res)
        if res.bucket in ("eligible", "near_miss", "possibly"):
            also.update((u.text, u.quote) for u in rec.unmodelled_conditions)
        if res.bucket == "near_miss":
            f = next(c for c in res.conditions if c.state == "fail")
            if f.actionable:
                action = f"{f.field} {f.op}" + ("" if f.value is None else f" {f.value}")
                key = (action, f.field, repr(f.value))
                groups.setdefault(key, (Unlock(action=action, field=f.field, record_ids=[]), set()))[1].add(rec.id)

    for bucket in ("eligible", "near_miss", "possibly", "not_eligible", "expired"):
        getattr(out, bucket).sort(key=lambda r: (r.title, r.record_id))
    out.also_check = [TextQuote(text=t, quote=q) for t, q in sorted(also)]
    out.unlocks = [u.model_copy(update={"record_ids": sorted(rids)}) for _, (u, rids) in sorted(groups.items())]
    out.radar.sort(key=lambda i: (i.record_id, i.field, i.limit, i.quote))
    return out


def why_not(record_id: str, profile: Profile, records: list[Record], blocks: list[Block],
            today: Optional[date] = None) -> RecordResult:
    rec = next((r for r in records if r.id == record_id), None)
    if rec is None:
        raise KeyError(record_id)
    return _evaluate(rec, profile, derive(profile, records, blocks), today or date.today())
