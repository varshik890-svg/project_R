"""The page must import and render the hero flow (guards against shipping a broken app.py)."""
from harness.schema import AskResult, Claim, NOT_IN_SOURCES


def test_app_imports_and_hero_confirm_renders():
    import app
    vals = ["Karnal", "Assandh", "manufacturing", "food_processing", "35 lakh", "20 lakh", "6", "proprietorship", "women", "4",
            "false", "false", "false"]
    _, _, res = app.on_confirm(None, *vals)
    assert "## ✅ Eligible (1)" in res and "PM Formalisation" in res
    assert "Superseded by Make in Haryana Industrial Policy 2026 (26 May 2026)" in res


def test_related_rendering():
    import app
    c = Claim(text="t", chunk_id="x", quote="q", badge="superseded", verified=True, source_url="https://example.gov.in")
    out = app.render_answer(AskResult(answer_text=NOT_IN_SOURCES, related=[c]))
    assert "Not in my sources" in out and "Related, but doesn't answer your question" in out and "Superseded" in out
