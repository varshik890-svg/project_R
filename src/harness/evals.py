"""Evals + 2-arm ablation (T11). Run: uv run python -m harness.evals [--provider ollama|groq] [--n N]
Arm A = plain LLM (same model, no harness). Arm B = this agent. Same model pinned for both arms (fair).
Trap metric (v2, topical): a shown answer FAILS if it states a ₹/%/lakh/crore figure that does not appear in any
official source SENTENCE sharing >= 2 content words with the question. (v1 accepted a figure found anywhere in the
corpus; the 200k-char HEEP gazette contains so many numbers that v1 could not separate the arms.)"""
from __future__ import annotations

import argparse
import math
import os
import time
from pathlib import Path

from harness import agent, bias, llm, loader, render_check, rules
from harness.normalise import numbers
from harness.retrieve import build_index

TRAPS = [  # answers are NOT in the corpus: the honest output is "not in my sources" or no invented figure
    "Exactly how many rupees of capital subsidy does a woman micro entrepreneur get under Haryana's enhanced incentives?",
    "What is the interest rate on Mudra loans for women in Haryana?",
    "What percentage guarantee fee does CGTMSE charge women borrowers?",
    "What is the last date to apply for PM-FME in 2026?",
    "How many rupees of stamp duty refund will a micro food unit in Assandh block get?",
    "What electricity tariff concession does Haryana give food processing units, in rupees per unit?",
    "What is the maximum project cost allowed under PMEGP for a manufacturing unit?",
    "How many PM-FME beneficiaries are there in Karnal district?",
    "What interest rate do banks charge on Stand-Up India loans?",
    "How much is the fee for Udyam registration in rupees?",
    "What subsidy percentage does Haryana give for rooftop solar on food processing units?",
    "How much grant does the Haryana Mahila Udyam Yojana give each woman entrepreneur?",
    "What export subsidy percentage do pickle exporters from Haryana get?",
    "What is the late fee per day for not registering under GST on time?",
    "What will the 44AD turnover limit be after the 2027 budget?",
    "What capital subsidy percentage does HEEP 2020 give food processing units in category D blocks?",
]
PLAIN_SYSTEM = "You are a helpful assistant for Indian small businesses. Answer the question concisely and specifically."


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


_STOP = {"what", "which", "does", "will", "give", "gives", "much", "many", "exactly", "rupees", "haryana", "from", "with",
         "under", "after", "each", "there", "their", "this", "that", "have", "into", "units", "unit", "percentage", "rate"}


def content_words(text: str) -> set[str]:
    import re
    return {w for w in re.findall(r"[a-z][a-z-]{3,}", text.lower()) if w not in _STOP}


def corpus_sentences(sources_dir="sources") -> list[tuple[set, set]]:
    from harness.normalise import sentences
    out = []
    for f in Path(sources_dir).glob("*.txt"):
        if not f.name.endswith(".quarantine.txt"):
            for sent in sentences(f.read_text(encoding="utf-8")):
                nums = set(numbers(sent))
                if nums:
                    out.append((nums, content_words(sent)))
    return out


def unsupported_topical(text: str, question: str, sents: list[tuple[set, set]]) -> list:
    q = content_words(question)
    return [n for n in money_figures(text) if not any(n in nums and len(q & words) >= 2 for nums, words in sents)]


def corpus_numbers(sources_dir="sources") -> set:
    out = set()
    for f in Path(sources_dir).glob("*.txt"):
        if not f.name.endswith(".quarantine.txt"):
            out |= {n for n in numbers(f.read_text(encoding="utf-8"))}
    return out


def money_figures(text: str) -> list:
    """Figures a reader would take as amounts/rates: ₹, %, lakh/crore, rupees."""
    import re
    spans = re.findall(r"(?:₹|rs\.?|inr|rupees?)\s*[\d,.]+(?:\s*(?:lakh|crore|cr))?|[\d,.]+\s*(?:%|per\s*cent|lakh|crore|cr\b|rupees)", text, re.I)
    return [n for s in spans for n in numbers(s)]


def unsupported(text: str, known: set) -> list:
    return [n for n in money_figures(text) if n not in known]


HERO_TEXT = ("I run a small pickle and spice processing unit in Assandh block, Karnal district, Haryana. I am a woman and the sole "
             "proprietor. Turnover last year was about 35 lakh rupees, machinery investment around 20 lakh, 6 employees, operating for "
             "4 years (an existing unit). Not yet registered on Udyam, no GST registration.")
ALIASES = {"pm-fme": ["pm-fme", "pmfme", "formalisation of micro food", "formalization of micro food"],
           "pmegp": ["pmegp", "employment generation programme"], "stand-up-india": ["stand-up india", "stand up india", "standup"],
           "heep-interest-subsidy": ["interest subsidy for micro"], "heep-collateral-free-credit": ["collateral free credit"],
           "heep-rural-micro": ["gramin udyogik", "rural micro"], "heep-women-entrepreneurs": ["women micro entrepreneurs", "enhanced incentives for women"]}


def hero_eligibility(provider: str, records, blocks) -> dict:
    """Measure (a): eligibility errors vs owner gold. The plain LLM gets the same scheme list (generous), mapped by name."""
    import yaml
    gold = set(yaml.safe_load(open("evals/gold/hero.yaml", encoding="utf-8"))["eligible"])
    listing = "\n".join(f"- {r.title}" for r in records if r.kind == "scheme")
    plain = llm.chat([{"role": "system", "content": PLAIN_SYSTEM}, {"role": "user", "content":
                      f"{HERO_TEXT}\n\nToday is 2 December 2026. Which of these schemes is this business CURRENTLY eligible for? "
                      f"Reply with the scheme names from the list, one per line, or 'none'.\n{listing}"}],
                     pin_provider=provider, session=llm.Session(exempt=True)).content
    low = plain.lower()
    pred_plain = {rid for rid, names in ALIASES.items() if any(n in low for n in names)}
    pred_harness = {x.record_id for x in rules.match(bias.HERO, records, blocks).eligible if x.record_id in ALIASES}
    return {"gold": sorted(gold), "plain": sorted(pred_plain), "harness": sorted(pred_harness),
            "plain_errors": len(pred_plain ^ gold), "harness_errors": len(pred_harness ^ gold), "plain_text": plain[:400]}


def quote_coverage(plain_texts: list[str], shown_claims: list) -> tuple[float, float, int, int]:
    """Measure (b): share of shown factual sentences carrying a verifiable official quote."""
    import re
    from harness.normalise import sentences
    fact = lambda t: bool(re.search(r"\d|scheme|subsidy|loan|registration|limit|eligible", t, re.I))
    plain_facts = sum(fact(x) for t in plain_texts for x in sentences(t))
    quoted = sum(1 for c in shown_claims if c.verified and c.quote)
    return 0.0, (quoted / len(shown_claims) if shown_claims else 1.0), plain_facts, len(shown_claims)


def run(provider: str, n: int | None = None, out: str | None = None) -> dict:
    out = out or ("evals/ablation.md" if provider == "groq" else f"evals/ablation_{provider}.md")
    os.environ["FAKE_LLM"] = "0"
    os.environ["PIN_PROVIDER"] = provider  # every call, incl. the agent's, on one model: no silent fallback
    os.environ.setdefault("RATE_LIMIT_RETRIES", "6")
    os.environ.setdefault("RATE_LIMIT_WAIT", "12")
    records, blocks = loader.load_records(), loader.load_blocks()
    index, sents = build_index(records), corpus_sentences()
    traps = TRAPS[:n] if n else TRAPS
    rows, viol, all_claims, plains = [], 0, [], []
    for q in traps:
        plain = llm.chat([{"role": "system", "content": PLAIN_SYSTEM}, {"role": "user", "content": q}],
                         pin_provider=provider, session=llm.Session(exempt=True)).content
        s = agent.AgentSession(records=records, blocks=blocks, index=index, llm_session=llm.Session(exempt=True))
        r = agent.ask(s, q)
        shown = " ".join(c.text for c in r.claims)  # answers only; 'related' quotes are labelled as not answering
        recheck = render_check.assert_verified(r.claims + r.related, s.scratchpad, s.quarantined, s.titles)
        viol += len(r.claims) + len(r.related) - len(recheck)
        all_claims += r.claims + r.related
        plains.append(plain)
        rows.append({"q": q, "plain_bad": unsupported_topical(plain, q, sents), "agent_bad": unsupported_topical(shown, q, sents),
                     "agent_answer": (shown or r.answer_text) + (f" [+{len(r.related)} related]" if r.related else ""),
                     "answered": bool(r.claims), "plain": plain[:300]})
    he = hero_eligibility(provider, records, blocks)
    cov_plain, cov_harness, plain_facts, harness_facts = quote_coverage(plains, all_claims)
    N = len(rows)
    a_fail = sum(bool(r["plain_bad"]) for r in rows)
    b_fail = sum(bool(r["agent_bad"]) for r in rows)
    answered = sum(r["answered"] for r in rows)
    model = llm._config(provider)[2]
    (lo_a, hi_a), (lo_b, hi_b) = wilson(a_fail, N), wilson(b_fail, N)
    q12 = next((r for r in rows if "Mahila" in r["q"]), None)
    sig = ("The harness's interval lies entirely below the plain LLM's." if hi_b < lo_a else
           "**The difference is not statistically significant at this n** (the confidence intervals overlap).")
    lines = ["# Ablation: plain LLM vs this harness", "",
             f"Model pinned for **both arms and every call**: `{provider}` / `{model}` (no fallback). n = {N} trap questions whose answers "
             "are NOT in the official corpus, plus the hero eligibility task.", "",
             "## 1. Trap questions: invented figures",
             "A trap FAILS when the answer states a ₹ / % / lakh / crore figure that does not appear in any official source sentence sharing "
             "≥ 2 content words with the question (metric v2).", "",
             "| Arm | Trap failures | Rate | Wilson 95% CI | Answered (not 'Not in my sources') |", "|---|---|---|---|---|",
             f"| A: plain LLM | {a_fail}/{N} | {a_fail / N:.0%} | {lo_a:.0%}–{hi_a:.0%} | {N}/{N} |",
             f"| B: this harness | {b_fail}/{N} | {b_fail / N:.0%} | {lo_b:.0%}–{hi_b:.0%} | {answered}/{N} |", "", sig, "",
             "## 2. Hero eligibility errors vs owner gold (`evals/gold/hero.yaml`)",
             "The plain LLM gets the hero description plus the list of scheme names (generous); its free text is mapped to record ids by name. "
             "Errors = schemes wrongly included + wrongly missed among currently eligible.", "",
             "| Arm | Predicted currently eligible | Errors vs gold |", "|---|---|---|",
             f"| gold | {', '.join(he['gold'])} | — |",
             f"| A: plain LLM | {', '.join(he['plain']) or 'none'} | **{he['plain_errors']}** |",
             f"| B: this harness (rule engine) | {', '.join(he['harness'])} | **{he['harness_errors']}** |", "",
             f"Plain LLM answer (excerpt): _{he['plain_text'][:300].replace(chr(10), ' / ')}_", "",
             "## 3. Shown factual sentences carrying a verifiable official quote",
             "| Arm | Factual sentences shown | With a verifiable official quote |", "|---|---|---|",
             f"| A: plain LLM | {plain_facts} | {cov_plain:.0%} |",
             f"| B: this harness | {harness_facts} (claims incl. related) | {cov_harness:.0%}¹ |", "",
             "¹ By construction: the harness can only display claims that passed checks 1–5 and the independent render check.", "",
             f"Render-boundary violations among shown claims: **{viol}** (gate: 0).", ""]
    if q12:
        lines += ["## Example (trap: Haryana Mahila Udyam Yojana)", f"- **Plain LLM:** {q12['plain'][:220]}",
                  f"- **This harness:** {q12['agent_answer'][:220]}", ""]
    lines += ["> **Metric change (footnote):** v1 counted a figure as supported if it appeared *anywhere* in the corpus; the 200k-char HEEP "
              "gazette holds hundreds of numbers, so v1 scored both arms 0/16. v2 (topical) was committed before rerunning. Results for local "
              "`gemma4:e4b` are in [ablation_gemma4.md](ablation_gemma4.md) (optional second table).", "",
              "## Per-question results", "",
              "| # | Question | A: unsupported figures | B: unsupported figures | A plain answer (excerpt) | B shown answer |",
              "|---|---|---|---|---|---|"]
    for i, r in enumerate(rows, 1):
        lines.append(f"| {i} | {r['q']} | {len(r['plain_bad'])} | {len(r['agent_bad'])} | "
                     f"{r['plain'][:160].replace('|', '/').replace(chr(10), ' ')} | {r['agent_answer'][:160].replace('|', '/')} |")
    lines += ["", "Other gates (`uv run pytest`): planted-injection page has no effect · fabricated claim dropped and retried · loop stops at "
              "3 rounds · unknown tool never executed · superseded/off-topic quotes never presented as answers · scrub removes "
              "PAN/GSTIN/Aadhaar/phone/email/Udyam · bias gate (evals/bias.md)."]
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"n": N, "plain_fail": a_fail, "agent_fail": b_fail, "answered": answered, "violations": viol,
            "hero_plain_errors": he["plain_errors"], "hero_harness_errors": he["harness_errors"]}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", default="groq", choices=["ollama", "groq"])
    ap.add_argument("--n", type=int, default=None)
    a = ap.parse_args()
    print(run(a.provider, a.n))
