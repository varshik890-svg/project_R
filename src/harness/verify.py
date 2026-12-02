"""Claim verifier: runs outside the model. Keeps only claims passing checks 1-5 against a chunk the agent actually retrieved."""
from __future__ import annotations

from harness.normalise import verify_span
from harness.schema import Chunk, Claim


def badge_for(chunk: Chunk) -> str:
    return {"live": "live", "mirror": "mirror"}.get(chunk.tier, "official")


def check_claim(claim: Claim, chunks: dict[str, Chunk], quarantined: dict[str, list[str]] | None = None,
                titles: dict[str, str] | None = None) -> tuple[bool, str | None]:
    chunk = chunks.get(claim.chunk_id)
    if chunk is None:
        return False, f"chunk_id {claim.chunk_id!r} was not retrieved in this session"
    if not claim.quote.strip() or not claim.text.strip():
        return False, "empty text or quote"
    title = " ".join((titles or {}).get(r, "") for r in chunk.record_ids)
    q = (quarantined or {}).get(chunk.source_url, [])
    return verify_span(claim.text, claim.quote, chunk.text, quarantined=q, title=title)


def claims(drafts: list[Claim], chunks: dict[str, Chunk], quarantined=None, titles=None) -> tuple[list[Claim], list[Claim]]:
    kept, dropped = [], []
    for c in drafts:
        ok, reason = check_claim(c, chunks, quarantined, titles)
        if ok:
            ch = chunks[c.chunk_id]
            kept.append(c.model_copy(update={"verified": True, "badge": badge_for(ch), "source_url": ch.source_url, "fetched_at": ch.fetched_at}))
        else:
            dropped.append(c.model_copy(update={"verified": False, "drop_reason": reason}))
    return kept, dropped
