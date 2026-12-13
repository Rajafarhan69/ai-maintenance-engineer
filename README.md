# 🛠️ AI Maintenance Engineer for Pakistani Factories

**Infinity Hack '26 · AI Track** · Team **Techy Buddy** · built by **Raja Farhan**

Pakistan's textile, cement, pharma and food plants lose lakhs of rupees for every hour a motor, pump or
compressor breaks down unexpectedly. Repair knowledge sits in one or two senior technicians' heads, manuals
are 200–500-page English PDFs, and repair history lives in paper registers and WhatsApp chats.

This project is an **AI employee for the maintenance team** that does three jobs:

| Job | What it does |
|---|---|
| 🔮 **Predicts failures** | Scores every machine 🟢 / 🟡 / 🔴 for "will it fail in the next 24 hours?", names the part that is likely to fail, and explains why (e.g. *"Vibration up 36% in the last 24 hours"*). |
| 🗣️ **Guides the technician** | The technician asks in **English, Urdu or Roman Urdu**, by **text or voice** (*"motor bohat garam ho rahi hai aur awaaz aa rahi hai"*). Repair steps come back **in the same language**, with the **manual page number** and the machine's own repair history. |
| 📋 **Does the paperwork** | Creates **work orders** (machine, problem, priority, steps, assigned technician) automatically and sends the supervisor a **Telegram alert** when a machine turns 🔴. |

**Live demo:** https://ai-maintenance-engineer-pk.streamlit.app opens the new interface directly. The first visit can take a minute while the free server wakes up. The classic Streamlit page, with the same features, is at https://ai-maintenance-engineer-pk.streamlit.app/?classic=1  
**Run locally:** `streamlit run app.py` opens the new interface; the classic Streamlit page is at `/classic`  
**Demo video script:** [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md) · **Pitch deck:** [docs/Pitch_Deck.pptx](docs/Pitch_Deck.pptx)

**The interface:** a live isometric **factory floor** (100 machines in 5 bays, glowing red beacons on machines at risk, a plant clock to replay the test months), a **machine page** that lights up the failing part on a motor-and-pump drawing, an **Ask** chat that shows which manual pages it read, a **readings tester**, printable **work-order tickets** and the **Accuracy report**. "Ustad", the maintenance-robot mascot, keeps the team company; he never jokes about a failure.

**Whole-site language switch:** the sidebar has a language picker — English, Roman Urdu (Hinglish) or Urdu (the layout turns right-to-left). Every page, the machine explanations ("Vibration pichle 24 ghante mein 36% barh gaya") and the example questions follow it. On the Ask page the technician can also choose the answer language, or keep the default: reply in the same language as the question.

---

## Results (prediction model, unseen test period Oct–Dec 2015)

| Metric | Value |
|---|---|
| Precision | **96.6%** (of the 🔴 warnings, how many were real) |
| Recall | **98.4%** (of the pre-failure moments, how many were flagged) |
| F1 score | **0.975** |
| Real failures caught | **171 / 171**, on average **20.7 hours before** the failure |
| Correct failing part identified | **95.6%** |
| ROC-AUC / PR-AUC | 0.9998 / 0.995 |

The data was split **by time** (train Jan–Jul, validation Aug–Sep, test Oct–Dec), so the model is always
tested on the "future". The 🔴 threshold was tuned on the validation months only. The full report, with a
confusion matrix and per-part scores, is on the app's **📊 Accuracy report** page and in
[`processed/metrics.json`](processed/metrics.json).

## Features by level

**Level 1 · Core**
- ✅ Failure prediction: XGBoost on 24-hour sensor trends, error counts and part age
- ✅ Health dashboard: 100 machines 🟢🟡🔴, with a "plant clock" that replays the test period
- ✅ Manual Q&A (RAG): repair steps plus page numbers from real ABB motor and Grundfos pump manuals

**Level 2 · Smart**
- ✅ Urdu, Roman Urdu and English input, by text or voice (Groq Whisper); reply comes back in the same language
- ✅ Learns from history: searches the maintenance, error and failure logs (*"Machine 17 had a comp2 failure before; comp2 was replaced on 2015-11-27"*)
- ✅ Explains why: sensor change against the machine's own 7-day normal, safety-limit breaches, recent errors, and the model's top signals

**Level 3 · Production**
- ✅ Auto work orders: priority and SLA, steps from the manual, technician chosen by trade and current workload, no duplicates
- ✅ Telegram alerts to the supervisor when a machine turns 🔴 (at most one per machine every 6 hours)
- ✅ Accuracy report: precision, recall, F1, confusion matrix, per-component scores, warning lead time
- ✅ Live deployment (Streamlit Community Cloud, serving both the web app and its JSON API)
- ✅ **Judge test page:** type or upload new sensor rows and get an instant prediction, work order and alert
  (try [`docs/sample_new_rows.csv`](docs/sample_new_rows.csv): 4 hours of rising vibration on machine 24, which turns 🔴 for the coupling)

## Architecture

```
                 ┌──────────────────────── Prediction ────────────────────────┐
Sensor rows ───► │ features: 3h/24h/7d averages, change vs normal, error      │ ──► 🟢🟡🔴 dashboard
(hourly CSV /    │ counts (24h), days since each part replaced, machine age   │        │
 typed by judge) │ XGBoost (5 classes: none/comp1..4) + engineering safety    │        ▼ 🔴
                 │ limits ──► risk, likely part, plain-language reasons       │   work order ──► Telegram
                 └─────────────────────────────────────────────────────────────┘
                 ┌──────────────────────── Technician assistant ──────────────┐
Text / voice ──► │ Whisper (Groq) ──► language detect (EN / Urdu / Roman Urdu)│
                 │ LLM #1: understand + translate to an English search query  │
                 │   ├─► manual search: PDF ─► page chunks + troubleshooting  │
                 │   │   tables ─► FAISS (multilingual embeddings) + keyword  │
                 │   ├─► repair history: maintenance + error + failure logs   │
                 │   └─► live machine status from the model                   │
                 │ LLM #2: steps in the same language, citing only the pages  │
                 │ it was given ─► answer + page refs + optional work order   │
                 └─────────────────────────────────────────────────────────────┘
LLM providers: Gemini 3.5 Flash-Lite (primary, hard $5 spend cap) ─► Groq gpt-oss-120b (free fallback)
               ─► offline answer straight from the manual tables (works even with no internet AI)

Web app (web/, plain HTML + JS, no build step) ──► JSON API (server/api.py, Starlette routes)
   └── both served at /ui/ by `streamlit run app.py` (st.App locally; added to the running server on Streamlit Cloud)
```

| Folder / file | Purpose |
|---|---|
| `app.py` | Entry point: the web app and its API at `/ui/` (locally `/` redirects there, classic page at `/classic`); on Streamlit Cloud the web app is added at `/ui/` and the main link forwards there (`?classic=1` keeps the classic page) |
| `web/` | The web app: `index.html`, `app.js` (pages), `app.css` (design system), `i18n.js` (3 languages), `brand.js` (logo and Ustad) |
| `server/api.py` | JSON API for the web app: fleet, machine, predict, ask, voice, work orders, alerts, accuracy |
| `classic_app.py` | Original Streamlit interface (same features) |
| `src/features.py` | Feature engineering, shared by training and live prediction |
| `src/predictor.py` | Scoring, safety limits, explanations, live prediction on new rows |
| `src/rag.py` | PDF ingestion, troubleshooting-table extraction, hybrid FAISS + TF-IDF search |
| `src/agent.py` | Technician assistant (understand → retrieve → answer in the same language) |
| `src/i18n.py` | Interface text in English, Roman Urdu (Hinglish) and Urdu for the language switch |
| `src/language.py` | Urdu / Roman Urdu / English detection plus an offline glossary |
| `src/history.py` | Repair-history search over the maintenance, error and failure logs |
| `src/workorders.py` | Work-order creation, priority, technician assignment |
| `src/alerts.py` | Telegram alerts (finds the chat id automatically), alert log |
| `src/llm.py` | Gemini then Groq fallback, spend tracking with a hard budget cap, Whisper |
| `scripts/train.py` | Downloads the data, trains the model, writes metrics and runtime files |
| `tests/` | 38 tests: model, explanations, manual search, history, work orders, languages, and the web API |

### Machine parts in this dataset
In the dataset the parts are named comp1–comp4, and each part's failures follow one sensor and one error
code. We give them names a technician understands:

| Part | Named in app | Sensor that rises before failure | Error that precedes it |
|---|---|---|---|
| comp1 | Electrical supply / motor winding | voltage | error1 |
| comp2 | Rotor & bearings | rotation | error2, error3 |
| comp3 | Pump seal / pressure system | pressure | error4 |
| comp4 | Coupling & alignment | vibration | error5 |

## Data and manuals
- **Microsoft Azure Predictive Maintenance** (Kaggle): 100 machines, one year of hourly telemetry, plus error, maintenance and failure logs. `scripts/train.py` downloads it automatically.
- **ABB Low Voltage Motors Manual**: installation, operation, maintenance and troubleshooting (public PDF).
- **Grundfos CR/CRI/CRN Pump Manual (50 Hz, IEC)**: installation and fault finding (public PDF).

## Setup

```bash
git clone <this repo> && cd <repo>
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # then add your own keys (never commit .env)
streamlit run app.py
```

Keys (all free or very cheap):

| Variable | Where to get it |
|---|---|
| `GEMINI_API_KEY` | https://aistudio.google.com/apikey |
| `GROQ_API_KEY` | https://console.groq.com/keys (also used for Whisper voice input) |
| `TELEGRAM_BOT_TOKEN` | Telegram → @BotFather → `/newbot`; then press **Start** in your bot. The chat id is detected automatically. |

The trained model, metrics and search index are already in the repo, so the app runs straight away.
To retrain from scratch (about 10 seconds):

```bash
python -m scripts.train      # downloads the Kaggle data, trains, writes models/ and processed/
python -m src.rag            # rebuilds the manual search index
python -m pytest -q          # runs all checks
```

## Business impact
- A single avoided breakdown of a critical motor saves a mid-size textile mill **lakhs of rupees** in lost production; the model gives about **20 hours of warning** on average.
- Floor technicians get answers **in their own language** from manuals they would never read.
- Every repair becomes a searchable work order, so **knowledge stays in the company** when senior technicians leave.
- It runs on free or very cheap tools: about **US$0.003 per technician question**, and the prediction model needs no GPU.

## Team
**Techy Buddy** — a one-person team.

- **Raja Farhan** — solo developer: idea, data and prediction model, manual Q&A (RAG), Urdu and voice, automation, web interface, deployment and pitch. GitHub: [@Rajafarhan69](https://github.com/Rajafarhan69)

Built during Infinity Hack '26 (13–14 Dec 2026). No API keys are stored in this repository.
