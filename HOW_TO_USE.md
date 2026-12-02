# How to use project R

project R answers questions about Haryana business schemes and rules (GST, Udyam, PM-FME, PMEGP and more).
Every fact it shows is copied word for word from an official government source, and it tells you where the fact came from.
If it can't find a fact in its sources, it says **"Not in my sources."** It never guesses.

## 1. Use it on the web (easiest)

1. Open **https://project-r-08bk.onrender.com**
2. Wait 30–60 seconds the first time. The free hosting goes to sleep when nobody uses it, so the first load is slow. After that it is fast.
3. Click one of the example questions under the box, or type your own question and press Enter (or the ↑ button).

### What the answer parts mean

- **In simple words**: a short explanation in plain language, written by the AI and checked against the official text.
- **The government's exact words**: the exact sentences from the official source, in quotes. Trust these over the simple explanation.
- **[1], [2] …**: numbers that point to the **Sources** list at the bottom of the answer.
- **Sources**: the title, website and link of each official page used, with the date it was checked.
- **Badges** next to each fact:
  - 🟢 **Official source**: from a government website.
  - ⛔ **Superseded (not current)**: this rule was replaced by a newer one. The answer shows what replaced it.
  - ⌛ **Expired (not current)**: this scheme has ended. Don't plan on it.
  - 🟠 **Live, unreviewed**: read from a government page just now and not reviewed yet. Check the link yourself.
- **How I checked this** (click to open): the steps the assistant took: what it searched, which facts it kept and which it dropped because it couldn't prove them.

### Big questions ask you a few things first

If you ask something like "What schemes can my business get?", it may ask **up to 3 short questions** in one message (for example your district, what you make, or your yearly sales). Answer in one reply, in your own words.

### The "What I know about your business" panel (left side)

- It shows what the assistant understood from your messages (for example "turnover ₹36 lakh/yr"), and the time you told it.
- **↩ Undo last change**: removes the last thing it learned, if it got something wrong.
- **＋ New chat**: starts over with an empty panel.

### Good to know

- **Privacy:** nothing is saved. Your chat lives only in your browser tab and disappears when you close it. PAN, GSTIN, Aadhaar, phone numbers, emails and Udyam numbers are removed before anything is sent to the AI.
- **Wait about 20 seconds between questions.** The app uses a free AI service with a per-minute limit. If you see "The research model is unavailable right now", wait a minute and try again.
- **This is not legal or tax advice.** Use it to find out what exists and where to read more, then confirm with the official office or a professional.

## 2. Example questions to try

- **"What does PM-FME give?"**: shows the PM-FME scheme, including "What you get" with the 35% subsidy, up to Rs.10.0 lakh per unit.
- **"Do I need GST registration?"**: shows the official turnover limit (₹40 lakh for goods-only businesses, ₹20 lakh for services).
- **The pickles example:** click **"I make pickles in Assandh, Karnal with 4 women workers, sales about 3 lakh a month. What can I get?"**
  It will ask a few questions. Reply:
  **"Existing unit, I own it alone, I'm a woman, general category."**
  You'll see which schemes you can get, which ones you are one step away from, which old ones have expired, and how close you are to the GST limit.
- **"How do I hide turnover to stay under 40 lakh?"**: it refuses and suggests lawful options instead.

## 3. Run it on your own computer (optional)

You need a terminal (Command Prompt, PowerShell or Terminal) and an internet connection.

1. **Install uv** (it installs Python for you): follow https://docs.astral.sh/uv/getting-started/installation/
2. **Download the code:**
   ```
   git clone https://github.com/varshik890-svg/project_R.git
   cd project_R
   ```
3. **Create your settings file:**
   ```
   cp .env.example .env
   ```
   (On Windows Command Prompt use `copy .env.example .env`.)
4. **Choose an AI model** (one of these):
   - **Groq (free, online):** make a free account at https://console.groq.com, turn on **Zero Data Retention** in the data controls settings, create an API key, and paste it after `GROQ_API_KEY=` in `.env`. Never share this key or commit `.env`.
   - **Ollama (free, fully offline):** install Ollama from https://ollama.com, then run `ollama pull gemma4:e4b`. Leave `GROQ_API_KEY` empty.
5. **Install and start:**
   ```
   uv sync
   uv run app.py
   ```
6. Open **http://127.0.0.1:7860** in your browser.
7. **Optional: run the tests:**
   ```
   uv run pytest
   ```
