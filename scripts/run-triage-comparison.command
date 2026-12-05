#!/bin/zsh
# Double-click in Finder: runs the triage comparison (rules, embedding classifier, Groq 120b/20b and combinations)
# on the selection sets, picks a winner by the pre-registered rule, then scores the unseen v4 set once.
# Output also goes to scripts/triage-comparison-run.log.
cd "$(dirname "$0")/../backend" || exit 1
LOG="../scripts/triage-comparison-run.log"
{
  echo "started $(date)"
  source .venv/bin/activate || { echo "no backend/.venv"; exit 1; }
  pip install -q -r requirements.txt
  python -m evaluation.compare_triage && python -m evaluation.compare_triage --final
  echo "exit code $?"
  echo "finished $(date)"
} 2>&1 | tee "$LOG"
echo "Done. You can close this window."
