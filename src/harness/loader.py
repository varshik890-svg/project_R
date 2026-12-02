"""Load records/blocks and reject any whose quotes or prose fail checks 1-5 (ticket T1)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from urllib.parse import urlparse

import yaml

from harness.normalise import numbers, sentences, verify_quote, verify_span
from harness.schema import Block, Record

DOMAINS_SUFFIX = (".gov.in", ".nic.in")
DOMAINS_EXACT = ("myscheme.gov.in",)


def _record_files(dir) -> list[Path]:
    d = Path(dir)
    return sorted([*d.glob("*.yaml"), *d.glob("*.yml")]) if d.is_dir() else []


def _load_record(path: Path) -> Record:
    return Record.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))


def load_records(dir="data/records") -> list[Record]:
    return [_load_record(p) for p in _record_files(dir)]


def load_blocks(path="data/blocks.yaml") -> list[Block]:
    p = Path(path)
    if not p.is_file():
        return []
    return [Block.model_validate(b) for b in (yaml.safe_load(p.read_text(encoding="utf-8")) or [])]


def source_text(record: Record, sources_dir="sources") -> str:
    return "\n\n".join((Path(sources_dir) / s.file).read_text(encoding="utf-8") for s in record.sources)


def _quarantine_file(file: str, sources_dir) -> list[str]:
    p = Path(sources_dir) / file
    q = p.with_name(p.stem + ".quarantine.txt")
    return [l.strip() for l in q.read_text(encoding="utf-8").splitlines() if l.strip()] if q.is_file() else []


def quarantined(record: Record, sources_dir="sources") -> list[str]:
    return [l for s in record.sources for l in _quarantine_file(s.file, sources_dir)]


def _allowlist(path) -> tuple[tuple[str, ...], tuple[str, ...]]:
    p = Path(path)
    if p.is_file():
        d = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        return tuple(d.get("domains_suffix", DOMAINS_SUFFIX)), tuple(d.get("domains_exact", DOMAINS_EXACT))
    return DOMAINS_SUFFIX, DOMAINS_EXACT


def _url_allowed(url: str, allowlist_path) -> bool:
    suffix, exact = _allowlist(allowlist_path)
    u = urlparse(url)
    host = (u.hostname or "").lower()
    return u.scheme in ("http", "https") and (host in exact or any(host.endswith(s) for s in suffix))


def _has_number(value, quote: str) -> bool:
    return any(n[0] == round(float(value), 4) for n in numbers(quote))


def check_record(record: Record, sources_dir="sources", allowlist_path="data/allowlist.yaml") -> list[str]:
    try:
        src, qs = source_text(record, sources_dir), quarantined(record, sources_dir)
    except OSError as e:
        return [f"source unreadable: {e}"]
    errors: list[str] = []
    r, b = record, record.benefit
    quotes: list[tuple[str, str]] = []  # (label, quote)
    prose: list[tuple[str, str, str | None]] = [("summary_plain", r.summary_plain, r.quote)]  # (label, text, own quote)
    if r.quote:
        quotes.append(("quote", r.quote))
    if r.superseded_quote:
        quotes.append(("superseded_quote", r.superseded_quote))
    elif r.superseded_by:
        errors.append("superseded_by needs a verbatim superseded_quote")
    if b:
        quotes.append(("benefit.quote", b.quote))
        prose.append(("benefit.text", b.text, b.quote))
        if b.max_inr is not None and not _has_number(b.max_inr, b.quote):
            errors.append(f"benefit.max_inr {b.max_inr:g} not in benefit.quote")
    for i, c in enumerate(r.conditions):
        quotes.append((f"conditions[{i}].quote", c.quote))
        if isinstance(c.value, (int, float)) and not isinstance(c.value, bool) and not _has_number(c.value, c.quote):
            errors.append(f"conditions[{i}].value {c.value} not in its quote")
    for i, u in enumerate(r.unmodelled_conditions):
        quotes.append((f"unmodelled_conditions[{i}].quote", u.quote))
        prose.append((f"unmodelled_conditions[{i}].text", u.text, u.quote))
    for i, t in enumerate(r.thresholds):
        quotes.append((f"thresholds[{i}].quote", t.quote))
        prose.append((f"thresholds[{i}].consequence_plain", t.consequence_plain, t.quote))
        if not _has_number(t.limit, t.quote):
            errors.append(f"thresholds[{i}].limit {t.limit:g} not in its quote")
    for name in ("documents", "steps"):
        for i, d in enumerate(getattr(r, name)):
            quotes.append((f"{name}[{i}].quote", d.quote))
            prose.append((f"{name}[{i}].text", d.text, d.quote))

    for label, q in quotes:
        ok, why = verify_quote(q, src, quarantined=qs)
        if not ok:
            errors.append(f"{label}: {why}")
    all_quotes = [q for _, q in quotes]
    for label, text, own in prose:
        for sent in sentences(text):
            order = ([own] if own else []) + [q for q in all_quotes if q != own]
            results = [verify_span(sent, q, src, quarantined=qs, title=r.title) for q in order]
            if not any(ok for ok, _ in results):
                why = results[0][1] if results else "no quotes to verify against"
                errors.append(f"{label}: {sent!r} unsupported ({why})")
    if r.apply_url and not _url_allowed(r.apply_url, allowlist_path):
        errors.append(f"apply_url not on an allowlisted official domain: {r.apply_url}")
    return errors


def check_blocks(blocks: list[Block], records: list[Record], sources_dir="sources") -> list[str]:
    url_file = {s.url: s.file for r in records for s in r.sources}
    index = Path(sources_dir) / "index.json"
    if index.is_file():
        url_file.update(json.loads(index.read_text(encoding="utf-8")))
    errors = []
    for b in blocks:
        f = url_file.get(b.source)
        f = Path(f).name if f else f  # index.json stores 'sources/<file>'
        if not f or not (Path(sources_dir) / f).is_file():
            errors.append(f"block {b.district}/{b.block}: no source file for {b.source}")
            continue
        ok, why = verify_quote(b.quote, (Path(sources_dir) / f).read_text(encoding="utf-8"),
                               quarantined=_quarantine_file(f, sources_dir))
        if not ok:
            errors.append(f"block {b.district}/{b.block}: {why}")
    return errors


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m harness.loader")
    ap.add_argument("--check", action="store_true", required=True)
    ap.add_argument("--records", default="data/records")
    ap.add_argument("--blocks", default="data/blocks.yaml")
    ap.add_argument("--sources", default="sources")
    ap.add_argument("--allowlist", default="data/allowlist.yaml")
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):  # Windows consoles can't print ₹
        sys.stdout.reconfigure(errors="replace")
    records, rejects, seen = [], 0, set()
    for p in _record_files(a.records):
        try:
            rec = _load_record(p)
        except Exception as e:  # invalid YAML or schema
            print(f"{p.name}: REJECT invalid: {e}")
            rejects += 1
            continue
        errs = check_record(rec, a.sources, a.allowlist)
        if rec.id in seen:
            errs.append(f"duplicate id {rec.id}")
        seen.add(rec.id)
        records.append(rec)
        for e in errs:
            print(f"{rec.id}: {e}")
        rejects += bool(errs)
    try:
        blocks = load_blocks(a.blocks)
        block_errs = check_blocks(blocks, records, a.sources)
    except Exception as e:
        blocks, block_errs = [], [f"blocks file invalid: {e}"]
    for e in block_errs:
        print(e)
    rejects += len(block_errs)
    print(f"records={len(records)} blocks={len(blocks)} rejects={rejects}")
    return 1 if rejects else 0


if __name__ == "__main__":
    sys.exit(main())
