"""Hero persona must match the owner's gold labels exactly (scheme buckets, thresholds, unlock)."""
import yaml

from harness import bias, loader, rules

GOLD = yaml.safe_load(open("evals/gold/hero.yaml", encoding="utf-8"))


def test_hero_matches_gold():
    records, blocks = loader.load_records(), loader.load_blocks()
    kind = {r.id: r.kind for r in records}
    m = rules.match(bias.HERO, records, blocks)
    schemes = lambda b: sorted(x.record_id for x in getattr(m, b) if kind[x.record_id] == "scheme")
    for b in ("eligible", "near_miss", "possibly", "expired"):
        assert schemes(b) == sorted(GOLD[b]), b
    for x in m.near_miss:
        if x.record_id in GOLD["near_miss_failing_field"]:
            assert [c.field for c in x.conditions if c.state == "fail"] == [GOLD["near_miss_failing_field"][x.record_id]]
    radar = {x.record_id: x for x in m.radar}
    for rid, exp in GOLD["thresholds"].items():
        assert radar[rid].status == exp["status"], rid
        if "distance" in exp:
            assert radar[rid].distance == exp["distance"]
    assert sorted(i for u in m.unlocks for i in u.record_ids) == GOLD["unlocks"]


def test_superseded_is_expired_even_without_end_date():
    records, blocks = loader.load_records(), loader.load_blocks()
    heep = next(r for r in records if r.id == "heep-women-entrepreneurs")
    undated = heep.model_copy(update={"valid_to": "unknown"})  # e.g. an extension moved the date
    rr = rules.why_not(undated.id, bias.HERO, [undated], blocks)
    assert rr.bucket == "expired" and "superseded" in rr.badges
