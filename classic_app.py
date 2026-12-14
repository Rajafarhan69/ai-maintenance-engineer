"""AI Maintenance Engineer for Pakistani Factories — Streamlit app.

Original Streamlit interface. Served by app.py (streamlit run app.py).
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
from src.i18n import EXAMPLES, LANGS, part, t
from src.predictor import (
    COMPONENT_INFO, SENSOR_NAMES, SENSOR_UNITS, STATUS_EMOJI, get_predictor, live_predict,
    recent_telemetry, snapshot, test_features,
)

st.set_page_config(page_title="AI Maintenance Engineer", page_icon="🛠️", layout="wide")

DEMO_TIME = pd.Timestamp("2015-12-30 21:00")


def L() -> str:
    """Current interface language: en / ru (Roman Urdu) / ur (Urdu script)."""
    return st.session_state.get("ui_lang", "en")


def T(key: str, **kw) -> str:
    return t(key, L(), **kw)


def status_label(s: str) -> str:
    return T(f"st_{s}")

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
    # v2 (language-aware explanations): start from a fresh object after an update
    get_predictor.cache_clear()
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
    """Red machine -> work order (+ WhatsApp alert to the supervisor)."""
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
        wo, alert = automate(row, p.explain(row, lang=L()))
        status = ("alert sent ✅" if alert and alert.get("delivered") else
                  f"alert: {alert.get('skipped') or alert.get('info')}" if alert else "")
        msgs.append(f"{T('machine')} {int(row['machineID'])}: work order **{wo['id']}** → {wo['assigned_to']} · {status}")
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
    a.metric(T("kpi_machines"), len(df))
    b.metric(T("st_green"), int(c.get("green", 0)))
    d.metric(T("st_yellow"), int(c.get("yellow", 0)))
    e.metric(T("kpi_red"), int(c.get("red", 0)))


def machine_detail(row: pd.Series, sensor_hist: pd.DataFrame | None):
    p = predictor()
    comp = row["likely_component"]
    reasons = p.explain(row)
    shown = p.explain(row, lang=L())
    left, right = st.columns([1, 1.4])
    with left:
        st.markdown(f"### {T('machine')} {int(row['machineID'])} — {status_label(row['status'])}")
        st.metric(T("risk_metric"), f"{row['risk']*100:.1f}%")
        st.markdown(f"**{T('likely_part')}:** {part(comp, L())} (`{comp}`)")
        st.markdown(f"**{T('why')}:**")
        for r in shown:
            st.markdown(f"- {r}")
        from src.history import history_summary
        with st.expander(T("history_exp"), expanded=row["status"] != "green"):
            for line in history_summary(int(row["machineID"]), comp, row.get("datetime")):
                st.markdown(f"- {line}")
        b1, b2 = st.columns(2)
        if b1.button(T("btn_wo"), key=f"wo_{row['machineID']}_{row.get('datetime')}"):
            wo, _ = automate(row, reasons, send_alert=False)
            st.success(T("wo_assigned", id=wo["id"], who=wo["assigned_to"], trade=wo["trade"]))
            st.code(workorders.to_text(wo))
        if b2.button(T("btn_alert"), key=f"al_{row['machineID']}_{row.get('datetime')}"):
            wo, alert = automate(row, reasons, send_alert=False)
            alert = alerts.alert_red_machine(int(row["machineID"]), float(row["risk"]), comp,
                                             COMPONENT_INFO[comp]["name"], reasons, wo, force=True)
            if alert.get("delivered"):
                st.success(T("alert_sent"))
            else:
                st.warning(T("alert_logged", info=alert.get("info")))
    with right:
        if sensor_hist is not None and len(sensor_hist):
            h = sensor_hist.melt(id_vars="datetime", value_vars=SENSORS, var_name="sensor", value_name="value")
            h["sensor"] = h["sensor"].map(lambda s: f"{SENSOR_NAMES[s]} ({SENSOR_UNITS[s]})")
            fig = px.line(h, x="datetime", y="value", facet_row="sensor", height=520)
            fig.update_yaxes(matches=None, title_text="")
            fig.for_each_annotation(lambda a: a.update(text=a.text.split("=")[-1]))
            fig.update_layout(margin=dict(l=10, r=10, t=30, b=10), showlegend=False,
                              title=T("chart_title"))
            st.plotly_chart(fig, use_container_width=True)


# ---------------------------------------------------------------- pages
def page_dashboard():
    st.title(T("dash_title"))
    st.caption(T("dash_caption"))
    times = timeline()
    c1, c2 = st.columns([3, 1])
    with c1:
        ts = st.select_slider(T("plant_clock"), options=times, value=DEMO_TIME,
                              format_func=lambda t: pd.Timestamp(t).strftime("%d %b %Y %H:%M"))
    with c2:
        auto = st.toggle(T("auto_toggle"), value=False, help=T("auto_help"))
    df = fleet_at(pd.Timestamp(ts))
    kpis(df)
    fleet_tiles(df)
    if auto:
        for m in run_automation(df):
            st.toast(m)
    elif (df["status"] == "red").any():
        if st.button(T("run_auto_btn", n=int((df.status == "red").sum()))):
            for m in run_automation(df):
                st.markdown("- " + m)

    st.divider()
    ranked = df.sort_values("risk", ascending=False)
    options = ranked["machineID"].astype(int).tolist()
    mid = st.selectbox(T("inspect"), options,
                       format_func=lambda m: f"{T('machine')} {m} — {STATUS_EMOJI[df.set_index('machineID').loc[m, 'status']]} "
                                             f"{df.set_index('machineID').loc[m, 'risk']*100:.0f}%")
    row = df[df["machineID"] == mid].iloc[0]
    tf = test_features()
    hist = tf[(tf.machineID == mid) & (tf.datetime <= ts) & (tf.datetime > pd.Timestamp(ts) - pd.Timedelta(days=7))]
    machine_detail(row, hist[["datetime"] + SENSORS])

    with st.expander(T("truth_exp")):
        actual = row["label"]
        if actual != "none":
            st.success(T("truth_yes", m=mid, c=actual))
        else:
            st.info(T("truth_no", m=mid))
        table = ranked[["machineID", "status", "risk", "likely_component", "label"]].head(15).copy()
        table["risk"] = (table["risk"] * 100).round(1)
        table["status"] = table["status"].map(status_label)
        table.columns = T("tbl_cols").split("|")
        st.dataframe(table, hide_index=True, use_container_width=True)


def page_new_data():
    st.title(T("new_title"))
    st.markdown(T("new_intro"))
    names = T("presets").split("|")
    presets = {
        names[0]: pd.DataFrame({"machineID": [40] * 3, "volt": [171, 169, 172],
                                                     "rotate": [452, 449, 455], "pressure": [101, 99, 100],
                                                     "vibration": [40, 41, 39]}),
        names[1]: pd.DataFrame(
            {"machineID": [24] * 4, "volt": [170] * 4, "rotate": [450] * 4, "pressure": [100] * 4,
             "vibration": [58, 63, 68, 72]}),
        names[2]: pd.DataFrame(
            {"machineID": [36] * 3, "volt": [228, 236, 241], "rotate": [445] * 3, "pressure": [101] * 3,
             "vibration": [41] * 3}),
        names[3]: pd.DataFrame(
            {"machineID": [30] * 3, "volt": [170] * 3, "rotate": [450] * 3, "pressure": [162, 170, 178],
             "vibration": [40] * 3}),
    }
    idx = st.selectbox(T("preset_label"), range(len(names)), format_func=lambda i: names[i])
    choice = names[idx]
    uploaded = st.file_uploader(T("upload"), type=["csv"])
    base = pd.read_csv(uploaded) if uploaded else presets[choice]
    rows = st.data_editor(base, num_rows="dynamic", use_container_width=True, key=f"editor_{idx}_{bool(uploaded)}")
    auto = st.toggle(T("auto_new"), value=True)
    if st.button(T("predict"), type="primary"):
        try:
            with st.spinner(T("rescoring")):
                res = live_predict(rows)
        except Exception as e:
            st.error(T("bad_rows", e=e))
            return
        touched = res[res["updated_by_new_rows"]]
        st.session_state["last_new_rows"] = (rows, touched)
        for _, row in touched.iterrows():
            st.markdown(f"## {T('machine')} {int(row['machineID'])}: {status_label(row['status'])} — "
                        f"{T('risk_word')} {row['risk']*100:.1f}%")
            reasons = predictor().explain(row)
            st.markdown(f"**{T('likely_part')}:** {part(row['likely_component'], L())}  \n"
                        + T("model_vs_rule", m=f"{row['model_risk']*100:.1f}",
                            r=T("triggered") if row["rule_risk"] > 0 else T("ok")))
            for r in predictor().explain(row, lang=L()):
                st.markdown(f"- {r}")
            if row["status"] == "red" and auto:
                wo, alert = automate(row, reasons)
                st.success(T("wo_created", id=wo["id"], prio=wo["priority"], who=wo["assigned_to"],
                             trade=wo["trade"]))
                st.code(workorders.to_text(wo))
                if alert and alert.get("delivered"):
                    st.success("🔔 " + T("alert_sent"))
                elif alert:
                    st.warning("🔔 " + T("alert_logged", info=alert.get("skipped") or alert.get("info")))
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
                          annotation_text=T("new_rows"))
            fig.update_layout(height=320, margin=dict(l=10, r=10, t=30, b=10), title=T("new_chart"))
            st.plotly_chart(fig, use_container_width=True)


def page_ask():
    st.title(T("ask_title"))
    st.markdown(T("ask_intro"))
    examples = EXAMPLES[L()]
    ex_cols = st.columns(3)
    for i, ex in enumerate(examples):
        if ex_cols[i % 3].button(ex, key=f"ex{i}", use_container_width=True):
            st.session_state["question"] = ex

    c1, c2 = st.columns([3, 1])
    with c2:
        machine = st.number_input(T("machine_no"), min_value=0, max_value=999, value=0, step=1,
                                  help=T("machine_help"))
        reply_opts = [None, "english", "roman_urdu", "urdu"]
        reply_names = {None: T("answer_auto"), "english": "English", "roman_urdu": "Roman Urdu (Hinglish)",
                       "urdu": "اردو (Urdu)"}
        reply = st.selectbox(T("answer_lang"), reply_opts, format_func=lambda o: reply_names[o])
        audio = st.audio_input(T("speak"))
        if audio is not None and st.session_state.get("last_audio") != audio.getvalue()[:2000]:
            st.session_state["last_audio"] = audio.getvalue()[:2000]
            try:
                with st.spinner(T("transcribing")):
                    st.session_state["question"] = llm.transcribe(audio.getvalue(), "voice.wav")
            except Exception as e:
                st.error(T("voice_fail", e=e))
    with c1:
        q = st.text_area(T("your_problem"), key="question", height=110,
                         placeholder="e.g. motor bohat garam ho rahi hai aur awaaz aa rahi hai")
    if st.button(T("get_steps"), type="primary", disabled=not (q or "").strip()):
        from src.agent import ask
        manual_search()
        status = None
        if machine:
            live = live_predict()
            m = live[live.machineID == machine]
            if len(m):
                r = m.iloc[0]
                status = {"status": t(f"st_{r['status']}", "en"), "risk_24h": f"{r['risk']*100:.0f}%",
                          "likely_part": COMPONENT_INFO[r["likely_component"]]["name"],
                          "signals": "; ".join(predictor().explain(r)[:3])}
        with st.spinner(T("reading")):
            st.session_state["answer"] = ask(q, machine_id=int(machine) if machine else None, machine_status=status,
                                             reply_language=reply)
    a = st.session_state.get("answer")
    if a:
        show_answer(a)


def show_answer(a):
    rtl = a.language == "urdu"
    wrap = (lambda s: f"<div class='urdu'>{s}</div>") if rtl else (lambda s: s)
    lang_badge = {"english": "English", "urdu": "اردو", "roman_urdu": "Roman Urdu"}[a.language]
    st.caption(T("detected", l=lang_badge, e=a.english, p=a.provider))
    if a.offline:
        st.warning(T("offline"))
    st.markdown(wrap(f"<b>{a.answer}</b>") if rtl else f"**{a.answer}**", unsafe_allow_html=True)
    if a.safety:
        st.markdown(wrap(f"⚠️ {a.safety}"), unsafe_allow_html=True)
    steps_md = "".join(f"<div class='step'>{i}. {s}</div>" for i, s in enumerate(a.steps, 1))
    st.markdown(wrap(steps_md) if rtl else "\n".join(f"{i}. {s}" for i, s in enumerate(a.steps, 1)),
                unsafe_allow_html=True)
    if a.citations:
        st.info(T("manual_ref") + ": " + " · ".join(f"**{c['manual']}, {T('page')} {c['page']}**" for c in a.citations))
    if a.history_note or a.history_lines:
        with st.expander(T("hist_used"), expanded=bool(a.history_note)):
            if a.history_note:
                st.markdown(wrap(a.history_note), unsafe_allow_html=True)
            for line in a.history_lines:
                st.markdown(f"- {line}")
    with st.expander(T("excerpts")):
        for h in a.sources:
            st.markdown(f"**{h.manual} — {T('page')} {h.page}** (match {h.score:.2f})")
            st.text(h.text[:700])
    mid = a.machine_id or st.number_input(T("wo_machine"), 1, 999, 1, key="wo_mid")
    if st.button(T("wo_from_answer")):
        wo = workorders.create(
            machine_id=int(mid), problem=a.english, component=a.likely_component,
            status={"P1 - Critical": "red", "P2 - High": "yellow"}.get(a.priority, "green"),
            steps=a.steps, references=a.citations, source="technician", language=a.language,
        )
        st.success(T("wo_assigned", id=wo["id"], who=wo["assigned_to"], trade=wo["trade"]))
        st.code(workorders.to_text(wo))


def page_workorders():
    st.title(T("wo_title"))
    orders = workorders.load_all()
    if not orders:
        st.info(T("wo_none"))
        return
    df = pd.DataFrame(orders)
    c = df["status"].value_counts()
    a, b, d = st.columns(3)
    a.metric(T("wo_open"), int(c.get("Open", 0)))
    b.metric(T("wo_prog"), int(c.get("In progress", 0)))
    d.metric(T("wo_closed"), int(c.get("Closed", 0)))
    show = df[["id", "created_at", "machine_id", "part", "priority", "assigned_to", "status", "source"]]
    st.dataframe(show.iloc[::-1], hide_index=True, use_container_width=True)
    st.download_button(T("download"), df.drop(columns=["steps", "references", "reasons"]).to_csv(index=False),
                       "work_orders.csv", "text/csv")
    for wo in reversed(orders[-20:]):
        with st.expander(f"{wo['id']} · {T('machine')} {wo['machine_id']} · {wo['priority']} · {wo['status']}"):
            st.code(workorders.to_text(wo))
            opts = ["Open", "In progress", "Closed"]
            nice = {"Open": T("wo_open"), "In progress": T("wo_prog"), "Closed": T("wo_closed")}
            new = st.selectbox(T("status"), opts, index=opts.index(wo["status"]), key=f"st_{wo['id']}",
                               format_func=lambda o: nice[o])
            if new != wo["status"]:
                workorders.update_status(wo["id"], new)
                st.rerun()


def page_alerts():
    st.title(T("al_title"))
    for c in alerts.channels():
        st.markdown(f"{c['name']}: " + ("✅" if c["ready"] else "—"))
    if alerts.telegram_ready():
        st.markdown(T("al_chat_ok") if alerts.chat_id() else T("al_chat_no"))
    if not alerts.any_ready():
        st.markdown(T("al_bot_no"))
    elif st.button(T("al_test")):
        ok, info, _ = alerts.send_all("✅ Test from AI Maintenance Engineer: alerts are working.")
        (st.success if ok else st.error)(info)
    log = alerts.load_log()
    if log:
        df = pd.DataFrame(log)[["time", "machine_id", "risk", "channel", "delivered", "info"]].iloc[::-1]
        st.dataframe(df, hide_index=True, use_container_width=True)
        with st.expander(T("al_last")):
            st.text(log[-1]["text"])
    else:
        st.info(T("al_none"))


def page_accuracy():
    st.title(T("acc_title"))
    m = metrics()
    st.markdown(T("acc_intro", tr=m["train_period"], va=m["valid_period"], te=m["test_period"],
                  n=m["rows"]["test"], p=m["positives_test"]))
    full = m.get("full_system_at_red", m["binary_at_red"])
    a, b, c, d = st.columns(4)
    a.metric(T("precision"), f"{full['precision']*100:.1f}%", help=T("precision_help"))
    b.metric(T("recall"), f"{full['recall']*100:.1f}%", help=T("recall_help"))
    c.metric(T("f1"), f"{full['f1']:.3f}")
    d.metric(T("caught"), f"{m['failure_events_caught']}/{m['failure_events_test']}", help=T("caught_help"))
    st.success(T("acc_summary", h=m["avg_warning_hours"], roc=m["roc_auc"], pr=m["pr_auc"],
                 c=f"{m['component_accuracy_on_failures']*100:.1f}"))
    cm = full["confusion_matrix"]
    fig = px.imshow([[cm[0][0], cm[0][1]], [cm[1][0], cm[1][1]]], text_auto=True,
                    x=["Predicted OK", "Predicted 🔴"], y=["Actually OK", "Failure within 24h"],
                    color_continuous_scale="Oranges", title=T("cm_title"))
    fig.update_layout(height=380, coloraxis_showscale=False)
    l, r = st.columns(2)
    l.plotly_chart(fig, use_container_width=True)
    rows = []
    for name in ["comp1", "comp2", "comp3", "comp4"]:
        pc = m["per_class"][name]
        rows.append({"Part": f"{name} — {part(name, L())}", "Precision": round(pc["precision"], 3),
                     "Recall": round(pc["recall"], 3), "F1": round(pc["f1-score"], 3), "Cases": int(pc["support"])})
    r.markdown(T("per_comp"))
    r.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
    r.markdown(T("thresholds", y=m["thresholds"]["yellow"], r=m["thresholds"]["red"]))
    with st.expander(T("model_vs_full")):
        st.json({"ml_model_only": m["binary_at_red"], "full_system": full})


def page_about():
    st.title(T("about_title"))
    st.markdown(T("about_body"))
    st.code("""Sensor rows ─► features (24h trends, errors, part age) ─► XGBoost + safety limits ─► 🟢🟡🔴 dashboard
                                                                       └─► 🔴 ─► work order ─► WhatsApp alert
Technician text / voice ─► Whisper (Groq) ─► language detect ─► LLM: understand + translate
      ├─► manual search  (PDF ─► page chunks + troubleshooting tables ─► FAISS + keyword)
      ├─► repair history (maintenance + error + failure logs)
      └─► LLM answer in same language + page references ─► optional work order""", language="text")
    s = llm.spend_summary()
    st.caption(T("spend", b=s["gemini_budget_usd"], u=s.get("gemini_usd", 0), g=s.get("gemini_calls", 0),
                 q=s.get("groq_calls", 0)))


# ---------------------------------------------------------------- navigation
PAGES = {
    "nav_dashboard": page_dashboard,
    "nav_ask": page_ask,
    "nav_new": page_new_data,
    "nav_wo": page_workorders,
    "nav_alerts": page_alerts,
    "nav_acc": page_accuracy,
    "nav_about": page_about,
}
with st.sidebar:
    st.selectbox(T("lang_label"), list(LANGS), format_func=lambda k: LANGS[k], key="ui_lang")
    st.markdown(f"## 🛠️ {T('app_name')}")
    st.caption(T("app_sub"))
    # The new web interface (web/) is served at ui/ next to this page (relative link works locally and on Cloud).
    st.markdown('<a href="ui/" target="_blank" rel="noopener" style="display:block;text-align:center;'
                'background:#004D4D;color:#34DCC7;border-radius:99px;padding:10px 14px;font-weight:700;'
                'text-decoration:none;margin:4px 0 12px">✨ Open the new interface</a>', unsafe_allow_html=True)
    page = st.radio("nav", list(PAGES), format_func=T, label_visibility="collapsed")
    st.divider()
    st.caption(T("app_tag"))
if L() == "ur":
    st.markdown("<style>[data-testid='stMarkdownContainer'], h1, h2, h3, [data-testid='stCaptionContainer']"
                "{direction: rtl; text-align: right;}</style>", unsafe_allow_html=True)
PAGES[page]()
