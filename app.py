"""AI Maintenance Engineer for Pakistani Factories — Streamlit app.

Run locally:  streamlit run app.py
"""
from __future__ import annotations

import io
import json

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src import alerts, llm, workorders
from src.config import PROCESSED_DIR, SENSORS
from src.predictor import (
    COMPONENT_INFO, SENSOR_NAMES, SENSOR_UNITS, STATUS_EMOJI, get_predictor, live_predict,
    recent_telemetry, snapshot, test_features,
)

st.set_page_config(page_title="AI Maintenance Engineer", page_icon="🛠️", layout="wide")

DEMO_TIME = pd.Timestamp("2015-12-30 21:00")
STATUS_LABEL = {"green": "🟢 Healthy", "yellow": "🟡 Watch", "red": "🔴 At risk"}

st.markdown("""
<style>
.block-container {padding-top: 1.6rem;}
.tile {border-radius: 8px; padding: 6px 0; text-align: center; font-weight: 600; font-size: 0.85rem;
       color: #111; margin-bottom: 6px;}
.t-green {background: #c8f0d2;} .t-yellow {background: #ffe9a8;} .t-red {background: #ffb3b3;}
.step {padding: 2px 0;}
.urdu {direction: rtl; text-align: right; font-size: 1.15rem; line-height: 2.1rem;}
</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------- cached resources
@st.cache_resource(show_spinner="Loading prediction model…")
def predictor():
    return get_predictor()


@st.cache_resource(show_spinner="Loading manual search index…")
def manual_search():
    from src.rag import get_search
    return get_search()


@st.cache_data(show_spinner=False)
def timeline() -> list[pd.Timestamp]:
    return sorted(test_features()["datetime"].unique())


@st.cache_data(show_spinner="Scoring the fleet…")
def fleet_at(ts: pd.Timestamp) -> pd.DataFrame:
    return snapshot(ts)


@st.cache_data(show_spinner=False)
def metrics() -> dict:
    return json.loads((PROCESSED_DIR / "metrics.json").read_text())


# ---------------------------------------------------------------- automation
def automate(row: pd.Series, reasons: list[str], send_alert: bool = True) -> tuple[dict, dict | None]:
    """Red machine -> work order (+ Telegram alert to the supervisor)."""
    comp = row["likely_component"]
    wo = workorders.create(
        machine_id=int(row["machineID"]),
        problem=f"Predicted {COMPONENT_INFO[comp]['name'].lower()} failure within 24h "
                f"(risk {row['risk']*100:.0f}%)",
        component=comp, risk=float(row["risk"]), status=row["status"], reasons=reasons, source="auto",
    )
    alert = None
    if send_alert:
        alert = alerts.alert_red_machine(int(row["machineID"]), float(row["risk"]), comp,
                                         COMPONENT_INFO[comp]["name"], reasons, wo)
    return wo, alert


def run_automation(df: pd.DataFrame) -> list[str]:
    msgs = []
    p = predictor()
    for _, row in df[df["status"] == "red"].iterrows():
        wo, alert = automate(row, p.explain(row))
        status = ("alert sent ✅" if alert and alert.get("delivered") else
                  f"alert: {alert.get('skipped') or alert.get('info')}" if alert else "")
        msgs.append(f"Machine {int(row['machineID'])}: work order **{wo['id']}** → {wo['assigned_to']} · {status}")
    return msgs


# ---------------------------------------------------------------- shared widgets
def fleet_tiles(df: pd.DataFrame, per_row: int = 10):
    rows = df.sort_values("machineID").to_dict("records")
    for i in range(0, len(rows), per_row):
        cols = st.columns(per_row)
        for c, r in zip(cols, rows[i:i + per_row]):
            c.markdown(f"<div class='tile t-{r['status']}' title='risk {r['risk']*100:.0f}%'>"
                       f"{STATUS_EMOJI[r['status']]} M{int(r['machineID'])}</div>", unsafe_allow_html=True)


def kpis(df: pd.DataFrame):
    c = df["status"].value_counts()
    a, b, d, e = st.columns(4)
    a.metric("Machines", len(df))
    b.metric("🟢 Healthy", int(c.get("green", 0)))
    d.metric("🟡 Watch", int(c.get("yellow", 0)))
    e.metric("🔴 At risk (24h)", int(c.get("red", 0)))


def machine_detail(row: pd.Series, sensor_hist: pd.DataFrame | None):
    p = predictor()
    comp = row["likely_component"]
    reasons = p.explain(row)
    left, right = st.columns([1, 1.4])
    with left:
        st.markdown(f"### Machine {int(row['machineID'])} — {STATUS_LABEL[row['status']]}")
        st.metric("Failure risk (next 24h)", f"{row['risk']*100:.1f}%")
        st.markdown(f"**Most likely part:** {COMPONENT_INFO[comp]['name']} (`{comp}`) · "
                    f"{COMPONENT_INFO[comp]['urdu']}")
        st.markdown("**Why (explained):**")
        for r in reasons:
            st.markdown(f"- {r}")
        from src.history import history_summary
        with st.expander("📜 Repair history of this machine", expanded=row["status"] != "green"):
            for line in history_summary(int(row["machineID"]), comp, row.get("datetime")):
                st.markdown(f"- {line}")
        b1, b2 = st.columns(2)
        if b1.button("📝 Create work order", key=f"wo_{row['machineID']}_{row.get('datetime')}"):
            wo, _ = automate(row, reasons, send_alert=False)
            st.success(f"Work order {wo['id']} assigned to {wo['assigned_to']} ({wo['trade']})")
            st.code(workorders.to_text(wo))
        if b2.button("🔔 Alert supervisor", key=f"al_{row['machineID']}_{row.get('datetime')}"):
            wo, alert = automate(row, reasons, send_alert=False)
            alert = alerts.alert_red_machine(int(row["machineID"]), float(row["risk"]), comp,
                                             COMPONENT_INFO[comp]["name"], reasons, wo, force=True)
            if alert.get("delivered"):
                st.success("Telegram alert sent to supervisor ✅")
            else:
                st.warning(f"Alert logged in app; Telegram: {alert.get('info')}")
    with right:
        if sensor_hist is not None and len(sensor_hist):
            h = sensor_hist.melt(id_vars="datetime", value_vars=SENSORS, var_name="sensor", value_name="value")
            h["sensor"] = h["sensor"].map(lambda s: f"{SENSOR_NAMES[s]} ({SENSOR_UNITS[s]})")
            fig = px.line(h, x="datetime", y="value", facet_row="sensor", height=520)
            fig.update_yaxes(matches=None, title_text="")
            fig.for_each_annotation(lambda a: a.update(text=a.text.split("=")[-1]))
            fig.update_layout(margin=dict(l=10, r=10, t=30, b=10), showlegend=False,
                              title="Sensor readings (last 7 days)")
            st.plotly_chart(fig, use_container_width=True)


# ---------------------------------------------------------------- pages
def page_dashboard():
    st.title("🏭 Fleet health dashboard")
    st.caption("Every machine scored by the failure-prediction model: will it fail in the next 24 hours? "
               "The dataset covers 2015, so the plant clock below replays that year's unseen test period "
               "(Oct–Dec 2015) hour by hour.")
    times = timeline()
    c1, c2 = st.columns([3, 1])
    with c1:
        ts = st.select_slider("🕒 Plant clock", options=times, value=DEMO_TIME,
                              format_func=lambda t: pd.Timestamp(t).strftime("%d %b %Y %H:%M"))
    with c2:
        auto = st.toggle("⚡ Auto work orders + alerts", value=False,
                         help="When on, every 🔴 machine at this time gets a work order and a Telegram "
                              "alert automatically (max one alert per machine every 6 hours).")
    df = fleet_at(pd.Timestamp(ts))
    kpis(df)
    fleet_tiles(df)
    if auto:
        for m in run_automation(df):
            st.toast(m)
    elif (df["status"] == "red").any():
        if st.button(f"⚡ Create work orders + alert supervisor for {int((df.status=='red').sum())} 🔴 machine(s)"):
            for m in run_automation(df):
                st.markdown("- " + m)

    st.divider()
    ranked = df.sort_values("risk", ascending=False)
    options = ranked["machineID"].astype(int).tolist()
    mid = st.selectbox("Inspect machine (sorted by risk)", options,
                       format_func=lambda m: f"Machine {m} — {STATUS_EMOJI[df.set_index('machineID').loc[m, 'status']]} "
                                             f"{df.set_index('machineID').loc[m, 'risk']*100:.0f}%")
    row = df[df["machineID"] == mid].iloc[0]
    tf = test_features()
    hist = tf[(tf.machineID == mid) & (tf.datetime <= ts) & (tf.datetime > pd.Timestamp(ts) - pd.Timedelta(days=7))]
    machine_detail(row, hist[["datetime"] + SENSORS])

    with st.expander("🔎 Did the prediction come true? (ground truth from the failure log)"):
        actual = row["label"]
        if actual != "none":
            st.success(f"Yes — machine {mid} really had a **{actual}** failure within 24 hours of this moment.")
        else:
            st.info(f"No failure of machine {mid} in the 24 hours after this moment.")
        table = ranked[["machineID", "status", "risk", "likely_component", "label"]].head(15).copy()
        table["risk"] = (table["risk"] * 100).round(1)
        table.columns = ["Machine", "Status", "Risk %", "Predicted part", "Actual failure in next 24h"]
        st.dataframe(table, hide_index=True, use_container_width=True)


def page_new_data():
    st.title("🧪 Test with new sensor readings")
    st.markdown("Type or upload **new hourly sensor rows** (`machineID, volt, rotate, pressure, vibration`, "
                "optional `datetime`). They are added to the end of that machine's history and the model "
                "re-scores it instantly. A 🔴 result creates a work order and alerts the supervisor.")
    presets = {
        "Normal readings (machine 40)": pd.DataFrame({"machineID": [40] * 3, "volt": [171, 169, 172],
                                                     "rotate": [452, 449, 455], "pressure": [101, 99, 100],
                                                     "vibration": [40, 41, 39]}),
        "Vibration rising — coupling/alignment (machine 24)": pd.DataFrame(
            {"machineID": [24] * 4, "volt": [170] * 4, "rotate": [450] * 4, "pressure": [100] * 4,
             "vibration": [58, 63, 68, 72]}),
        "Voltage spike — electrical (machine 36)": pd.DataFrame(
            {"machineID": [36] * 3, "volt": [228, 236, 241], "rotate": [445] * 3, "pressure": [101] * 3,
             "vibration": [41] * 3}),
        "Pressure surge — pump seal (machine 30)": pd.DataFrame(
            {"machineID": [30] * 3, "volt": [170] * 3, "rotate": [450] * 3, "pressure": [162, 170, 178],
             "vibration": [40] * 3}),
    }
    choice = st.selectbox("Start from an example (then edit any cell)", list(presets))
    uploaded = st.file_uploader("…or upload a CSV", type=["csv"])
    base = pd.read_csv(uploaded) if uploaded else presets[choice]
    rows = st.data_editor(base, num_rows="dynamic", use_container_width=True, key=f"editor_{choice}_{bool(uploaded)}")
    auto = st.toggle("⚡ Auto work order + Telegram alert when a machine turns 🔴", value=True)
    if st.button("▶️ Predict", type="primary"):
        try:
            with st.spinner("Re-scoring machines with the new rows…"):
                res = live_predict(rows)
        except Exception as e:
            st.error(f"Could not read the rows: {e}")
            return
        touched = res[res["updated_by_new_rows"]]
        st.session_state["last_new_rows"] = (rows, touched)
        for _, row in touched.iterrows():
            st.markdown(f"## Machine {int(row['machineID'])}: {STATUS_LABEL[row['status']]} — "
                        f"risk {row['risk']*100:.1f}%")
            reasons = predictor().explain(row)
            st.markdown(f"**Likely part:** {COMPONENT_INFO[row['likely_component']]['name']}  \n"
                        f"ML model risk {row['model_risk']*100:.1f}% · safety-limit check "
                        f"{'triggered' if row['rule_risk'] > 0 else 'ok'}")
            for r in reasons:
                st.markdown(f"- {r}")
            if row["status"] == "red" and auto:
                wo, alert = automate(row, reasons)
                st.success(f"Work order **{wo['id']}** created ({wo['priority']}) and assigned to "
                           f"**{wo['assigned_to']}** ({wo['trade']}).")
                st.code(workorders.to_text(wo))
                if alert and alert.get("delivered"):
                    st.success("🔔 Telegram alert sent to the supervisor.")
                elif alert:
                    st.warning(f"🔔 Alert logged in the app. Telegram: {alert.get('skipped') or alert.get('info')}")
            hist = recent_telemetry()
            h = hist[hist.machineID == row["machineID"]].tail(72)
            new = rows[rows["machineID"].astype(int) == int(row["machineID"])].copy() if "machineID" in rows else None
            if new is not None and len(new):
                last = h["datetime"].max() if len(h) else pd.Timestamp("2016-01-01")
                new["datetime"] = [last + pd.Timedelta(hours=i + 1) for i in range(len(new))]
                h = pd.concat([h, new[["datetime", "machineID"] + SENSORS]])
            fig = go.Figure()
            for s in SENSORS:
                fig.add_trace(go.Scatter(x=h["datetime"], y=h[s], name=SENSOR_NAMES[s], mode="lines+markers",
                                         marker=dict(size=3)))
            fig.add_vrect(x0=new["datetime"].min() if new is not None and len(new) else h["datetime"].max(),
                          x1=h["datetime"].max(), fillcolor="orange", opacity=0.15, line_width=0,
                          annotation_text="new rows")
            fig.update_layout(height=320, margin=dict(l=10, r=10, t=30, b=10), title="Last 3 days + new rows")
            st.plotly_chart(fig, use_container_width=True)


def page_ask():
    st.title("🔧 Ask the AI Maintenance Engineer")
    st.markdown("Describe the problem in **English, Urdu or Roman Urdu** — by text or voice. "
                "The answer comes back in the same language with repair steps and **manual page numbers**.  \n"
                "<span class='urdu'>مسئلہ اردو میں لکھیں یا بول کر بتائیں</span>", unsafe_allow_html=True)
    examples = [
        "Motor is overheating while running, what should I check?",
        "motor bohat garam ho rahi hai aur awaaz aa rahi hai",
        "پمپ سے پانی کم آ رہا ہے",
        "Machine 17 pe phir se noise aa raha hai, pehle kya hua tha?",
        "The motor-protective circuit breaker trips as soon as I switch on",
        "bearing mein grease kab dalni chahiye?",
    ]
    ex_cols = st.columns(3)
    for i, ex in enumerate(examples):
        if ex_cols[i % 3].button(ex, key=f"ex{i}", use_container_width=True):
            st.session_state["question"] = ex

    c1, c2 = st.columns([3, 1])
    with c2:
        machine = st.number_input("Machine no. (optional)", min_value=0, max_value=999, value=0, step=1,
                                  help="0 = not about a specific machine")
        audio = st.audio_input("🎤 Speak (Urdu / English)")
        if audio is not None and st.session_state.get("last_audio") != audio.getvalue()[:2000]:
            st.session_state["last_audio"] = audio.getvalue()[:2000]
            try:
                with st.spinner("Transcribing with Whisper…"):
                    st.session_state["question"] = llm.transcribe(audio.getvalue(), "voice.wav")
            except Exception as e:
                st.error(f"Voice input failed: {e}")
    with c1:
        q = st.text_area("Your problem", key="question", height=110,
                         placeholder="e.g. motor bohat garam ho rahi hai aur awaaz aa rahi hai")
    if st.button("🔍 Get repair steps", type="primary", disabled=not (q or "").strip()):
        from src.agent import ask
        manual_search()
        status = None
        if machine:
            live = live_predict()
            m = live[live.machineID == machine]
            if len(m):
                r = m.iloc[0]
                status = {"status": STATUS_LABEL[r["status"]], "risk_24h": f"{r['risk']*100:.0f}%",
                          "likely_part": COMPONENT_INFO[r["likely_component"]]["name"],
                          "signals": "; ".join(predictor().explain(r)[:3])}
        with st.spinner("Reading the manuals and repair history…"):
            st.session_state["answer"] = ask(q, machine_id=int(machine) if machine else None, machine_status=status)
    a = st.session_state.get("answer")
    if a:
        show_answer(a)


def show_answer(a):
    rtl = a.language == "urdu"
    wrap = (lambda s: f"<div class='urdu'>{s}</div>") if rtl else (lambda s: s)
    lang_badge = {"english": "English", "urdu": "اردو", "roman_urdu": "Roman Urdu"}[a.language]
    st.caption(f"Detected language: **{lang_badge}** · understood as: _{a.english}_ · "
               f"answered by {a.provider}")
    if a.offline:
        st.warning("Both AI providers are unavailable right now — showing the manual's troubleshooting table.")
    st.markdown(wrap(f"**{a.answer}**"), unsafe_allow_html=True)
    if a.safety:
        st.markdown(wrap(f"⚠️ {a.safety}"), unsafe_allow_html=True)
    steps_md = "".join(f"<div class='step'>{i}. {s}</div>" for i, s in enumerate(a.steps, 1))
    st.markdown(wrap(steps_md) if rtl else "\n".join(f"{i}. {s}" for i, s in enumerate(a.steps, 1)),
                unsafe_allow_html=True)
    if a.citations:
        st.info("📖 Manual reference: " + " · ".join(f"**{c['manual']}, page {c['page']}**" for c in a.citations))
    if a.history_note or a.history_lines:
        with st.expander("📜 Repair history used", expanded=bool(a.history_note)):
            if a.history_note:
                st.markdown(wrap(a.history_note), unsafe_allow_html=True)
            for line in a.history_lines:
                st.markdown(f"- {line}")
    with st.expander("📄 Manual excerpts the answer is based on"):
        for h in a.sources:
            st.markdown(f"**{h.manual} — page {h.page}** (match {h.score:.2f})")
            st.text(h.text[:700])
    mid = a.machine_id or st.number_input("Machine for the work order", 1, 999, 1, key="wo_mid")
    if st.button("📝 Create work order from this answer"):
        wo = workorders.create(
            machine_id=int(mid), problem=a.english, component=a.likely_component,
            status={"P1 - Critical": "red", "P2 - High": "yellow"}.get(a.priority, "green"),
            steps=a.steps, references=a.citations, source="technician", language=a.language,
        )
        st.success(f"Work order {wo['id']} assigned to {wo['assigned_to']} ({wo['trade']}).")
        st.code(workorders.to_text(wo))


def page_workorders():
    st.title("📋 Work orders")
    orders = workorders.load_all()
    if not orders:
        st.info("No work orders yet. They are created automatically when a machine turns 🔴, "
                "or from an AI answer.")
        return
    df = pd.DataFrame(orders)
    c = df["status"].value_counts()
    a, b, d = st.columns(3)
    a.metric("Open", int(c.get("Open", 0)))
    b.metric("In progress", int(c.get("In progress", 0)))
    d.metric("Closed", int(c.get("Closed", 0)))
    show = df[["id", "created_at", "machine_id", "part", "priority", "assigned_to", "status", "source"]]
    st.dataframe(show.iloc[::-1], hide_index=True, use_container_width=True)
    st.download_button("⬇️ Download all (CSV)", df.drop(columns=["steps", "references", "reasons"]).to_csv(index=False),
                       "work_orders.csv", "text/csv")
    for wo in reversed(orders[-20:]):
        with st.expander(f"{wo['id']} · Machine {wo['machine_id']} · {wo['priority']} · {wo['status']}"):
            st.code(workorders.to_text(wo))
            new = st.selectbox("Status", ["Open", "In progress", "Closed"],
                               index=["Open", "In progress", "Closed"].index(wo["status"]), key=f"st_{wo['id']}")
            if new != wo["status"]:
                workorders.update_status(wo["id"], new)
                st.rerun()


def page_alerts():
    st.title("🔔 Supervisor alerts")
    ready = alerts.telegram_ready()
    st.markdown(f"Telegram bot: {'✅ configured' if ready else '❌ not configured (set TELEGRAM_BOT_TOKEN)'}")
    if ready:
        cid = alerts.chat_id()
        st.markdown(f"Supervisor chat: {'✅ connected' if cid else '⏳ open the bot in Telegram and press **Start**, then reload'}")
        if st.button("Send test message"):
            ok, info = alerts.send_telegram("✅ Test from AI Maintenance Engineer: alerts are working.")
            (st.success if ok else st.error)(info)
    log = alerts.load_log()
    if log:
        df = pd.DataFrame(log)[["time", "machine_id", "risk", "channel", "delivered", "info"]].iloc[::-1]
        st.dataframe(df, hide_index=True, use_container_width=True)
        with st.expander("Last alert text"):
            st.text(log[-1]["text"])
    else:
        st.info("No alerts yet.")


def page_accuracy():
    st.title("📊 Prediction accuracy report")
    m = metrics()
    st.markdown(f"**Task:** {m['task']}  \n"
                f"Trained on **{m['train_period']}**, threshold tuned on **{m['valid_period']}**, "
                f"tested on **unseen {m['test_period']}** ({m['rows']['test']:,} machine-time points, "
                f"{m['positives_test']:,} of them within 24h of a real failure).")
    full = m.get("full_system_at_red", m["binary_at_red"])
    a, b, c, d = st.columns(4)
    a.metric("Precision", f"{full['precision']*100:.1f}%", help="Of the 🔴 warnings, how many were real")
    b.metric("Recall", f"{full['recall']*100:.1f}%", help="Of the real pre-failure moments, how many were flagged")
    c.metric("F1 score", f"{full['f1']:.3f}")
    d.metric("Failures caught", f"{m['failure_events_caught']}/{m['failure_events_test']}",
             help="Real failures in the test period flagged 🔴 at least once in the 24h before")
    st.success(f"On average the system warned **{m['avg_warning_hours']} hours before** the failure. "
               f"ROC-AUC {m['roc_auc']}, PR-AUC {m['pr_auc']}. "
               f"Correct failing part identified in {m['component_accuracy_on_failures']*100:.1f}% of cases.")
    cm = full["confusion_matrix"]
    fig = px.imshow([[cm[0][0], cm[0][1]], [cm[1][0], cm[1][1]]], text_auto=True,
                    x=["Predicted OK", "Predicted 🔴"], y=["Actually OK", "Failure within 24h"],
                    color_continuous_scale="Oranges", title="Confusion matrix (test period)")
    fig.update_layout(height=380, coloraxis_showscale=False)
    l, r = st.columns(2)
    l.plotly_chart(fig, use_container_width=True)
    rows = []
    for name in ["comp1", "comp2", "comp3", "comp4"]:
        pc = m["per_class"][name]
        rows.append({"Part": f"{name} — {COMPONENT_INFO[name]['name']}", "Precision": round(pc["precision"], 3),
                     "Recall": round(pc["recall"], 3), "F1": round(pc["f1-score"], 3), "Cases": int(pc["support"])})
    r.markdown("**Per-component results**")
    r.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
    r.markdown(f"Thresholds: 🟡 risk ≥ {m['thresholds']['yellow']}, 🔴 risk ≥ {m['thresholds']['red']} "
               "(red threshold chosen for best F1 on the validation months, never on the test months).")
    with st.expander("ML model only vs. full system (ML + safety limits)"):
        st.json({"ml_model_only": m["binary_at_red"], "full_system": full})


def page_about():
    st.title("ℹ️ How it works")
    st.markdown("""
**Problem:** Pakistani textile, cement, pharma and food plants lose lakhs of rupees per hour of unplanned
downtime; repair knowledge lives in a few senior technicians' heads; manuals are long English PDFs.

**What this system does**
1. **Predicts failures** — XGBoost on hourly voltage / rotation / pressure / vibration, error logs and
   maintenance history (Microsoft Azure Predictive Maintenance dataset, 100 machines, 1 year), plus
   engineering safety limits. Every machine is shown 🟢 / 🟡 / 🔴 with the reason.
2. **Guides the technician** — questions in English, Urdu or Roman Urdu (text or voice via Whisper) are
   answered with repair steps and page numbers from real manufacturer manuals (ABB motors, Grundfos
   pumps) using retrieval-augmented generation, plus the machine's own repair history.
3. **Does the paperwork** — work orders with priority, steps and the right technician; Telegram alert to
   the supervisor when a machine turns 🔴.
""")
    st.code("""Sensor rows ─► features (24h trends, errors, part age) ─► XGBoost + safety limits ─► 🟢🟡🔴 dashboard
                                                                       └─► 🔴 ─► work order ─► Telegram alert
Technician text / voice ─► Whisper (Groq) ─► language detect ─► LLM: understand + translate
      ├─► manual search  (PDF ─► page chunks + troubleshooting tables ─► FAISS + keyword)
      ├─► repair history (maintenance + error + failure logs)
      └─► LLM answer in same language + page references ─► optional work order""", language="text")
    s = llm.spend_summary()
    st.caption(f"LLM: Gemini (primary, capped at ${s['gemini_budget_usd']:.2f}; used ${s.get('gemini_usd', 0):.3f}) "
               f"→ Groq (free fallback) → offline manual tables. Calls: Gemini {s.get('gemini_calls', 0)}, "
               f"Groq {s.get('groq_calls', 0)}.")


# ---------------------------------------------------------------- navigation
PAGES = {
    "🏭 Fleet dashboard": page_dashboard,
    "🔧 Ask the AI engineer": page_ask,
    "🧪 Test new sensor data": page_new_data,
    "📋 Work orders": page_workorders,
    "🔔 Alerts": page_alerts,
    "📊 Accuracy report": page_accuracy,
    "ℹ️ How it works": page_about,
}
with st.sidebar:
    st.markdown("## 🛠️ AI Maintenance Engineer")
    st.caption("for Pakistani factories · Infinity Hack '26")
    page = st.radio("Go to", list(PAGES), label_visibility="collapsed")
    st.divider()
    st.caption("Predict failures · guide technicians in Urdu/English · automate the paperwork")
PAGES[page]()
