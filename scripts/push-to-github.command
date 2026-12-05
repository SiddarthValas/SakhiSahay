#!/bin/zsh
# Double-click in Finder: commits this folder as the new version of github.com/SiddarthValas/SakhiSahay (branch main).
# The old commits stay in the repo's history; files that no longer exist here are removed from the latest version.
# Nothing is pushed until you press Enter.
cd "$(dirname "$0")/.." || exit 1
REPO="https://github.com/SiddarthValas/SakhiSahay.git"

if [ -d .git ]; then
  echo "This folder already has a .git folder. Stopping so nothing is overwritten."; exit 1
fi
command -v git >/dev/null || { echo "git is not installed (run: xcode-select --install)"; exit 1; }

git init -q -b main || exit 1
git remote add origin "$REPO"
echo "Fetching the current version from GitHub..."
git fetch -q origin main || { echo "Could not fetch $REPO"; rm -rf .git; exit 1; }
git reset -q origin/main      # history = GitHub's; the files on disk stay exactly as they are
git add -A

if git diff --cached --name-only | grep -E '(^|/)\.env$'; then
  echo "A .env file was about to be committed. Stopping."; git reset -q; exit 1
fi
if git diff --cached -U0 | grep -E -q 'gsk_[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_-]{30,}'; then
  echo "Something that looks like an API key is in the changes. Stopping."; git reset -q; exit 1
fi

if [ -z "$(git config user.name)" ]; then git config user.name "Siddarth Valasubramanian"; fi
if [ -z "$(git config user.email)" ]; then git config user.email "SiddarthValas@users.noreply.github.com"; fi

echo
echo "Changes against the version on GitHub:"
git diff --cached --name-status | awk '{c[$1]++} END {printf "  added %d, changed %d, removed %d\n", c["A"], c["M"], c["D"]}'
echo "  removed files:"; git diff --cached --name-only --diff-filter=D | sed 's/^/    /' | head -40
echo
read "?Press Enter to commit and push, or close this window to cancel. "

git commit -q -F - <<'MSG' || exit 1
Final-year version: triage, period prediction, PCOS check, privacy modes, evaluation

Adds the safety triage stack (rules, semantic matcher, embedding classifier, optional
gpt-oss-120b), conversation safety, hybrid retrieval with a Hindi/Hinglish glossary,
hierarchical Bayesian period prediction, the PCOS check, Doctor Connect, discreet and
anonymous modes, the redesigned interface, and frozen evaluation sets with results in
docs/evaluation.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_017TWiAz4yHVenhzfYyW6LYf
MSG

echo "Pushing (GitHub may ask you to sign in)..."
git push origin main && echo "Done: https://github.com/SiddarthValas/SakhiSahay"
