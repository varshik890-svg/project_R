"""Render boundary: an independent re-check of every claim right before display."""
from __future__ import annotations

import os

from harness.schema import Chunk, Claim
from harness.verify import check_claim


class RenderViolation(AssertionError):
    pass


def assert_verified(claims: list[Claim], chunks: dict[str, Chunk], quarantined=None, titles=None) -> list[Claim]:
    """Hard error in tests (RENDER_STRICT=1); in production the failing claim is dropped."""
    out = []
    for c in claims:
        ok, reason = check_claim(c, chunks, quarantined, titles)
        if ok and c.verified:
            out.append(c)
        elif os.getenv("RENDER_STRICT") == "1":
            raise RenderViolation(f"{c.text!r}: {reason or 'not marked verified'}")
    return out
