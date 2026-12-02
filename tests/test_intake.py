"""T7: profile_store.merge, intake, chat routing. All records are invented test data."""
import json

import pytest

from types import SimpleNamespace

from harness import chat_router, llm, profile_store
from harness.intake import intake
from harness.llm import LLMResponse
from harness.schema import Condition, Profile, ProfileUpdate, Record, Source

HERO = ("I run a small pickle and spice processing unit in Assandh block, Karnal district, Haryana. "
        "I am a woman and the sole proprietor. Turnover last year was about 35 lakh rupees, machinery "
        "investment around 20 lakh, 6 employees, operating for 4 years. Not yet registered on Udyam, "
        "no GST registration.")
NOW = "2026-12-02T00:00:00+00:00"


@pytest.fixture(autouse=True)
def _env(tmp_path, monkeypatch):
    monkeypatch.setattr(llm, "LOG_PATH", tmp_path / "llm.jsonl")
    monkeypatch.setenv("FAKE_LLM", "1")
    monkeypatch.setenv("DEMO_CACHE", "off")
    llm.set_fake_script([])
    yield
    llm.set_fake_script([])


def upd(field, value, span):
    return ProfileUpdate(field=field, value=value, evidence_span=span)


# ---- coerce ----
@pytest.mark.parametrize("field,raw,want", [
    ("turnover_inr", "35 lakh", 3500000.0), ("turnover_inr", "35,00,000", 3500000.0),
    ("investment_inr", "₹2 crore", 2e7), ("employees", "12", 12), ("gst_registered", "yes", True),
    ("udyam_registered", "false", False), ("founder_category", "woman", ["women"]),
    ("entity_type", "Sole Proprietor", "proprietorship"),
])
def test_coerce(field, raw, want):
    assert profile_store.coerce(field, raw) == want


@pytest.mark.parametrize("field,raw", [
    ("religion", "x"), ("caste_name", "x"), ("name", "Priya"), ("pan", "ABCDE1234F"), ("gstin", "x"),
    ("turnover_inr", "a lot"), ("employees", "many"), ("activity", "farming"), ("founder_category", "brahmin"),
])
def test_coerce_rejects(field, raw):
    with pytest.raises(ValueError):
        profile_store.coerce(field, raw)


# ---- merge ----
def test_merge_apply_and_undo():
    p0 = Profile()
    p1, u = profile_store.merge(p0, upd("turnover_inr", "35 lakh", "Turnover  was about 35 LAKH"),
                                message="Turnover was about 35 lakh rupees", now=NOW)
    assert u.action == "applied" and u.previous is None and p1.turnover_inr == 3500000.0
    assert p1.provenance["turnover_inr"].model_dump() == {"source": "chat", "at": NOW,
                                                         "evidence_span": "Turnover  was about 35 LAKH", "confirmed": False}
    assert p0.turnover_inr is None and p0.provenance == {}  # input not mutated
    p2, u2 = profile_store.merge(p1, upd("turnover_inr", 4000000, "40 lakh"), message="now 40 lakh")
    assert u2.action == "applied" and u2.previous == 3500000.0 and p2.turnover_inr == 4e6  # unconfirmed: overwrite
    assert profile_store.undo(p2, u2).turnover_inr == 3500000.0
    back = profile_store.undo(p1, u)
    assert back.turnover_inr is None and "turnover_inr" not in back.provenance


def test_merge_confirmed_needs_confirm():
    p = profile_store.confirm(Profile(), "employees", "6")
    assert p.employees == 6 and p.provenance["employees"].confirmed and p.provenance["employees"].source == "user_edit"
    p2, u = profile_store.merge(p, upd("employees", 9, "9 staff"), message="we have 9 staff")
    assert u.action == "needs_confirm" and p2.employees == 6
    _, same = profile_store.merge(p, upd("employees", 6, "6 staff"), message="6 staff")
    assert same.action == "applied"


@pytest.mark.parametrize("u,msg", [
    (upd("employees", 6, "60 employees"), "we have 6 employees"),  # span not in message
    (upd("employees", 6, ""), "we have 6 employees"),
    (upd("religion", "x", "I am"), "I am"),
    (upd("employees", "lots", "lots of people"), "lots of people"),
    (upd("gst_registered", True, "06ABCDE1234F1Z5"), "GSTIN 06ABCDE1234F1Z5"),  # scrubbed before the check
])
def test_merge_rejects(u, msg):
    p = Profile(district="Karnal")
    p2, out = profile_store.merge(p, u, message=msg)
    assert out.action == "rejected" and p2 == p


# ---- intake ----
def _script(facts):
    llm.set_fake_script([LLMResponse(json.dumps({"fields": facts}), [], "fake")])


def test_intake_hero():
    _script([
        {"field": "district", "value": "Karnal", "evidence_span": "Karnal district"},
        {"field": "block", "value": "Assandh", "evidence_span": "Assandh block"},
        {"field": "activity", "value": "manufacturing", "evidence_span": "pickle and spice processing unit"},
        {"field": "founder_category", "value": "women", "evidence_span": "I am a woman"},
        {"field": "entity_type", "value": "proprietorship", "evidence_span": "the sole proprietor"},
        {"field": "turnover_inr", "value": "35 lakh", "evidence_span": "about 35 lakh rupees"},
        {"field": "investment_inr", "value": "20 lakh", "evidence_span": "investment around 20 lakh"},
        {"field": "employees", "value": 6, "evidence_span": "6 employees"},
        {"field": "years_operating", "value": 4, "evidence_span": "operating for 4 years"},
        {"field": "udyam_registered", "value": False, "evidence_span": "Not yet registered on Udyam"},
        {"field": "gst_registered", "value": False, "evidence_span": "no GST registration"},
        {"field": "exports", "value": True, "evidence_span": "we export to Dubai"},  # bad span -> unknown
    ])
    p, ev, unknown = intake(HERO)
    assert (p.district, p.block, p.activity, p.entity_type) == ("Karnal", "Assandh", "manufacturing", "proprietorship")
    assert p.founder_category == ["women"] and p.turnover_inr == 3.5e6 and p.investment_inr == 2e6
    assert p.employees == 6 and p.years_operating == 4 and p.udyam_registered is False and p.gst_registered is False
    assert p.exports is None and "exports" in unknown and "exports" not in ev
    assert ev["turnover_inr"] == "about 35 lakh rupees" and "district" not in unknown


def test_intake_rejects_name_based_guess():
    _script([{"field": "founder_category", "value": "women", "evidence_span": "Priya is a female name"}])
    p, ev, unknown = intake(HERO.replace("I am a woman and the sole proprietor", "I am Priya, the sole proprietor"))
    assert p.founder_category is None and "founder_category" in unknown


def test_intake_never_infers_category_from_name():
    _script([{"field": "founder_category", "value": "women", "evidence_span": "Priya Sharma"},
             {"field": "sector", "value": "bakery", "evidence_span": "I run a bakery"}])
    p, ev, unknown = intake("My name is Priya Sharma and I run a bakery")
    assert p.founder_category is None and "founder_category" in unknown and "founder_category" not in ev
    assert p.sector == "bakery"


# ---- routing ----
@pytest.mark.parametrize("q,want", [
    ("Am I eligible for anything?", "eligibility"), ("Which schemes can I apply for?", "eligibility"),
    ("which schemes do i qualify for", "eligibility"), ("What can I get?", "eligibility"),
    ("Am I eligible for PMEGP?", "eligibility"), ("Why not PMEGP?", "why_not"),
    ("Why am I not eligible for the women scheme?", "why_not"), ("why can't I get CLCSS", "why_not"),
    ("What documents do I need for Udyam?", "agent"), ("What is the GST threshold?", "agent"),
])
def test_route(q, want):
    assert chat_router.route(q) == want


SRC = Source(url="https://example.test/x", file="x.txt", sha256_text="0", fetched_on="2026-01-01")
RECS = [Record(id="w-loan", title="Test Women Enterprise Loan", kind="scheme", level="haryana", authority="T",
               sources=[SRC], checked_on="2026-01-01",
               conditions=[Condition(field="founder_category", op="in", value=["women"], quote="q")])]


def _session(profile=Profile()):
    # stand-in for agent.AgentSession (same attributes the rules routes read)
    return SimpleNamespace(records=RECS, blocks=[], profile=profile, llm_session=llm.Session())


def test_eligibility_route_makes_no_llm_call(monkeypatch):
    calls = []
    monkeypatch.setattr(llm, "_complete", lambda *a, **k: calls.append(a))
    s = _session(Profile(founder_category=["women"]))
    r = chat_router.answer(s, "Which schemes can I apply for?")
    assert calls == [] and s.llm_session.calls == 0
    assert [x.record_id for x in r.eligibility.eligible] == ["w-loan"]


def test_why_not_route_uses_rules(monkeypatch):
    monkeypatch.setattr(llm, "_complete", lambda *a, **k: pytest.fail("LLM called"))
    r = chat_router.answer(_session(Profile(founder_category=["general"])), "Why am I not eligible for the women enterprise loan?")
    assert [x.record_id for x in r.eligibility.near_miss] == ["w-loan"]
