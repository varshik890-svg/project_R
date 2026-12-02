"""Rule engine tests. All records are invented test data, not real schemes."""
from datetime import date

import pytest

from harness.rules import derive, eval_condition, match, why_not
from harness.schema import Block, Condition, Profile, Record, Source, Threshold, Unmodelled

TODAY = date(2026, 6, 1)
SRC = Source(url="https://example.test/x", file="x.txt", sha256_text="0", fetched_on="2026-01-01")


def rec(id, conds=(), kind="scheme", title=None, **kw):
    return Record(id=id, title=title or id, kind=kind, level="haryana", authority="Test Dept",
                  sources=kw.pop("sources", [SRC]), checked_on="2026-01-01",
                  conditions=list(conds), **kw)


def cond(field, op, value=None, actionable=False):
    return Condition(field=field, op=op, value=value, quote=f"q:{field}", actionable=actionable)


TIERS = [
    rec("t-micro", kind="size_tier", size="micro", max_investment_inr=1e7, max_turnover_inr=5e7),
    rec("t-small", kind="size_tier", size="small", max_investment_inr=1e8, max_turnover_inr=5e8),
    rec("t-medium", kind="size_tier", size="medium", max_investment_inr=5e8, max_turnover_inr=2.5e9),
]
BLOCKS = [Block(district="Testpur", block="North", category="C", quote="q", source="https://example.test/b")]


def ids(rs):
    return [r.record_id for r in rs]


# ---- derive ----
def test_size_micro_small_large_unknown():
    assert derive(Profile(investment_inr=5e6, turnover_inr=1e7), TIERS, [])["enterprise_size"] == "micro"
    assert derive(Profile(investment_inr=5e6, turnover_inr=1e8), TIERS, [])["enterprise_size"] == "small"
    assert derive(Profile(investment_inr=9e8, turnover_inr=None), TIERS, [])["enterprise_size"] == "large"
    # turnover fits micro but investment unknown could push it up: undecided
    assert derive(Profile(turnover_inr=1e6), TIERS, [])["enterprise_size"] is None
    assert derive(Profile(), TIERS, [])["enterprise_size"] is None


def test_block_category_case_insensitive():
    assert derive(Profile(district="testpur", block=" NORTH "), [], BLOCKS)["block_category"] == "C"
    assert derive(Profile(district="testpur", block="South"), [], BLOCKS)["block_category"] is None
    assert derive(Profile(), [], BLOCKS)["block_category"] is None


# ---- eval_condition ----
def test_list_in_and_type_mismatch():
    p = Profile(founder_category=["women", "sc"], turnover_inr=10.0, activity="services")
    assert eval_condition(cond("founder_category", "in", ["women"]), p, {}).state == "pass"
    assert eval_condition(cond("founder_category", "in", ["st"]), p, {}).state == "fail"
    assert eval_condition(cond("founder_category", "not_in", ["st"]), p, {}).state == "pass"
    assert eval_condition(cond("activity", "in", ["services", "trading"]), p, {}).state == "pass"
    assert eval_condition(cond("turnover_inr", "lte", "lots"), p, {}).state == "unknown"
    assert eval_condition(cond("activity", "true"), p, {}).state == "unknown"
    assert eval_condition(cond("block_category", "eq", "C"), p, {"block_category": "C"}).state == "pass"


# ---- buckets ----
def test_each_bucket_and_unknown_never_fails():
    p = Profile(udyam_registered=False, activity="manufacturing", turnover_inr=1e6)
    records = [
        rec("elig", [cond("activity", "eq", "manufacturing")]),
        rec("near", [cond("activity", "eq", "manufacturing"), cond("udyam_registered", "true", actionable=True)]),
        rec("poss", [cond("activity", "eq", "manufacturing"), cond("employees", "gte", 5)]),
        rec("not", [cond("activity", "eq", "services"), cond("turnover_inr", "gt", 1e9)]),
        rec("old", [cond("activity", "eq", "manufacturing")], valid_to="2020-03-31"),
        rec("gloss", kind="glossary", term="x"),
        rec("nocond", kind="regulation"),
    ]
    m = match(p, records + TIERS, [], today=TODAY)
    assert (ids(m.eligible), ids(m.near_miss), ids(m.possibly), ids(m.not_eligible), ids(m.expired)) == (
        ["elig"], ["near"], ["poss"], ["not"], ["old"])
    assert [c.state for c in m.possibly[0].conditions] == ["pass", "unknown"]
    assert m.derived["enterprise_size"] is None


def test_badges():
    r = rec("a", [cond("exports", "true")], sources=[SRC, SRC.model_copy(update={"tier": "mirror"})])
    assert why_not("a", Profile(exports=True), [r], []).badges == ["mirror", "official", "validity_not_stated"]
    r2 = rec("b", [cond("exports", "true")], valid_to="2030-01-01")
    assert why_not("b", Profile(), [r2], []).badges == ["official"]


def test_unlocks_grouped_by_failing_condition():
    p = Profile(udyam_registered=False, gst_registered=False, activity="trading")
    records = [
        rec("s2", [cond("udyam_registered", "true", actionable=True)]),
        rec("s1", [cond("udyam_registered", "true", actionable=True), cond("activity", "eq", "trading")]),
        rec("s3", [cond("gst_registered", "true")]),  # not actionable: no unlock
    ]
    m = match(p, records, [], today=TODAY)
    assert [(u.action, u.field, u.record_ids) for u in m.unlocks] == [
        ("udyam_registered true", "udyam_registered", ["s1", "s2"])]


def test_also_check_dedup():
    u = Unmodelled(text="Must not be a defaulter", quote="q-u")
    records = [rec("a", [cond("exports", "true")], unmodelled_conditions=[u]),
               rec("b", [cond("exports", "true")], unmodelled_conditions=[u]),
               rec("c", [cond("exports", "false"), cond("gst_registered", "eq", "x")], unmodelled_conditions=[Unmodelled(text="z", quote="z")])]
    m = match(Profile(exports=True), records, [], today=TODAY)
    assert [(t.text, t.quote) for t in m.also_check] == [("Must not be a defaulter", "q-u")]


# ---- radar ----
def _thr(limit, op="gte", when=()):
    return Threshold(field="turnover_inr", op=op, limit=limit, applies_when=list(when),
                     consequence_plain="Register for test tax", quote="q-t")


def test_radar_near_applies_unknown():
    r = rec("gst", kind="threshold", thresholds=[_thr(4e6)],
            unmodelled_conditions=[Unmodelled(text="extra", quote="qe")])
    near = match(Profile(turnover_inr=3.5e6), [r], [], today=TODAY)
    item = near.radar[0]
    assert (item.status, item.distance, item.actual) == ("near", 500000, 3.5e6)
    assert [t.text for t in near.also_check] == ["extra"]
    assert match(Profile(turnover_inr=5e6), [r], [], today=TODAY).radar[0].status == "applies"
    assert match(Profile(turnover_inr=1e6), [r], [], today=TODAY).radar[0].status == "not_applicable"
    unk = match(Profile(), [r], [], today=TODAY)
    assert (unk.radar[0].status, unk.also_check) == ("unknown", [])


def test_radar_applies_when():
    r = rec("t", kind="threshold", thresholds=[_thr(4e6, when=[cond("activity", "eq", "services")])])
    assert match(Profile(turnover_inr=5e6), [r], [], today=TODAY).radar[0].status == "unknown"
    assert match(Profile(turnover_inr=5e6, activity="trading"), [r], [], today=TODAY).radar[0].status == "not_applicable"
    assert match(Profile(turnover_inr=5e6, activity="services"), [r], [], today=TODAY).radar[0].status == "applies"


# ---- determinism / why_not ----
def test_deterministic_regardless_of_input_order():
    records = [rec(f"r{i}", [cond("exports", "true")], title=f"T{9 - i}") for i in range(5)] + TIERS
    p = Profile(exports=True, investment_inr=1.0, turnover_inr=1.0)
    a = match(p, records, BLOCKS, today=TODAY)
    b = match(p, list(reversed(records)), BLOCKS, today=TODAY)
    assert a == b
    assert [r.title for r in a.eligible] == sorted(r.title for r in a.eligible)


def test_why_not_unknown_id_raises():
    with pytest.raises(KeyError):
        why_not("nope", Profile(), [], [])
    r = rec("x", [cond("exports", "true")])
    assert why_not("x", Profile(exports=False), [r], [], today=TODAY).bucket == "near_miss"
