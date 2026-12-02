"""Text normalisation and the five span checks every shown fact must pass (ticket T1)."""
from __future__ import annotations

import re
import unicodedata

_QUOTES = str.maketrans({"‘": "'", "’": "'", "‚": "'", "‛": "'", "′": "'",
                         "“": '"', "”": '"', "„": '"', "″": '"',
                         "‐": "-", "‑": "-", "‒": "-", "–": "-", "—": "-",
                         "―": "-", "−": "-"})


def normalise(text: str) -> str:
    t = unicodedata.normalize("NFKC", text).lower().translate(_QUOTES)
    t = re.sub(r"\b(?:rs\b\.?|inr\b)\s*", "₹", t)
    t = re.sub(r"₹\s+", "₹", t)
    t = re.sub(r"(?<=\d),(?=\d)", "", t)
    return re.sub(r"\s+", " ", t).strip()


_ABBREV = {"rs", "no", "nos", "i.e", "e.g", "viz", "mr", "mrs", "ms", "dr", "smt", "sh", "shri", "govt",
           "dept", "vs", "approx", "sr", "u/s", "cl", "para", "sec", "art"}


def sentences(text: str) -> list[str]:
    """Split on blank lines and on . ! ? followed by whitespace, unless the word before is an abbreviation."""
    out: list[str] = []
    for para in re.split(r"\n\s*\n", text):
        start = 0
        for m in re.finditer(r"[.!?][\"')\]]*\s+", para):
            word = para[start:m.start()].rsplit(None, 1)[-1:] or [""]
            if m.group()[0] == "." and word[0].lower().lstrip("(\"'") in _ABBREV:
                continue
            out.append(para[start:m.end()])
            start = m.end()
        out.append(para[start:])
    return [s for s in (re.sub(r"\s+", " ", s).strip() for s in out) if s]


NEGATORS: dict[str, tuple[str, ...]] = {
    "neg": ("not", "no", "never", "ineligible", "cannot", "nor", "n't"),
    "limit": ("only", "solely", "exclusively"),
    "exclude": ("except", "excluding", "without", "other than", "unless"),
    "condition": ("subject to", "provided that"),
    "exempt": ("exempt", "exempted", "exemption"),
}
# comparative bounds are limits on a number, not negation
_BOUNDS = re.compile(r"\b(?:(?:does|do|shall|should|will|must|is|are)\s+)?not\s+(?:exceed(?:ing|s)?|more than|less than|above|below)\b"
                     r"|\bup\s*to\b")


def negator_classes(text: str) -> set[str]:
    t = _BOUNDS.sub(" ", normalise(text))
    found = set()
    for cls, words in NEGATORS.items():
        for w in words:
            pat = r"n't\b" if w == "n't" else r"\bno\b(?!\.)" if w == "no" else rf"\b{re.escape(w)}\b"
            if re.search(pat, t):
                found.add(cls)
    return found


def _spans(source_text: str) -> tuple[str, list[tuple[int, int]]]:
    parts, spans, pos = [], [], 0
    for s in sentences(source_text):
        n = normalise(s)
        parts.append(n)
        spans.append((pos, pos + len(n)))
        pos += len(n) + 1
    return " ".join(parts), spans


def expand_to_sentence(quote: str, source_text: str) -> str | None:
    q = normalise(quote)
    joined, spans = _spans(source_text)
    i = joined.find(q) if q else -1
    if i < 0:
        return None
    return " ".join(joined[a:b] for a, b in spans if a < i + len(q) and b > i)


# ---- numbers ----
_NUM = re.compile(r"(?P<date>\b\d{1,2}[./-]\d{1,2}[./-]\d{2,4}\b)"
                  r"|₹?(?P<n>\d+(?:\.\d+)?)(?:\s*(?P<mult>lakhs?|lacs?|crores?|cr)\b)?(?P<pct>\s*%)?")
_TOKEN = re.compile(_NUM.pattern + r"|(?P<w>[a-z]+)")
_MULT = {"lakh": 1e5, "lakhs": 1e5, "lac": 1e5, "lacs": 1e5, "crore": 1e7, "crores": 1e7, "cr": 1e7}
STOPWORDS = set("""a an the and or of to in on for by with at from as is are be been was were will shall
should may must can this that these those it its their there which who whom whose under up per upto into
than such any all each every other so if then also has have had do does did get gets per lakh lakhs lac
lacs crore crores cr rs inr i e g""".split())


def _num_key(m: re.Match) -> tuple:
    if m.group("date"):
        return (m.group("date"), False)
    return (round(float(m.group("n")) * _MULT.get(m.group("mult") or "", 1), 4), bool(m.group("pct")))


def numbers(text: str) -> list[tuple]:
    return [_num_key(m) for m in _NUM.finditer(normalise(text))]


def _stem(w: str) -> str:
    return w[:-1] if len(w) > 3 and w.endswith("s") else w


def _tokens(norm: str) -> list[tuple[str, object]]:
    return [("w", m.group("w")) if m.group("w") else ("n", _num_key(m)) for m in _TOKEN.finditer(norm)]


def _context(toks: list, i: int, k: int = 3) -> set[str]:
    """Up to k content words each side of token i, stopping at another number."""
    ctx: set[str] = set()
    for step in (-1, 1):
        j, got = i + step, 0
        while 0 <= j < len(toks) and got < k and toks[j][0] == "w":
            if toks[j][1] not in STOPWORDS:
                ctx.add(_stem(toks[j][1]))
                got += 1
            j += step
    return ctx


def _check_numbers(claim: str, sentence: str) -> str | None:
    ct, st = _tokens(normalise(claim)), _tokens(sentence)
    for i, (kind, key) in enumerate(ct):
        if kind != "n":
            continue
        hits = [j for j, t in enumerate(st) if t == ("n", key)]
        if not hits:
            return f"number {key[0]} not in source sentence"
        cctx = _context(ct, i)
        if cctx and not any(cctx & _context(st, j) for j in hits):
            return f"number {key[0]} bound to different words in source"
    return None


# ---- containment ----
CATEGORY_TERMS = ("women", "woman", "sc", "st", "scheduled caste", "scheduled tribe", "obc", "ex-servicemen",
                  "minority", "micro", "small", "medium", "backward")
WIDENERS = ("all", "any", "every", "anyone", "everyone")


def _words(norm: str) -> set[str]:
    return {_stem(w) for w in re.findall(r"[a-z]+", norm)}


def _check_containment(claim: str, sentence: str, title: str) -> str | None:
    nclaim, hay = normalise(claim), sentence + " " + normalise(title)
    hay_words = _words(hay)
    raw = re.findall(r"[A-Za-z][A-Za-z'-]*", claim)
    for i, w in enumerate(raw):
        if (i > 0 and w[0].isupper() and len(w) > 1) or (len(w) > 1 and w.isupper()):
            if not _words(normalise(w)) <= hay_words:
                return f"name '{w}' not in source sentence or title"
    terms = [rf"\b{re.escape(t)}\b" for t in CATEGORY_TERMS] + [r"\bcategory [a-d]\b"]
    for pat in terms:
        for m in re.finditer(pat, nclaim):
            if not re.search(rf"\b{re.escape(m.group())}\b", hay):
                return f"category '{m.group()}' not in source sentence or title"
    for w in WIDENERS:
        if re.search(rf"\b{w}\b", nclaim) and not re.search(rf"\b{w}\b", sentence):
            return f"widening word '{w}' not in source sentence"
    content = [_stem(w) for w in re.findall(r"[a-z]+", nclaim) if w not in STOPWORDS and len(w) > 1]
    if content and sum(w in hay_words for w in content) / len(content) < 0.5:
        return "claim is off-topic for the source sentence"
    return None


def verify_quote(quote: str, source_text: str, *, quarantined=()) -> tuple[bool, str | None]:
    """Checks 1 and 5 only (used for stored quotes)."""
    try:
        sent = expand_to_sentence(quote, source_text)
        if sent is None:
            return False, "1 verbatim: quote not found in source"
        return _check_clean(sent, quarantined)
    except Exception as e:  # fail closed
        return False, f"error: {e!r}"


def _check_clean(sent: str, quarantined) -> tuple[bool, str | None]:
    for q in quarantined:
        nq = normalise(q)
        if nq and (nq in sent or sent in nq):
            return False, "5 clean: overlaps a quarantined sentence"
    return True, None


def verify_span(claim_text: str, quote: str, source_text: str, *, quarantined=(), title: str = "") -> tuple[bool, str | None]:
    try:
        sent = expand_to_sentence(quote, source_text)
        if sent is None:
            return False, "1 verbatim: quote not found in source"
        if r := _check_numbers(claim_text, sent):
            return False, "2 numbers: " + r
        if (c := negator_classes(claim_text)) != (s := negator_classes(sent)):
            return False, f"3 polarity: claim {sorted(c)} vs source {sorted(s)}"
        if r := _check_containment(claim_text, sent, title):
            return False, "4 containment: " + r
        return _check_clean(sent, quarantined)
    except Exception as e:  # fail closed
        return False, f"error: {e!r}"
