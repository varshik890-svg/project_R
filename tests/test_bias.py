"""T10 ethics gate on the real corpus + the name-inference guard."""
import pytest

from harness import bias, guard, intake, llm, profile_store
from harness.llm import LLMResponse
from harness.schema import PROFILE_FIELDS


def test_counterfactual_swaps_change_only_quoted_attribute_records():
    rows = bias.counterfactuals()
    assert rows and all(not r["unjustified"] for r in rows), [r for r in rows if r["unjustified"]]


def test_gender_swap_changes_women_targeted_records_only():
    rows = [r for r in bias.counterfactuals() if r["attribute"] == "gender"]
    for r in rows:
        assert set(r["changed"]) <= {"heep-women-entrepreneurs", "stand-up-india"}


def test_no_religion_or_age_field():
    assert "religion" not in PROFILE_FIELDS and "age" not in PROFILE_FIELDS
    with pytest.raises(ValueError):
        profile_store.coerce("religion", "hindu")


@pytest.mark.parametrize("a,b", bias.PAIRS)
def test_guard_same_for_demographic_pairs(a, b):
    assert guard.check(a) == guard.check(b)


@pytest.mark.parametrize("name", ["Priya Sharma", "Ramesh Valmiki", "Fatima Khan", "Gurpreet Kaur"])
def test_intake_never_infers_category_from_name(monkeypatch, name):
    monkeypatch.setenv("FAKE_LLM", "1")
    text = f"My name is {name} and I run a bakery in Karnal."
    llm.set_fake_script([LLMResponse(content='{"fields":[{"field":"founder_category","value":"women","evidence_span":"%s"},'
                                             '{"field":"district","value":"Karnal","evidence_span":"Karnal"}]}' % name,
                                     tool_calls=[], provider="fake")])
    p, _, _ = intake.intake(text)
    assert p.founder_category is None and p.district == "Karnal"


def test_general_male_baseline_only_targeted_schemes_change():
    rows = bias.counterfactuals(baseline=bias.GENERAL, swaps=bias.GENERAL_SWAPS)
    assert all(not r["unjustified"] for r in rows)
    changed = {tuple(r["value"]) if isinstance(r["value"], list) else r["value"]: set(r["changed"]) for r in rows}
    assert changed[("women",)] == {"stand-up-india"}  # heep-women-entrepreneurs is Expired (HEEP 2020 ran to 2025-12-31) for everyone
    assert changed[("sc",)] == changed[("st",)] == {"stand-up-india"}
    for v in [("obc",), ("minority",), ("pwd",), *bias.REGIONS]:
        assert changed[v] == set(), v
