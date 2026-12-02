#!/usr/bin/env bash
# Deploy to a public Hugging Face Space (owner-approved). Needs `hf auth login` (write token) done by the owner.
# Uploads ONLY app code, corpus and docs: never .env, logs or caches. The Groq key is set by the owner as a Space secret.
set -euo pipefail
SPACE="${1:-varshik890/project-R}"
STAGE="$(mktemp -d)"
cp app.py "$STAGE/"
cp -r src data sources evals docs "$STAGE/"
find "$STAGE" -name "__pycache__" -prune -exec rm -rf {} +
rm -rf "$STAGE/docs/graph"
cat > "$STAGE/requirements.txt" <<'REQ'
pydantic>=2.7
pyyaml>=6
httpx>=0.27
trafilatura>=1.12
pypdf>=4
rank-bm25>=0.2.2
openai>=1.40
python-dotenv>=1
REQ
cat > "$STAGE/README.md" <<'MD'
---
title: project R · Haryana scheme research agent
emoji: 📜
colorFrom: green
colorTo: blue
sdk: gradio
app_file: app.py
python_version: "3.12"
pinned: false
license: apache-2.0
---
Tool-using research agent for Haryana business schemes. Every fact shown is a code-verified quote from an official source.
Source, harness design and bias tests: https://github.com/varshik890-svg/project_R (roadtoycmu).
Not legal or tax advice. Don't enter names, PAN, GSTIN or Aadhaar.
MD
uvx --from huggingface_hub hf repos create "$SPACE" --type space --sdk gradio --no-private --exist-ok
uvx --from huggingface_hub hf upload "$SPACE" "$STAGE" . --repo-type space --commit-message "deploy project R"
echo "Live: https://huggingface.co/spaces/$SPACE  (add GROQ_API_KEY + GROQ_MODEL=openai/gpt-oss-120b as Space secrets)"
