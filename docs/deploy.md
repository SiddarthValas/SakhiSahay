# Deploying SakhiSahay (live link for the panel)

Target: **frontend on Vercel**, **API on Google Cloud Run** (Mumbai region), the browser talking only to the
Vercel address so the sign-in cookie stays first-party. Backup: the laptop with a tunnel.

```
browser ──https──> Vercel (static app) ──/api/*──> Cloud Run (FastAPI + model + index, 1 instance)
```

What the image contains: the API, the multilingual embedding model and the knowledge index built from the
committed snapshots. What it does not keep: records and sessions live in SQLite inside the container, so they reset
whenever Cloud Run replaces the instance. That is fine for a demo with fictional records; it is not a production
database.

You need: a Google Cloud account with billing enabled (new accounts get free credit; a demo with zero minimum
instances usually stays inside Cloud Run's free tier, but check your own billing page), the `gcloud` CLI, a Vercel
account, Node 22, and your Groq key. Every command runs from the project root unless it says otherwise.

## 1. Secrets

```sh
gcloud auth login
gcloud config set project YOUR_PROJECT_ID
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com secretmanager.googleapis.com

# Groq key (paste it when prompted, then press Ctrl+D; it is not saved in your shell history)
gcloud secrets create groq-api-key --data-file=-

# Access key the panel will type to sign in. Generate it, keep a copy somewhere safe.
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
gcloud secrets create sakhisahay-access-key --data-file=-     # paste the generated key, then Ctrl+D

# Let Cloud Run read both secrets
PROJECT_NUMBER=$(gcloud projects describe YOUR_PROJECT_ID --format='value(projectNumber)')
for s in groq-api-key sakhisahay-access-key; do
  gcloud secrets add-iam-policy-binding $s \
    --member="serviceAccount:${PROJECT_NUMBER}-compute@developer.gserviceaccount.com" \
    --role=roles/secretmanager.secretAccessor
done
```

## 2. API on Cloud Run

`backend/.gcloudignore` keeps `.env`, `.venv` and `data/runtime` (local records) out of the upload.

```sh
gcloud run deploy sakhisahay-api \
  --source backend \
  --region asia-south1 \
  --memory 2Gi --cpu 1 \
  --min-instances 0 --max-instances 1 \
  --allow-unauthenticated \
  --set-env-vars AUTH_ORIGIN=https://sakhisahay.vercel.app,SAKHISAHAY_ACCOUNT_NAME=Panel \
  --set-secrets GROQ_API_KEY=groq-api-key:latest,SAKHISAHAY_ACCESS_KEY=sakhisahay-access-key:latest
```

- The first build takes several minutes (PyTorch and the model are downloaded once).
- `--max-instances 1` matters: the vector store, records and sign-in sessions live in one instance.
- `--allow-unauthenticated` makes the address reachable; the app itself still requires the access key.
- `AUTH_ORIGIN` is a placeholder until step 3 gives you the real Vercel address.

Note the service URL it prints, e.g. `https://sakhisahay-api-abc123-el.a.run.app`, and check
`https://<that URL>/api/health` in a browser (it should show `"index_ready": true` and `"provider": "groq"`).

## 3. Frontend on Vercel

1. In `frontend/vercel.json`, replace `YOUR-BACKEND-HOST` with the Cloud Run host from step 2, without its
   `https://`. The line becomes `"destination": "https://sakhisahay-api-abc123-el.a.run.app/api/:path*"`.
2. Deploy:

   ```sh
   cd frontend
   npx vercel --prod
   ```

   The first run asks you to log in and to name the project; accept `frontend` as the directory. Leave
   `VITE_API_BASE` unset. Vercel prints the production address, e.g. `https://sakhisahay.vercel.app`.
3. Point the API at that exact address:

   ```sh
   gcloud run services update sakhisahay-api --region asia-south1 \
     --update-env-vars AUTH_ORIGIN=https://sakhisahay.vercel.app
   ```

Open the Vercel address, sign in with the access key from step 1, and run through the demo script once.
Sign-in works on the production address only, not on Vercel preview links.

## 4. Demo day

- An hour before: `gcloud run services update sakhisahay-api --region asia-south1 --min-instances 1` so the first
  visitor does not wait for a cold start, then open the site and ask one question to load the model. Set it back to
  `0` afterwards (a warm instance is billed while idle).
- Log a few fictional periods and symptoms on the hosted account before presenting; they reset if the instance is
  replaced.
- Give the panel the link and the access key on a slip of paper, not in a shared chat.

## Backup: laptop and tunnel

Run the app locally as usual (`uvicorn` in `backend`, `npx pnpm@9 dev` in `frontend`), then in a third terminal:

```sh
cloudflared tunnel --url http://localhost:5173      # or: ngrok http 5173
```

Share the `https://…trycloudflare.com` address it prints (Vite is configured to accept it). Use only fictional
records while the tunnel is open: local mode has no sign-in, so anyone with the link can read and change them.
Close the tunnel straight after the demo.

## Updating

Backend changes: rerun the step 2 command. Frontend changes: `cd frontend && npx vercel --prod`.
