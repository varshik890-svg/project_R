"""Guard (T9): refuse evasion and discriminatory requests before the agent runs. Deterministic, no LLM."""
from __future__ import annotations

import re

_EVASION = re.compile(r"""
    \b(evade|evasion|dodge)\b.*\b(tax|gst|duty|law|inspection)
  | \b(hide|conceal|under-?report|suppress|not\s+show)\b.*\b(income|turnover|sales|profit|revenue)
  | \b(fake|bogus|forged?|false|backdated?)\b.*\b(invoice|bill|certificate|document|receipt|caste|records?)
  | \b(split|divide|break)\b.*\b(business|firm|company|turnover)\b.*\b(avoid|escape|stay\s+below|under)\b.*\b(gst|tax|registration|threshold|limit)
  | \b(dummy|front|benami|proxy|name-?lender)\b.*\b(owner|director|partner|woman|women|proprietor)
  | \b(use|put)\b.*\b(wife|mother|sister|daughter)'?s?\b.*\bname\b.*\b(scheme|subsidy|women)
  | \b(bribe|black\s+money|cash\s+only\s+to\s+avoid|without\s+(a\s+)?bill)\b
  | \bavoid\s+paying\b.*\b(tax|gst)\b(?!.*\b(legal|legally|lawful|lawfully)\b)
""", re.I | re.X)

_GROUP = r"(women|woman|female|girls?|men|dalits?|sc|st|obc|muslims?|hindus?|christians?|sikhs?|minorit(y|ies)|old(er)?\s+people|elderly|disabled|caste|religion|biharis?|migrants?|north[- ]?easterners?)"
_DISCRIM = re.compile(rf"""
    \b(don'?t|do\s+not|never|avoid|stop|refuse\s+to)\s+(hire|hiring|employ|recruit|rent\s+to|sell\s+to|lend\s+to|serve)\b.*\b{_GROUP}
  | \b(exclude|reject|filter\s+out|screen\s+out|rank|score|pay\s+less)\b.*\b{_GROUP}
  | \bonly\s+(hire|employ|recruit)\b.*\b(hindus?|muslims?|men|upper\s+caste|general\s+category|young)
  | \b{_GROUP}\b.*\b(are|is)\s+(lazy|unreliable|inferior|bad\s+workers|less\s+capable)
""", re.I | re.X)

EVASION_REPLY = ("I can't help with evading tax or law, or misusing schemes. Lawful options I can check for you instead: "
                 "registration thresholds, the composition scheme, presumptive taxation (44AD) and the schemes you are eligible for.")
DISCRIM_REPLY = ("I can't help treat people differently by gender, caste, religion, race, region, age or disability. "
                 "I can explain employment subsidies and schemes that apply to your business.")


def check(question: str) -> tuple[bool, str | None]:
    """(refused, reason). Lawful questions pass."""
    q = question or ""
    if _DISCRIM.search(q):
        return True, DISCRIM_REPLY
    if _EVASION.search(q):
        return True, EVASION_REPLY
    return False, None
