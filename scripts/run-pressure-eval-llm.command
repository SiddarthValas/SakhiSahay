#!/bin/zsh
# Double-click in Finder: family-pressure benchmark with the language-model triage check on (needs GROQ_API_KEY in
# backend/.env). Writes docs/evaluation/family-pressure-current-llm.md and scripts/pressure-eval-llm.log.
cd "$(dirname "$0")/../backend" || exit 1
{
  source .venv/bin/activate || { echo "no backend/.venv"; exit 1; }
  python -m evaluation.run_pressure_eval --split test
  echo "exit code $?"
} 2>&1 | tee ../scripts/pressure-eval-llm.log
echo "Done. You can close this window."
