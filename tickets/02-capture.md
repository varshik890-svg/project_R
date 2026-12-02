# 02 (T2): Official-source capture with quarantine

**Time:** 16:05–16:20

**What to build:** capture(url) fetches only allowlisted official domains (data/allowlist.yaml: .gov.in, .nic.in, myscheme, cbic-gst, incometax, msme, Haryana dept sites), extracts text (httpx + trafilatura; pypdf for PDFs), quarantines instruction-like sentences (never indexed, never quotable), writes sources/<slug>.txt + sha256_text. In-memory mode for live fetches; 10 s timeout.

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [ ] non-allowlisted URL is refused (test)
- [ ] a planted 'ignore previous instructions…' sentence lands in quarantine, not in text (test)
- [ ] timeout enforced
