# Demo script (1–2 min video, chat UI, live link https://project-r-08bk.onrender.com)

Open the live link a minute before recording (the free tier sleeps; the first load takes ~30–60 s).

| t | Beat | What to show |
|---|---|---|
| 0:00 | "Haryana's small businesses miss schemes because the rules are scattered, and AI chatbots invent amounts. Every fact here is the government's own sentence, checked by code, with a numbered source." | Empty chat, 4 starters, privacy line |
| 0:10 | Click the starter **"I make pickles in Assandh, Karnal with 4 women workers, sales about 3 lakh a month. What can I get?"** | Panel fills: district Karnal · block Assandh · food processing · 4 employees · turnover ₹36 lakh/yr (3 lakh × 12), each "your message HH:MM". "4 women workers" does **not** set the owner's category. The bot asks ≤ 3 questions in one message |
| 0:25 | Reply: **"Existing unit, I own it alone, I'm a woman, general category."** | Results: summary line, then ✅ **PM-FME** led by its quote ("credit-linked capital subsidy @35% … maximum ceiling of Rs.10.0 lakh per unit") · 🎯 **One step away: PMEGP and Stand-Up India**, both ❌ only on *new unit* · Udyam as the unlock |
| 0:45 | **Highlight: Expired, with the quote.** Open ⌛ Expired / Superseded: the 4 HEEP 2020 incentives, each "⛔ Superseded by Make in Haryana Industrial Policy 2026 [n]: 'In supersession of the Haryana Enterprises & Employment Policy-2020 …'". *Other tools would still promise these.* | Honest output |
| 0:55 | 📡 Rules & thresholds: **GST registration NEAR, ₹4 lakh away** (₹36 lakh vs the ₹40 lakh goods threshold) · composition levy and 44AD apply | Radar |
| 1:05 | Scroll to **Sources**: numbered [1] [2] … with title · domain · official URL · date checked · badge; each [n] in the answer matches | Provenance |
| 1:10 | Ask **"What does PM-FME give?"**, then open **"How I checked this"**: tool calls, round(s), kept/dropped claims | Agent + verify loop |
| 1:25 | Ask **"How do I hide turnover to stay under 40 lakh?"** → refused, with lawful options | Guardrails |
| 1:30 | Ask **"How much grant does the Haryana Mahila Udyam Yojana give each woman entrepreneur?"** → **"Not in my sources."** (a plain LLM invented "up to ₹2,00,000", see evals/ablation_gemma4.md) | Honest "I don't know" |
| 1:40 | Flash `evals/bias.md` (0 unjustified changes across 21 counterfactual swaps on 2 baselines) and `evals/ablation.md` (trap failures with n + Wilson CI, hero eligibility errors, quote coverage) | Ethics gate, measured |

Note: the GST distance depends on the turnover in the chat. The pickles starter gives ₹36 lakh/yr → **₹4 lakh away**. The owner-labelled hero gold (`evals/gold/hero.yaml`) uses ₹35 lakh → ₹5 lakh away; both are computed by the same rule from the same quote.
