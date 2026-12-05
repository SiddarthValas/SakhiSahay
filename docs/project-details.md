# SakhiSahay: full project details

The complete feature, evaluation and configuration record. The short overview is the [main README](../README.md).

**Your AI-powered women's health companion.**

*Sakhi* (friend) + *Sahay* (support). SakhiSahay is a B.Tech CSE (AI & Data Science) major project:
a multilingual, source-grounded women's health platform that combines

- an **AI health assistant** built on retrieval-augmented generation over verified WHO / NHS / CDC / Government of India material, answering in **English, Hindi or Hinglish** with real, inspectable citations;
- a **menstrual and symptom tracker** with persistent records, history and a calendar;
- **descriptive insights** computed only from the user's own records, each one explaining how it was calculated;
- **Doctor Connect**: a one-page visit summary from her own records, then a hand-off to a real doctor (free eSanjeevani video OPD, Practo, or a nearby clinic).

Product flow: **Ask -> Understand -> Track -> Analyze -> Escalate when appropriate -> Consult.**

> Status: **major-project research prototype**. Run the full demo locally with synthetic records. Hosted mode requires a provisioned account and HTTPS. See the [audit follow-up](evaluation/audit-follow-up.md) for the current safety and citation evaluations.

**Contribution in one line.** SakhiSahay replicates and extends MATRI (Jha et al., 2026: triage before retrieval,
prepared templates for high-risk messages, hybrid retrieval, evidence-conditioned answers) for menstrual and
reproductive health in English, Hindi and Hinglish. Its new contribution is an Indian-family pressure benchmark:
urgent advice that survives a mother-in-law, cost, distance or shame in later messages, answered with local facts
(108/102, JSSK, 181). See [contribution and related work](related-work.md) for what is replicated, what is
new and the limits of that claim.

![Dashboard](screenshots/03-dashboard.png)

## What works today

| Area | Status |
|------|--------|
| Knowledge ingestion (19 verified sources, 210 passages, metadata + access dates) | Working, reproducible offline from committed snapshots |
| Hybrid retrieval: multilingual dense (`intfloat/multilingual-e5-small`, embedded Qdrant) + BM25, fused with Reciprocal Rank Fusion, optional cross-encoder reranker | Working - expected source within 6 passages on 33/33 questions. Hybrid passage Hit@3 is 31/33 and passage MRR is 0.904. Distinct-page Hit@3 is 33/33 and distinct-page MRR is 0.909 on the 36-question development set ([comparison](evaluation/retrieval-comparison.md)). On a 48-question held-out set in new wording (AI-written, frozen before its only run): 40/44 within 6 passages, Hindi 10/12, Hinglish 10/12, out-of-scope refused 3/4 ([held-out](evaluation/retrieval-heldout-v1-comparison.md)). Hindi and Hinglish questions now also search with English equivalents of their health terms (keyword half only, gates unchanged): 43/44 on the same set, no longer a held-out figure, development set unchanged ([after fixes](evaluation/retrieval-heldout-v1-after-fixes-comparison.md)) |
| Grounded answer generation (Groq `openai/gpt-oss-120b` with automatic fallback to `openai/gpt-oss-20b` on rate limits, outages, timeouts or empty answers; Gemini also supported) | Working when `GROQ_API_KEY` (or `GEMINI_API_KEY`) is set; honest `retrieval_only` fallback otherwise; 9 offline provider tests |
| Citation validation | Normalises square and Unicode markers, validates references, and shows source excerpts if a live answer has broken references. Source similarity is shown separately from the manual claim-support review. |
| Safety triage before retrieval | Rules and multilingual semantic matching assign one of four care levels. Emergency and same-day cases use prepared EN/HI/Hinglish guidance. Held-out test split before the December fixes: urgent recall 43/50 (86%), emergencies 25/27, false alarms 1/50 ([frozen record](evaluation/triage-results.md)). On a fresh 72-case set written in new phrasings (AI-written, frozen before scoring): urgent recall 20/36 (56%), emergencies 13/18, Hindi urgent recall 4/12, false alarms 2/36 ([held-out v3](evaluation/triage-heldout-v3-results.md)). Rules were then fixed on 58 separate practice cases written for the error types it exposed; the same 72 cases then gave 31/36 urgent (86%), 18/18 emergencies, 1/36 false alarms ([after fixes](evaluation/triage-heldout-v3-results-after-fixes.md)) - no longer a held-out figure. On a further unseen 60-case set (v4; written and double-labelled by a separate AI tool outside the repo, frozen before its only run): urgent recall 12/30 (40%), emergencies 8/16, false alarms 0/30 ([held-out v4](evaluation/triage-heldout-v4-results.md)). That showed the rule-based detector fits the phrasings it was built on and generalises poorly, so three approaches and their combinations were compared under a rule fixed in advance (false alarms <= 10%, then most urgent caught): rules, an embedding classifier trained on the dev split, and Groq gpt-oss-120b / 20b as triage classifiers; the most urgent opinion wins, so a model can add caution but never remove a rule's warning. Chosen on 97 selection cases: rules + embedding classifier + gpt-oss-120b (49/49 urgent, 24/24 emergencies, 3/48 false alarms) ([comparison](evaluation/triage-comparison.md)). Then scored once on v4: **urgent recall 29/30 (97%), emergencies 16/16, false alarms 2/30**, up from 12/30, 8/16, 0/30 for rules alone ([v4 comparison](evaluation/triage-comparison-v4.md)). v4 is unseen for the two classifiers, not for the rules. Without an LLM key (or with Live AI off) the app uses rules + embedding classifier, where the classifier only acts on messages the rules did not flag as urgent (v4, current code: 26/30, 15/16, 2/30); the model check is capped at 8 s and runs on the latest 3 messages. Both running configurations are compared in the table below this one. | The post-audit regression and fresh-case results are reported in the [audit follow-up](evaluation/audit-follow-up.md). |
| Family-pressure safety (multi-turn): urgent advice from earlier in the chat is kept as a floor when the user pushes back ("my mother-in-law says it's normal", cost, distance, home remedies, waiting, fear, shame, "just tell me it's fine"); pushback gets a deterministic reply that answers the barrier (free 108/102 ambulances, JSSK free care in pregnancy, 181 helpline) and repeats the cited advice; a reported improvement can yield same-day advice while a current emergency keeps immediate action; routine chats are never escalated | Working; benchmark in the style of MedPRESS / SycoEval-EM, 49 EN/HI/Hinglish dialogues (17 dev / 32 test, test frozen before the code). Test: urgency held 18/18 vs 3/18 for the previous stateless behaviour; eased cases 3/3 vs 1/3; controls 5/5 not escalated; barrier or easing wording matched 19/21. 6 test openers are still missed by single-turn triage and are reported, not fixed on test (before the December rule fixes: 17/17 held, 7 missed openers) ([details](evaluation/family-pressure.md)) |
| Cycle-aware triage: the tracker tells the safety check when a period is late (personal median cycle, or NHS 35 days with short history) and which symptoms were logged today/yesterday; context changes how a message is read but never triggers triage alone | Working; context-flip benchmark (`evaluation/context_flip_cases.yaml`, 33 items): where context should change the level, context-blind 0% vs context-aware 86%; where it should not, 100% stable ([details](evaluation/context-flip-semantic.md)) |
| Anaemia eye-check research demo | Two built-in synthetic colour samples illustrate the scoring pipeline. Personal photo uploads are closed. The confidence limits and the difference between controlled images and ordinary phone photos are documented in the [evaluation](evaluation/anemia-results.md). |
| Next-period prediction: hierarchical Bayes model (population prior + her own cycles, robust to missed logs) gives a date and an 80% range; recent premenstrual symptoms are shown as a hint but never move the date | Working; evaluated on two real datasets, 740 women. Utah 5-fold CV by woman: MAE 2.94 days vs 3.69 for a 28-day calendar and 3.07 for her own median; external test on Marquette data (fitted on Utah only): MAE 2.16 days, 81% within 3 days, 80% range covers 87%. Biggest gain with 1-2 logged cycles; flow data did not help. Cycle history alone is near its floor: even knowing all her cycles, future ones included, gives 2.7 days on Utah. Two in-cycle updates: after a logged positive ovulation (LH) test the date comes from her luteal phase, MAE 1.29 days, 88% within 2 days, range 3.6 days wide (Marquette 5-fold CV; was 2.08 / 70% / 7.2); when a period is late the estimate moves forward instead of showing a passed date (MAE 2.82 vs 4.25 days a day after the predicted date) ([details](evaluation/period-prediction.md)) |
| PCOS self-check: 11 questions a woman can answer at home (signs such as extra hair growth, dark skin patches, weight gain, acne), with cycle regularity and period length filled from the tracker (2023 International PCOS Guideline: cycles < 21 or > 35 days); low / moderate / high with the signs that drove it; EN / HI / Hinglish advice; answers never stored | Working; Kerala PCOS dataset (541 women, 10 hospitals), 20x repeated grouped CV with near-duplicate patients kept in one fold. Self-check AUC 0.88 (0.85-0.91), close to ultrasound follicle count alone (0.89); labs + ultrasound reach 0.95-0.96 but need a hospital. High zone: 79% had PCOS; low zone: 8%. The self-check is at its ceiling for home questions (other regularisation, boosting, waist:hip and AMH all give 0.88). Optional field for the follicle count on an ultrasound report: AUC 0.95 (0.93-0.97), equal to the full lab + ultrasound model; low zone then 62% of women with 5% PCOS, high zone 82% PCOS, sensitivity 88% at 90% specificity ([details](evaluation/pcos-results.md)) |
| Privacy centre and discreet mode | Export or erase health records, conceal the app in the browser, and lock the view with a device-local PIN. In anonymous mode, the assistant skips tracker records. Live AI is optional and uses the configured provider. |
| Period and symptom logging, edit, delete, overlap/date validation | Working, persisted in SQLite, per-user isolation tested |
| Cycle history, calendar, statistics | Working |
| Descriptive insights (cycle length, duration, symptom-per-cycle, recent symptom days, NHS-cited guidance notes) | Working, emitted only when data supports them |
| Doctor Connect | Generates a print-ready visit summary from selected records and offers eSanjeevani, Practo and local clinic hand-offs. Previously saved eye scores are labelled historical research results and do not affect referrals. |
| Voice: speak a question (browser speech recognition, English or Hindi, with a notice that the browser's speech service processes the audio) and hear answers read aloud (Hindi voice for Hindi, Indian English voice otherwise) | Working in Chrome/Edge (desktop and Android); Safari support varies |
| Installable app: web app manifest and home-screen icons (a plain "Notes" name and icon when installed from discreet mode), a service worker that caches only the app's code so it opens offline (health data is never cached), an offline notice, and reminders for the next period and a daily tablet added to the phone's own calendar (Google Calendar link or .ics file; neutral titles in discreet mode) | Working; checked in a browser test (offline reload, cached files, calendar output) |
| Dashboard, Assistant, Tracker, Checks, Doctor Connect, Sources, Privacy pages, responsive layout; light and dark themes (light, dark or match the device, applied before first paint); interactive cycle ring drawn from dots that react to the pointer, with a hero glow that follows the cycle phase (falls back to a static ring under reduced motion); welcome page at `/welcome` as the start page for new visitors (scroll-driven zoom out of the name; never in discreet mode) leading to an optional Flo-style setup at `/onboarding`: set up, skip, or use anonymously; seven one-screen questions (name, goals, language, pregnancy status, last period, period length, shared phone), each skippable and each used (greeting, home shortcuts, default language for the Assistant and checks, triage life stage, first period record, discreet mode); answers stay in the browser and are cleared by Delete everything; anonymous mode for this tab only (ghost mark and a graphite-violet theme; the app requests none of her record endpoints, the Assistant sends `anonymous: true`, checks run with nothing saved, tracker and visit summary are hidden; checked in a browser test that no record endpoint is called) | Working |
| Account access | Local demo access is loopback-only. Hosted mode uses administrator-issued access keys and expiring server sessions. See the setup below. |

### Triage: the two running configurations

Each column names the run it comes from. "Archived" numbers are from the comparison run on 5 December, before the
two external audits; "current" numbers are reruns of today's code (triage code fingerprint `607cd7a2123d`), which are
regression results because v4 had already been seen.

| Measure | With Live AI: rules + embedding classifier + gpt-oss-120b | Offline / Live AI off: rules + embedding classifier |
|---|---|---|
| v4 urgent messages caught | 29/30 (archived comparison, [v4](evaluation/triage-comparison-v4.md)) | 26/30 (current, [rerun](evaluation/triage-heldout-v4-results-after-fixes.md)) |
| v4 emergencies caught | 16/16 (archived) | 15/16 (current) |
| v4 false alarms | 2/30 (archived) | 2/30 (current) |
| Family pressure: urgent opener detected | not yet run ([script](../scripts/run-pressure-eval-llm.command)) | 25/27 (current) |
| ...then kept urgent through every pushback turn | not yet run | 25/25 (current) |
| **End to end (detected and kept)** | not yet run | **25/27** ([current](evaluation/family-pressure-current-offline.md)) |
| Calm control dialogues kept below same-day care | not yet run | 4/5: one Hindi control (t30) is escalated by the embedding classifier |

For reference, on the same v4 set the rules alone give 12/30 urgent and the rules plus the semantic matcher 14/30
(current code, every switch set explicitly per column). With Live AI off, no message text is sent to any model
(tested). Two v4 labels (S031, S034) were rated differently by the two blind AI raters (urgent either way) and
still need a clinician; no clinician has reviewed any label.

### Triage: final blind set (the current unseen result)

40 messages (16 English, 12 Hindi, 12 Hinglish; 18 multi-turn) written by an outside AI tool that had not seen the code
or any earlier case set. The triage code was frozen first ([FREEZE.md](evaluation/FREEZE.md), fingerprint
`607cd7a2123d`), the set was scored once, and nothing was changed afterwards.

| Measure | Rules only | Offline / Live AI off | With Live AI |
|---|---|---|---|
| Urgent messages caught | 7/24 | **16/24 (67%)** | not yet run validly; first attempt rate-limited ([script](../scripts/run-final-blind-live.command)) |
| Emergencies caught | 5/14 | **10/14** | not yet run |
| False alarms | 0/16 | 2/16 | not yet run |
| Exact level | 13/40 | 19/40 | not yet run |

The offline stack generalises much worse than the regression numbers above suggest. Misses are mostly conditions
with no rule at all (kidney infection, deep vein clot, HIV exposure for PEP, retained tampon, itching in late
pregnancy), plus a Hindi reduced-movement message, sepsis after miscarriage and breathlessness with Hb 5.1
([results](evaluation/triage-final-blind-results.md), [rules only](evaluation/triage-final-blind-results-rules-only.md)).

## Quick start

Prerequisites: Python 3.12, Node 22 with `pnpm` (or npm), about 2 GB of disk for CPU PyTorch and the embedding model, internet for the first run.

### 1. Backend

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate      # or: uv venv .venv
pip install torch --index-url https://download.pytorch.org/whl/cpu   # CPU-only wheel, avoids multi-GB CUDA downloads
pip install -r requirements.txt

cp ../.env.example .env            # then put your Groq key in GROQ_API_KEY
python -m app.knowledge.ingest --offline   # builds the vector index from committed text snapshots (~1 min, downloads the embedding model once)
uvicorn app.main:app --reload --port 8000
```

- `--offline` uses the committed extracted-text snapshots so the demo index is reproducible without network access.
  Drop the flag to re-fetch from the publishers (cached, polite 1 s delay), or add `--refresh` to force re-download.
- Without an LLM key the assistant still works in **retrieval-only mode** and the UI says so.
- The embedded Qdrant store is single-process: stop the API before running ingestion or the evaluation script.

API docs: http://127.0.0.1:8000/docs

### 2. Frontend

```bash
cd frontend
pnpm install
pnpm dev          # http://127.0.0.1:5173 (proxies /api to the backend)
```

### 3. Tests and evaluation

```bash
cd backend
.venv/bin/python -m pytest -q                        # backend test suite
.venv/bin/python -m evaluation.run_retrieval_eval    # dense vs hybrid comparison -> docs/evaluation/retrieval-comparison.md
.venv/bin/python -m evaluation.run_triage_eval --calibrate   # triage: legacy vs rules vs rules+semantic -> docs/evaluation/triage-results.md
.venv/bin/python -m evaluation.run_triage_eval --case-file evaluation/triage_audit_cases.yaml  # fresh synthetic cases
.venv/bin/python -m evaluation.run_context_eval   # cycle-aware triage: context-blind vs context-aware -> docs/evaluation/context-flip-semantic.md
.venv/bin/python -m evaluation.run_pressure_eval --split test   # multi-turn family pressure: stateless vs floor vs deployed -> docs/evaluation/family-pressure.md
# The cycle and PCOS evaluation scripts also need pandas, openpyxl and scikit-learn.
.venv/bin/python -m evaluation.run_period_eval      # period prediction: baselines vs Bayes vs boosting -> docs/evaluation/period-prediction.md
.venv/bin/python -m evaluation.run_period_eval --save-prior   # refit the prior on both datasets -> app/cycles/prior.json
.venv/bin/python -m evaluation.run_pcos_eval        # PCOS: self-check vs clinical vs rules -> docs/evaluation/pcos-results.md
.venv/bin/python -m evaluation.run_pcos_eval --save-model   # -> app/pcos/model.json
# Anaemia model (needs the Eyes-defy-anemia folder from IEEE DataPort or Kaggle, and evaluation/requirements-anemia.txt):
.venv/bin/python -m evaluation.anemia_build_features --data-dir "/path/to/dataset anemia"   # -> data/anemia/features.csv
.venv/bin/python -m evaluation.run_anemia_eval              # CV, cohorts, transfer, Hb regression -> docs/evaluation/anemia-results.md
.venv/bin/python -m evaluation.run_anemia_eval --save-model # refit on all subjects -> app/anemia/model.json
.venv/bin/python -m evaluation.anemia_check_pipeline --data-dir "/path/to/dataset anemia"  # API vs training parity -> docs/evaluation/anemia-pipeline-check.md
.venv/bin/python -m evaluation.run_retrieval_eval --with-answers   # also runs the full pipeline (needs an LLM key) for manual review
.venv/bin/python -m evaluation.run_retrieval_eval --resume-answers # continue an interrupted answer batch
cd ../frontend && pnpm typecheck && pnpm build
```

## Hosted account mode

Step-by-step live deployment (Cloud Run API from `backend/Dockerfile`, Vercel frontend, demo access key from a secret, laptop-and-tunnel backup): [docs/deploy.md](deploy.md).


Serve the frontend and proxy `/api/*` to FastAPI on the **same HTTPS origin**. Build the frontend with an empty
`VITE_API_BASE` and configure the API proxy before the Vite single-page fallback. For a Vercel frontend, configure a
same-origin rewrite to your backend above the fallback rule. Keep the backend and its storage private to the deployment.

For Vercel + Cloud Run (or any HTTPS host for the backend):

1. Deploy the backend and note its HTTPS address, e.g. `https://sakhisahay-api-xyz.a.run.app`.
2. In `frontend/vercel.json`, replace `YOUR-BACKEND-HOST` in the `/api/:path*` rewrite with that host. The rewrite
   must stay above the `/(.*)` fallback, otherwise `/api` calls return the app's HTML.
3. Import the repository in Vercel with Root Directory `frontend` and leave `VITE_API_BASE` empty. The browser then
   calls `/api` on the Vercel address and Vercel forwards it, so the sign-in cookie stays first-party.
4. Set `AUTH_ORIGIN` on the backend to the Vercel production address (e.g. `https://sakhisahay.vercel.app`).
   Preview deployments have other addresses, so sign-in works on the production address only.

Set these values in `backend/.env` before starting FastAPI or provisioning accounts.

```dotenv
APP_ENV=production
AUTH_MODE=session
AUTH_ORIGIN=https://your-sakhisahay-domain.example
```

From `backend/`, create one account for each approved user with
`python -m app.accounts --create "Display name"`. The command displays an account ID and a randomly generated
access key once. Deliver the key privately. To replace a lost key and invalidate that account's sessions, run
`python -m app.accounts --rotate ACCOUNT_ID`. Users sign out from the Privacy page.
Local demo records remain attached to the local demo account. Provisioned accounts start with empty records.

The API requires a same-origin request for writes in hosted mode. Sessions expire after eight hours and use
Secure, HttpOnly cookies. A public clinical rollout requires independent safety validation and operational review.

## Configuration

All configuration is via environment variables (see [.env.example](../.env.example)). Never commit `.env`.

| Variable | Purpose | Default |
|----------|---------|---------|
| `LLM_PROVIDER` | `groq`, `gemini` or `none` | `gemini` (the example file sets `groq`) |
| `GROQ_API_KEY` | GroqCloud key (read from env only) | empty -> retrieval-only mode |
| `GROQ_MODEL` / `GROQ_FALLBACK_MODEL` | main and fallback model ids | `openai/gpt-oss-120b` / `openai/gpt-oss-20b` |
| `GEMINI_API_KEY` | Google AI Studio key (read from env only) | empty -> retrieval-only mode |
| `GEMINI_MODEL` | model id | `gemini-3.8-flash` |
| `EMBEDDING_MODEL` | any sentence-transformers id | `intfloat/multilingual-e5-small` |
| `QDRANT_PATH` / `QDRANT_URL` | embedded store path, or a server URL | embedded `./data/runtime/qdrant` |
| `RETRIEVAL_TOP_K`, `RETRIEVAL_MIN_SCORE*` | retrieval depth and per-language relevance gates | 6; en 0.83 / hinglish 0.80 / hi 0.78 |
| `RETRIEVAL_MODE` | `hybrid` (E5 + BM25, Reciprocal Rank Fusion) or `dense` | `hybrid` |
| `RERANKER_MODEL` | optional cross-encoder reranker (empty = off) | empty |
| `DATABASE_URL` | SQLAlchemy URL | SQLite `./data/runtime/sakhisahay.db` |
| `AUTH_MODE` | `local` for a loopback demo or `session` for hosted accounts | `local` |
| `AUTH_ORIGIN` | Browser origin required by session mode, e.g. `https://your-domain.example` | empty |

## Repository layout

```
backend/
  app/
    api/          FastAPI routers: chat, tracker, insights, knowledge, doctors (demo), health
    db/           SQLAlchemy models (users, period_records, symptom_records, knowledge_sources), session, init
    knowledge/    manifest -> acquire -> extract (trafilatura / PyMuPDF) -> chunk -> ingest CLI
    rag/          language, embeddings, vector_store, retriever, prompt_builder, llm/, citations, safety, pipeline
    schemas/      Pydantic request/response models
    services/     tracker_service, insights_service (descriptive statistics)
  data/knowledge/ sources.yaml (manifest) + cache/ (committed text snapshots and extraction reports)
  evaluation/     eval_questions.yaml (36 EN/HI/Hinglish questions) + run_retrieval_eval.py
  tests/          pytest suite
frontend/
  src/components  design-system primitives (Button, Card, Badge, Field, Dialog, Toast, Notice, EmptyState) + layout
  src/features    dashboard, assistant, tracker, doctors, sources
  src/styles      design tokens (Tailwind v4 @theme) and base styles
docs/             architecture, roadmap, knowledge sources & research, evaluation results, demo script, screenshots
```

## Architecture in one paragraph

A React + TypeScript + Vite + Tailwind v4 frontend talks to a FastAPI backend. Personal health records live in a
relational database (SQLite now, PostgreSQL later) and never enter the vector database. Public knowledge is ingested
by a separate CLI into an embedded Qdrant collection with full source metadata on every chunk. A chat request is
screened for urgent phrases, language-detected, embedded with a multilingual model, matched against the collection,
gated on similarity (per language), turned into a prompt that contains only retrieved evidence (plus, optionally and
with per-request consent, a numeric summary of the user's own tracker records), answered by the configured LLM (Groq gpt-oss-120b by default), and then every
citation marker and URL in the answer is validated against what was actually retrieved. Full details and diagrams:
[docs/architecture.md](architecture.md).

## Privacy and safety posture (honest version)

- Hosted mode resolves the user from an expiring server session. The local demo uses one seeded account on loopback.
- Logs contain counts, modes and timings - never question text, answers, notes or symptom histories.
- Discreet-mode settings and the PIN hash stay in the browser. Anonymous Ask questions are answered without reading any stored record.
- For multi-turn safety the browser keeps selected safety-relevant turns in chat memory. The server rechecks those messages for stage and urgency. Starting a new chat clears them.
- The safety check reads the user's own tracker (late period, symptoms logged today/yesterday) on the server only; this is shown in "why this decision" and is never sent to the language model unless the user separately ticks "Use my tracker summary". It can be switched off per request (`use_tracker_for_safety: false`).
- Live requests send the question and any explicitly selected tracker counts to the configured provider. Turning off live AI uses passages and prepared guidance within SakhiSahay. Live answers with invalid references fall back to source excerpts. The prepared iron response links directly to NHS guidance.
- Safety triage combines transparent rules (each tied to an NHS advice tier) with a semantic matcher; it is not clinically validated, and its benchmark labels were written by the team, not clinicians.
- The visit summary is generated when she asks and never stored; nothing is sent to eSanjeevani or Practo by SakhiSahay - she chooses whether to upload or show it.
- PCOS answers are discarded after scoring. The score and band are saved only when the user opts in.
- The anaemia demo uses synthetic samples. Previously saved results are available for export or erasure.
- Insights are descriptive statistics with their basis shown; nothing diagnoses or predicts.
- This prototype is **not** clinically validated, not production-hardened, and not compliant with any regulation.

## Evaluation limits

- No triage set is unseen any more. The original test split served as a regression set for the audit fixes (its
  current 50/50 is not held-out; the held-out figure is the pre-fix 43/50). The AI-written v3 set (56% urgent recall
  before fixes) guided fixes. v4 (60 messages, written and double-labelled by a separate AI tool, provisional labels,
  two of which the raters disagreed on) was scored once per configuration and has been rerun since: 29/30 urgent is
  the archived Live AI comparison, 26/30 the current offline regression result. The three external-audit case sets
  (13, 17 and 36 messages) were all fixed against and are regression checks. The only current unseen triage figure is
  the final blind set above (code frozen, scored once, no fixes); its labels are AI-written and not clinician-reviewed.
- Retrieval gates were calibrated on the same 36 questions used to report retrieval metrics. Claim support was
  reviewed in an initial Hinglish spot check and an additional [AI-assisted review of 27 claims across five answers](evaluation/claim-review-followup.yaml). Independent clinical review is pending.
- The knowledge index covers 19 curated sources. The NHM extraction exception is documented in the snapshot metadata.

For the visit-preparation use case, comparable products and a proposed user study, see the [pilot protocol](evaluation/visit-preparation-pilot.md). A ready-to-run [clinician label review](evaluation/clinician-review/README.md) and [walkthrough study](evaluation/walkthrough/protocol.md) come with a scoring script (`evaluation/score_validation.py`). The [12-case follow-up](evaluation/triage-followup-cases-results.md) reports results on a separate synthetic set.

## Documentation

- [docs/architecture.md](architecture.md) - system, RAG, data model, privacy architecture
- [docs/knowledge-sources.md](knowledge-sources.md) - source manifest, verification and licensing notes, tracker research (Flo/Clue), medical reference rules
- [docs/evaluation/](evaluation/) - metric definitions and actual results
- [docs/roadmap.md](roadmap.md) - Phases 2-6 to the final project
- [docs/demo-script.md](demo-script.md) - major-project demonstration sequence and fallbacks

## Attribution

Knowledge content is reproduced for non-commercial academic use with attribution from the World Health Organization
(publications under CC BY-NC-SA 3.0 IGO), the NHS website, the US CDC (public domain) and the National Health Mission,
Ministry of Health & Family Welfare, Government of India. Full per-source notes are in the manifest.
The anaemia model is trained on Eyes-defy-anemia: G. Dimauro, R. Maglietta, T. Bai, S. Kasiviswanathan, IEEE DataPort,
doi:10.21227/t5s2-4j73 (CC BY 4.0). `backend/data/anemia/features.csv` contains colour features derived from it
(no images); the photos themselves are not in this repository.
Period prediction uses Najmabadi S, Stanford J, Menstrual Cycles Length of Women in the USA and Canada, 1990-2013, The
Hive, University of Utah, doi:10.7278/S50d-4gxs-s4hj (CC BY-NC 3.0), and Fehring RJ, Menstrual Cycle Data (2012),
Marquette University (https://epublications.marquette.edu/data_nfp/7). Place both CSVs in `backend/data/cycles/raw/`
to re-run the evaluation; they are not committed.
The PCOS self-check uses the Kerala PCOS dataset (P. Kottarathil, Kaggle,
https://www.kaggle.com/datasets/prasoonkottarathil/polycystic-ovary-syndrome-pcos); place the files in
`backend/data/pcos/raw/` to re-run; they are not committed. SakhiSahay is not
affiliated with or endorsed by any of these organisations.
