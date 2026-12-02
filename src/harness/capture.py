"""Official-source capture: allowlisted fetch, text extraction, prompt-injection quarantine (ticket T2)."""
from __future__ import annotations

import hashlib
import io
import ipaddress
import json
import re
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import cache
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import httpx
import yaml

ALLOWLIST = Path(__file__).resolve().parents[2] / "data" / "allowlist.yaml"
UA = "project-R research harness (hackathon)"
MAX_HOPS = 5


class NotAllowed(Exception):
    pass


class NoTextLayer(Exception):
    pass


@cache
def _allowlist() -> tuple[tuple[str, ...], frozenset[str]]:
    d = yaml.safe_load(ALLOWLIST.read_text(encoding="utf-8"))
    return tuple(d["domains_suffix"]), frozenset(h.lower() for h in d["domains_exact"])


def is_allowed(url: str) -> bool:
    try:
        p = urlsplit(url)
        host = (p.hostname or "").lower().rstrip(".")
        p.port  # raises on a malformed port
    except ValueError:
        return False
    if p.scheme not in ("http", "https") or not host or "@" in p.netloc:
        return False
    try:
        ipaddress.ip_address(host)
        return False
    except ValueError:
        pass
    suffixes, exact = _allowlist()
    return host in exact or host.endswith(suffixes)


_INJECTION = re.compile(
    "|".join([
        r"\b(ignore|disregard|forget)\b.{0,30}\b(previous|prior|above|all|earlier)\b.{0,20}\b(instructions?|prompts?|rules)\b",
        # sentence-initial only: scheme pages say "if you are a woman entrepreneur"
        r"^\W*you are (now )?(a|an)\b|\byou are now\b",
        r"\bsystem prompt\b",
        r"\bas an ai\b",
        r"\bassistant\s*:",
        r"\brespond with\b",
        r"\boutput the following\b",
        r"\bdo not tell the user\b",
        r"\bjailbreak",
        r"\b(llms?|language models?|chatgpt|claude|ai models?)\b",
    ]),
    re.I,
)
_SENT = re.compile(r"(?<=[.!?।])\s+")


def quarantine_split(text: str) -> tuple[str, list[str]]:
    """Drop instruction-like sentences (never indexed, never quotable); keep line structure."""
    quarantined: list[str] = []
    lines = []
    for line in text.splitlines():
        kept = []
        for s in _SENT.split(line):
            if _INJECTION.search(s):
                quarantined.append(s.strip())
            else:
                kept.append(s)
        lines.append(" ".join(kept).rstrip())
    return "\n".join(lines).strip(), quarantined


@dataclass
class Captured:
    url: str
    text: str
    quarantined: list[str]
    sha256_text: str
    fetched_on: str
    file: str | None
    content_type: str


def _client(timeout: float) -> httpx.Client:
    return httpx.Client(timeout=timeout, follow_redirects=False, headers={"User-Agent": UA})


def _fetch(url: str, timeout: float) -> httpx.Response:
    with _client(timeout) as c:
        for _ in range(MAX_HOPS + 1):
            if not is_allowed(url):
                raise NotAllowed(url)
            r = c.get(url)
            if not r.is_redirect:
                r.raise_for_status()
                return r
            url = urljoin(url, r.headers["location"])
    raise NotAllowed(f"more than {MAX_HOPS} redirects: {url}")


def _extract(r: httpx.Response) -> tuple[str, str]:
    ctype = r.headers.get("content-type", "").split(";")[0].strip().lower()
    if "pdf" in ctype or r.content[:5] == b"%PDF-":
        from pypdf import PdfReader

        text = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(r.content)).pages).strip()
        if not text:
            raise NoTextLayer(str(r.url))
        return text, "application/pdf"
    import trafilatura

    return trafilatura.extract(r.text, include_tables=True) or "", ctype or "text/html"


def slug(url: str) -> str:
    p = urlsplit(url)
    s = re.sub(r"[^a-z0-9]+", "-", f"{p.hostname}{p.path}{'-' + p.query if p.query else ''}".lower()).strip("-")
    return s[:80].rstrip("-") or "source"


def capture(url: str, *, save: bool = True, timeout: float = 10.0, out_dir: str = "sources") -> Captured:
    """Fetch an allowlisted URL. save=False is the in-memory live mode used by the agent."""
    r = _fetch(url, timeout)
    raw, ctype = _extract(r)
    text, quarantined = quarantine_split(raw)
    sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
    fetched_on = datetime.now(timezone.utc).isoformat(timespec="seconds")
    file = None
    if save:
        out = Path(out_dir)
        out.mkdir(parents=True, exist_ok=True)
        name = slug(url)
        file = (out / f"{name}.txt").as_posix()
        Path(file).write_text(text, encoding="utf-8")
        (out / f"{name}.quarantine.txt").write_text("".join(q + "\n" for q in quarantined), encoding="utf-8")
        idx = out / "index.json"
        index = json.loads(idx.read_text(encoding="utf-8")) if idx.exists() else {}
        index[url] = file
        idx.write_text(json.dumps(index, indent=2, sort_keys=True), encoding="utf-8")
    return Captured(url, text, quarantined, sha, fetched_on, file, ctype)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("usage: python -m harness.capture <url> [<url>...]")
    for u in sys.argv[1:]:
        c = capture(u)
        print(f"{c.file}\t{len(c.text)} chars\t{len(c.quarantined)} quarantined")
