# 🛠️ AI Maintenance Engineer for Pakistani Factories

**Infinity Hack '26 · AI Track** · Team **Techy Buddy** · built by **Raja Farhan**

[![Tests](https://github.com/Rajafarhan69/ai-maintenance-engineer/actions/workflows/tests.yml/badge.svg)](https://github.com/Rajafarhan69/ai-maintenance-engineer/actions/workflows/tests.yml) [![Live demo](https://img.shields.io/badge/live%20demo-open-00B3A6)](https://ai-maintenance-engineer-pk.streamlit.app)

Pakistan's textile, cement, pharma and food plants lose lakhs of rupees for every hour a motor, pump or
compressor breaks down unexpectedly. Repair knowledge sits in one or two senior technicians' heads, manuals
are 200–500-page English PDFs, and repair history lives in paper registers and WhatsApp chats.

This project is an **AI employee for the maintenance team** that does three jobs:

| Job | What it does |
|---|---|
| 🔮 **Predicts failures** | Scores every machine 🟢 / 🟡 / 🔴 for "will it fail in the next 24 hours?", names the part that is likely to fail, and explains why (e.g. *"Vibration up 36% in the last 24 hours"*). |
| 🗣️ **Guides the technician** | The technician asks in **English, Urdu or Roman Urdu**, by **text or voice** (*"motor bohat garam ho rahi hai aur awaaz aa rahi hai"*). Repair steps come back **in the same language**, with the **manual page number** and the machine's own repair history. |
| 📋 **Does the paperwork** | Creates **work orders** (machine, problem, priority, steps, assigned technician) automatically and sends the supervisor a **WhatsApp alert** when a machine turns 🔴. |

**Live demo:** https://ai-maintenance-engineer-pk.streamlit.app opens the new interface directly. The first visit can take a minute while the free server wakes up. The classic Streamlit page, with the same features, is at https://ai-maintenance-engineer-pk.streamlit.app/?classic=1  
**Run locally:** `streamlit run app.py` opens the new interface; the classic Streamlit page is at `/classic`  
**Demo video:** [Part 1](https://www.loom.com/share/209ac52ae1174660bdb9c09906736595) · [Part 2](https://www.loom.com/share/03bcf14258fb4bba9c2b1f5245f49748) (two parts because of Loom's 5-minute limit)  
**Pitch deck:** [Google Slides](https://docs.google.com/presentation/d/1Bh4eqm3pOFObi9J5wXmzwC-A6glEWSe9/edit?usp=sharing) · [PowerPoint](docs/Pitch_Deck.pptx) · [PDF](docs/Pitch_Deck.pdf)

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
- ✅ WhatsApp alerts to the supervisor when a machine turns 🔴 (at most one per machine every 6 hours)
- ✅ Accuracy report: precision, recall, F1, confusion matrix, per-component scores, warning lead time
- ✅ Live deployment (Streamlit Community Cloud, serving both the web app and its JSON API)
- ✅ **Test page:** type or upload new sensor rows and get an instant prediction, work order and alert
  (try [`docs/sample_new_rows.csv`](docs/sample_new_rows.csv): 4 hours of rising vibration on machine 24, which turns 🔴 for the coupling)

**New in the final version**
- ✅ **Ride along with Ustad:** a 6-stop guided walk through the whole app, with a *Try it* button at each stop (Factory floor → Machine 15 → test readings → ask a question → work orders → savings)
- ✅ **Listen:** every answer can be read aloud, Urdu answers in an Urdu voice
- ✅ **The manual's own words:** under every repair step, the exact sentence from the manual it came from, with a link to that page
- ✅ **How soon and how sure:** red machines show *"most likely in 6–18 hours"* and *"10 in 10 warnings like this were real"*, measured on the test months ([`scripts/calibrate_eta.py`](scripts/calibrate_eta.py))
- ✅ **Rupee savings calculator** on the Accuracy page: change the loss per hour and see the yearly saving
- ✅ **Two-way Telegram:** the supervisor replies `start 5` / `done 5` to update a work order, `list` to see open ones; a reminder goes out if a P1/P2 order is still open after 2 hours
- ✅ **Permanent storage:** work orders and alerts survive restarts when a free Postgres database (`DATABASE_URL`) is set; files otherwise
- ✅ Dangerous single readings turn a machine 🔴 at once; unknown machine numbers get a clear note

## Architecture

```mermaid
flowchart LR
    S["Sensor rows<br/>hourly CSV or typed"] --> F["Features<br/>3h / 24h / 7d trends,<br/>errors, part age"]
    F --> X["XGBoost<br/>5 classes"]
    F --> L["Safety limits<br/>latest reading + 3h avg"]
    X --> R{"Risk<br/>🟢 🟡 🔴"}
    L --> R
    R --> D["Factory floor<br/>+ machine page"]
    R -- 🔴 --> W["Work order<br/>priority, steps,<br/>technician"]
    W --> T["Telegram / WhatsApp<br/>alert"]
    T -- "done 5" --> W

    Q["Question<br/>text or voice<br/>EN · Urdu · Roman Urdu"] --> V["Whisper<br/>(Groq)"]
    V --> U["Understand +<br/>translate"]
    Q --> U
    U --> M["Manual search<br/>FAISS + keywords<br/>ABB motor · Grundfos pump"]
    U --> H["Repair history<br/>maintenance, errors,<br/>failures"]
    M --> A["Answer<br/>Gemini → Groq → offline"]
    H --> A
    A --> O["Steps in the same language<br/>+ manual's own words + page<br/>+ 🔊 Listen"]
    O -.-> W
```

<details><summary>The same, as text</summary>

```
                 ┌──────────────────────── Prediction ────────────────────────┐
Sensor rows ───► │ features: 3h/24h/7d averages, change vs normal, error      │ ──► 🟢🟡🔴 dashboard
(hourly CSV /    │ counts (24h), days since each part replaced, machine age   │        │
 typed by judge) │ XGBoost (5 classes: none/comp1..4) + engineering safety    │        ▼ 🔴
                 │ limits ──► risk, likely part, plain-language reasons       │   work order ──► WhatsApp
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
</details>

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
| `src/alerts.py` | WhatsApp alerts (Telegram optional), alert log |
| `src/store.py` | Saves work orders, alerts and settings: Postgres when `DATABASE_URL` is set, JSON files otherwise |
| `src/telegram_bot.py` | Two-way Telegram: `start` / `done` / `list` / `machine N` replies, 2-hour reminders |
| `src/speech.py` | Reads answers aloud (Urdu voice for Urdu) |
| `src/llm.py` | Gemini then Groq fallback, spend tracking with a hard budget cap, Whisper |
| `scripts/calibrate_eta.py` | Measures "how soon, how sure" for red machines on the test months |
| `scripts/train.py` | Downloads the data, trains the model, writes metrics and runtime files |
| `tests/` | 55 tests (run on every push by GitHub Actions): model, explanations, manual search, history, work orders, languages, and the web API |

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
| `WHATSAPP_PHONE` | The supervisor's WhatsApp number with country code, e.g. `+923001234567` |
| `GREENAPI_ID_INSTANCE`, `GREENAPI_API_TOKEN`, `GREENAPI_URL` | WhatsApp (used in the demo, free developer plan): sign up at https://console.green-api.com, create a developer instance, scan its QR code with a spare WhatsApp number, then copy idInstance, apiTokenInstance and apiUrl. |
| `GREENAPI_GROUP_ID` | The "Ustad Alerts" group (looks like `1203...@g.us`). Press "Make the alert group" on the Get alerts page once, then copy the id it shows here, so the group survives app restarts. |
| `ALERTS_ADMIN_CODE` | Optional: a code that must be typed to make the alert group. |
| `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN` | WhatsApp alternative: Twilio (paid; Twilio has no free trial in Pakistan). Optional `TWILIO_WHATSAPP_FROM`. |
| `WHATSAPP_APIKEY` | WhatsApp alternative: CallMeBot, free for personal use (https://www.callmebot.com/blog/free-api-whatsapp-messages/; sign-ups pause when the bot is full) |
| `TELEGRAM_BOT_TOKEN` | Optional. Telegram → @BotFather → `/newbot`; then press **Start** in your bot. The chat id is detected automatically. |

### Why WhatsApp and not Telegram

Telegram does not work in Pakistan without a proxy or VPN, so a supervisor on a factory floor
could miss an alert. WhatsApp is on almost every phone in Pakistan and works on any network, so
alerts go to WhatsApp. Telegram still works for teams that have a VPN.

For the hackathon we send WhatsApp through **Green-API** (free developer plan, works from Pakistan:
Twilio offers no free trial here). A real plant would move to Meta's official WhatsApp Business
Cloud API; only `send_whatsapp` in `src/alerts.py` changes.

**Judges can get the alerts themselves:** the **Get alerts** page shows a QR code and a "Join the group
on WhatsApp" button for the **Ustad Alerts** group. Scan, tap "Join group", press "Send a test alert",
and the message arrives within seconds; a red machine's alert follows the same way. People join by
their own tap, so nobody can be added by someone else typing their number. Green-API's free plan talks
to only 3 chats a month and a group counts as one, so every alert goes to that one group.

**Coming next:** Slack and email alerts, for bigger plants with a control room or a maintenance
office that works from a computer.

The trained model, metrics and search index are already in the repo, so the app runs straight away.
To retrain from scratch (about 10 seconds):

```bash
python -m scripts.train      # downloads the Kaggle data, trains, writes models/ and processed/
python -m src.rag            # rebuilds the manual search index
python -m pytest -q          # runs all checks
```

## Business impact
- The **savings calculator** on the Accuracy page: with Rs 50,000 lost per stopped hour and 4 hours saved per caught failure, the 171 failures caught in the test months are worth about **Rs 14 crore a year for 100 machines** (about Rs 13.5 lakh per machine). Every number can be changed.
- Suggested price: **Rs 2,000 per machine per month** (Rs 24,000 a year), well under 2% of the saving.
- A single avoided breakdown of a critical motor saves a mid-size textile mill **lakhs of rupees** in lost production; the model gives about **20 hours of warning** on average.
- Floor technicians get answers **in their own language** from manuals they would never read.
- Every repair becomes a searchable work order, so **knowledge stays in the company** when senior technicians leave.
- It runs on free or very cheap tools: about **US$0.003 per technician question**, and the prediction model needs no GPU.

## FAQ for judges
**How do I test it with new sensor readings?**
Open **Test new readings**. Pick a ready example (for example "Vibration rising · machine 24"), type a few hours of readings, or upload a CSV such as [`docs/sample_new_rows.csv`](docs/sample_new_rows.csv). Column names can be upper-case or slightly different (`Vibration`, `RPM`, `machine_id`); extra columns are ignored. The machine gets a colour, the likely part and the reasons, and a red result creates a work order and an alert.

**How does the language switch work?**
The English / Roman Urdu / اردو switch in the side menu changes every page at once; Urdu also turns the layout right-to-left. Questions can be typed or spoken in any of the three, and the answer comes back in the language of the question. Voice in English or Roman Urdu mode is written in Roman Urdu; in Urdu mode, in Urdu script.

**Why is the data from 2015?**
It is the best free dataset with real recorded failures for 100 machines (hourly voltage, rpm, pressure and vibration, plus error, repair and failure logs). The model was trained on Jan–Jul, tuned on Aug–Sep and tested on Oct–Dec, which it never saw. A factory connects its own sensors in the same four columns.

**What happens if the AI is offline?**
Predictions never need the AI: they come from the trained model and safety limits. For questions, Gemini is tried first, then Groq, and if both fail the app answers straight from the manuals' troubleshooting tables, still with page numbers. Gemini spend has a hard cap of US$5.

**Can I get a real alert on my phone?**
Yes. Open **Get alerts**, scan the QR code (or tap the link) to join the "Ustad Alerts" WhatsApp group, then press **Send a test alert**. Your number is never shown on the site.

## Team
**Techy Buddy** — a one-person team.

- **Raja Farhan** — solo developer: idea, data and prediction model, manual Q&A (RAG), Urdu and voice, automation, web interface, deployment and pitch. GitHub: [@Rajafarhan69](https://github.com/Rajafarhan69)

Built during Infinity Hack '26 (13–14 Dec 2026). No API keys are stored in this repository.
