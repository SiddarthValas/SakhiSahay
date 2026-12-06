#!/bin/zsh
# Double-click in Finder: deploys SakhiSahay. API -> Google Cloud Run (Mumbai), app -> Vercel.
# Needs: a Google Cloud project with billing on, the gcloud CLI, and a Vercel account. Safe to run again to update.
# Your Groq key is read from backend/.env and stored as a Google secret; it is never printed.
setopt PIPE_FAIL 2>/dev/null
cd "$(dirname "$0")/.." || exit 1
REGION=asia-south1
SERVICE=sakhisahay-api
pause() { read "?$1 Press Enter to close. "; exit 1; }

command -v gcloud >/dev/null || pause "gcloud is not installed. See https://cloud.google.com/sdk/docs/install-sdk then run this again."
command -v npx >/dev/null || pause "Node/npx is not installed."

echo "== 1/5 Google Cloud sign-in and project"
[ -n "$(gcloud config get-value account 2>/dev/null)" ] || gcloud auth login || pause "Sign-in failed."
PROJECT=$(gcloud config get-value project 2>/dev/null)
if [ -z "$PROJECT" ]; then
  gcloud projects list --format='value(projectId)'
  read "PROJECT?Project ID to use (from the list above, or create one at console.cloud.google.com): "
  gcloud config set project "$PROJECT" || pause "Could not select that project."
fi
echo "Project: $PROJECT"
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com secretmanager.googleapis.com \
  || pause "Could not enable the services. Is billing turned on for $PROJECT?"

echo "== 2/5 Secrets"
if ! gcloud secrets describe groq-api-key >/dev/null 2>&1; then
  KEY=$(grep -E '^GROQ_API_KEY=' backend/.env 2>/dev/null | head -1 | cut -d= -f2- | tr -d "\"' \r")
  [ -n "$KEY" ] || pause "No GROQ_API_KEY found in backend/.env."
  printf %s "$KEY" | gcloud secrets create groq-api-key --data-file=- >/dev/null || pause "Could not store the Groq key."
  unset KEY
  echo "Groq key stored."
fi
if ! gcloud secrets describe sakhisahay-access-key >/dev/null 2>&1; then
  ACCESS=$(python3 -c "import secrets; print(secrets.token_urlsafe(32))")
  printf %s "$ACCESS" | gcloud secrets create sakhisahay-access-key --data-file=- >/dev/null || pause "Could not store the access key."
  echo
  echo "  ACCESS KEY for signing in to the live app (write it down; it is shown once):"
  echo "  $ACCESS"
  echo "  (Lost it? gcloud secrets versions access latest --secret=sakhisahay-access-key)"
  echo
  unset ACCESS
fi
PN=$(gcloud projects describe "$PROJECT" --format='value(projectNumber)')
for s in groq-api-key sakhisahay-access-key; do
  gcloud secrets add-iam-policy-binding $s --member="serviceAccount:${PN}-compute@developer.gserviceaccount.com" \
    --role=roles/secretmanager.secretAccessor >/dev/null || pause "Could not let Cloud Run read $s."
done

echo "== 3/5 API on Cloud Run (first build takes 10-20 minutes)"
ORIGIN=$(gcloud run services describe $SERVICE --region $REGION --format=json 2>/dev/null | python3 -c '
import json, sys
try:
    env = json.load(sys.stdin)["spec"]["template"]["spec"]["containers"][0].get("env", [])
    print(next((e.get("value", "") for e in env if e.get("name") == "AUTH_ORIGIN"), ""))
except Exception:
    pass')  # keep the address set on an earlier run
[ -n "$ORIGIN" ] || ORIGIN="https://set-after-vercel.invalid"
gcloud run deploy $SERVICE --source backend --region $REGION \
  --memory 2Gi --cpu 1 --min-instances 0 --max-instances 1 --timeout 120 \
  --allow-unauthenticated \
  --set-env-vars "AUTH_ORIGIN=$ORIGIN,SAKHISAHAY_ACCOUNT_NAME=Panel" \
  --set-secrets GROQ_API_KEY=groq-api-key:latest,SAKHISAHAY_ACCESS_KEY=sakhisahay-access-key:latest \
  || pause "Cloud Run deploy failed. Copy the error above and send it to me."
URL=$(gcloud run services describe $SERVICE --region $REGION --format='value(status.url)')
echo "API: $URL"
curl -s "$URL/api/health"; echo

echo "== 4/5 App on Vercel"
HOST=${URL#https://}
sed -i '' -E "s#\"destination\": \"https://[^\"]*/api/:path\*\"#\"destination\": \"https://$HOST/api/:path*\"#" frontend/vercel.json
grep -q "$HOST" frontend/vercel.json || pause "Could not write the API address into frontend/vercel.json."
(cd frontend && npx --yes vercel@latest --prod) || pause "Vercel deploy failed. Copy the error above and send it to me."

echo "== 5/5 Connect the two"
echo "Open your Vercel dashboard (vercel.com) -> this project -> Domains, and copy the production address,"
read "SITE?for example https://sakhisahay.vercel.app : "
SITE=${SITE%/}
gcloud run services update $SERVICE --region $REGION --update-env-vars "AUTH_ORIGIN=$SITE" >/dev/null \
  || pause "Could not set AUTH_ORIGIN."
echo
echo "Done. Open $SITE and sign in with the access key."
read "?Press Enter to close. "
