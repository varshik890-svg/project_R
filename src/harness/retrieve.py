"""BM25Plus retrieval over captured official sources (T6)."""
from __future__ import annotations

import json
import re
from pathlib import Path

from rank_bm25 import BM25Plus

from harness.normalise import normalise, sentences
from harness.schema import Chunk, Record

_TOKEN = re.compile(r"[a-z0-9₹]+")
CHUNK_SENTENCES = 5  # shortcut: fixed 5-sentence windows (a quote across a window edge won't verify), upgrade to quote-aware chunking if recall drops


def tokens(text: str) -> list[str]:
    return _TOKEN.findall(normalise(text))


def chunk_text(text: str, prefix: str, source_url: str, tier: str = "official", fetched_at: str | None = None) -> list[Chunk]:
    sents = sentences(text)
    out = []
    # windows overlap by 2 sentences so most quotes sit whole inside one chunk
    for i in range(0, max(len(sents), 1), CHUNK_SENTENCES - 2):
        body = " ".join(sents[i:i + CHUNK_SENTENCES]).strip()
        if body:
            out.append(Chunk(chunk_id=f"{prefix}#{len(out)}", text=body, source_url=source_url, tier=tier, fetched_at=fetched_at))
        if i + CHUNK_SENTENCES >= len(sents):
            break
    return out


class Index:
    def __init__(self, chunks: list[Chunk]):
        self.chunks = chunks
        self.by_id = {c.chunk_id: c for c in chunks}
        self.bm25 = BM25Plus([tokens(c.text) for c in chunks]) if chunks else None

    def search(self, query: str, k: int = 6) -> list[tuple[Chunk, float]]:
        if not self.bm25:
            return []
        scores = self.bm25.get_scores(tokens(query))
        ranked = sorted(range(len(scores)), key=lambda i: (-scores[i], i))[:k]
        return [(self.chunks[i], float(scores[i])) for i in ranked if scores[i] > 0]


def build_index(records: list[Record], sources_dir: str = "sources") -> Index:
    """One chunk set per source file; each chunk tagged with the records citing that file."""
    root = Path(sources_dir)
    files: dict[str, dict] = {}
    for r in records:
        for s in r.sources:
            f = files.setdefault(s.file, {"url": s.url, "tier": s.tier, "records": set(), "tags": set()})
            f["records"].add(r.id)
            f["tags"].update(r.tags)
    chunks: list[Chunk] = []
    for name in sorted(files):
        p = root / Path(name).name if not (root / name).exists() else root / name
        if not p.exists():
            continue
        meta = files[name]
        for c in chunk_text(p.read_text(encoding="utf-8"), Path(name).stem, meta["url"], meta["tier"]):
            c.record_ids = sorted(meta["records"])
            c.tags = sorted(meta["tags"])
            chunks.append(c)
    return Index(chunks)


def chunk_payload(chunks: list[Chunk], max_chars: int = 500) -> str:
    """What a tool returns to the model: ids + text, nothing else it could misuse."""
    return json.dumps([{"chunk_id": c.chunk_id, "source_url": c.source_url, "tier": c.tier, "text": c.text[:max_chars]} for c in chunks], ensure_ascii=False)
