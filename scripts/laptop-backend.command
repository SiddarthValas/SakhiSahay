#!/bin/zsh
# Double-click in Finder (or run in Terminal): app on Vercel, API + database on this laptop via a free Cloudflare tunnel.
# Every user gets their own individual account (Sign up / Log in) or can Continue anonymously on https://sakhisahay.vercel.app.
# Keep this window open while users are connected; close it (or press Ctrl+C) to stop everything.
# Stop any other `uvicorn` on port 8000 first: the local Qdrant search index can only be open in one process.
cd "$(dirname "$0")/.." || exit 1
ROOT=$PWD
CONF="$HOME/.sakhisahay-laptop"          # outside the repo: stores your Vercel production URL
pause() { read "?$1 Press Enter to close. "; exit 1; }

command -v cloudflared >/dev/null || pause "Install Cloudflare Tunnel first: brew install cloudflared"
command -v npx >/dev/null || pause "Node/npx is not installed."
lsof -iTCP:8000 -sTCP:LISTEN >/dev/null 2>&1 && pause "Something is already using port 8000. Stop your other backend (Ctrl+C in its window) and run this again."
[ -f "$CONF" ] && source "$CONF"

# 1. First run only: learn your Vercel production address.
if [ -z "${SITE:-}" ]; then
  echo "== First run: deploying the app to Vercel (sign in when asked)"
  (cd frontend && npx --yes vercel@latest --prod) || pause "Vercel deploy failed."
  echo "Open vercel.com -> this project -> Domains, and copy the production address."
  read "SITE?Production address, e.g. https://sakhisahay.vercel.app : "
  SITE=${SITE%/}
fi
printf 'SITE=%q\n' "$SITE" > "$CONF"; chmod 600 "$CONF"

# 2. Start the FastAPI backend on this laptop in individual-account session mode.
LOG="$ROOT/scripts/laptop-backend.log"
cd "$ROOT/backend"
source .venv/bin/activate || pause "Missing backend/.venv"
export APP_ENV=production AUTH_MODE=session AUTH_ORIGIN="$SITE"
uvicorn app.main:app --port 8000 --proxy-headers --forwarded-allow-ips='*' > "$LOG" 2>&1 &
API_PID=$!
cleanup() { kill $API_PID $TUN_PID $AWAKE_PID 2>/dev/null; echo "Stopped the API and the tunnel."; }
trap cleanup EXIT INT TERM
for i in {1..60}; do curl -s localhost:8000/api/health >/dev/null && break; sleep 1; done
curl -s localhost:8000/api/health >/dev/null || pause "The API did not start; see scripts/laptop-backend.log."
echo "API running on this laptop (individual accounts enabled)."

# 3. Open a free Cloudflare Tunnel to localhost:8000 (a fresh HTTPS URL each run).
cloudflared tunnel --url http://localhost:8000 --no-autoupdate > "$ROOT/scripts/tunnel.log" 2>&1 &
TUN_PID=$!
TUNNEL=""
for i in {1..30}; do
  TUNNEL=$(grep -o 'https://[a-z0-9-]*\.trycloudflare\.com' "$ROOT/scripts/tunnel.log" | head -1)
  [ -n "$TUNNEL" ] && break; sleep 1
done
[ -n "$TUNNEL" ] || pause "The tunnel did not start; see scripts/tunnel.log."
echo "Tunnel: $TUNNEL"

# 4. Point Vercel's /api rewrite at this tunnel and redeploy the updated frontend (about a minute).
cd "$ROOT/frontend"
cp vercel.json /tmp/sakhisahay-vercel.json.bak
sed -i '' -E "s#\"destination\": \"https://[^\"]*/api/:path\*\"#\"destination\": \"$TUNNEL/api/:path*\"#" vercel.json
npx --yes vercel@latest --prod >/dev/null || pause "Vercel redeploy failed."
cp /tmp/sakhisahay-vercel.json.bak vercel.json   # keep the repo copy unchanged
caffeinate -i -w $API_PID &                     # keep the laptop awake while the API runs
AWAKE_PID=$!

echo
echo "Live: $SITE"
echo "Users can Sign up, Log in, or Continue anonymously — each account has its own isolated session and records."
echo "Keep this window open. Close it or press Ctrl+C to stop."
wait $API_PID
