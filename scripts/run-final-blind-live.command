#!/bin/zsh
# Double-click in Finder: scores the final blind triage set ONCE with Live AI on (needs GROQ_API_KEY in backend/.env).
# Writes docs/evaluation/triage-final-blind-results-live.md and scripts/final-blind-live.log. Refuses to run twice.
cd "$(dirname "$0")/../backend" || exit 1
{
  source .venv/bin/activate || { echo "no backend/.venv"; exit 1; }
  python -m evaluation.run_final_blind evaluation/final_blind_cases.json --live
  echo "exit code $?"
} 2>&1 | tee ../scripts/final-blind-live.log
echo "Done. You can close this window."
