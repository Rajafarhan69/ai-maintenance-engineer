"""JSON API for the web front end (web/). Thin layer over the same src/ code the Streamlit app uses.

All routes are mounted by app.py through st.App, so the whole product still runs with
`streamlit run app.py` (and on Streamlit Community Cloud). Paths are relative to the site root.
"""
from __future__ import annotations

import json
import math
import threading
from functools import lru_cache
from pathlib import Path

import pandas as pd
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, RedirectResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from src import alerts, llm, workorders
from src.config import MANUALS_DIR, MODELS_DIR, PROCESSED_DIR, SENSORS, secret
from src.i18n import EXAMPLES, part, t
from src.predictor import (
    COMPONENT_INFO, SENSOR_UNITS, get_predictor, live_predict, recent_telemetry, snapshot, test_features,
)

ROOT = Path(__file__).resolve().parents[1]
WEB_DIR = ROOT / "web"
DEMO_TIME = pd.Timestamp("2015-12-30 21:00")
LANGS = ("en", "ru", "ur")
_lock = threading.Lock()


# ------------------------------------------------------------------ helpers
def _lang(request: Request) -> str:
    lang = request.query_params.get("lang", "en")
    return lang if lang in LANGS else "en"


def _num(x, nd: int = 3):
    """JSON-safe float (NaN/inf -> None)."""
    try:
        f = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(f) or math.isinf(f) else round(f, nd)


def _ok(data, status: int = 200) -> JSONResponse:
    return JSONResponse(data, status_code=status)


def _err(msg: str, status: int = 400) -> JSONResponse:
    return JSONResponse({"error": msg}, status_code=status)


@lru_cache(maxsize=1)
def _timeline() -> tuple[str, str]:
    times = test_features()["datetime"]
    return str(times.min()), str(times.max())


@lru_cache(maxsize=64)
def _fleet(ts: str) -> pd.DataFrame:
    return snapshot(pd.Timestamp(ts))


def _parse_ts(raw: str | None) -> pd.Timestamp:
    if not raw:
        return DEMO_TIME
    ts = pd.Timestamp(raw).floor("h")
    lo, hi = (pd.Timestamp(x) for x in _timeline())
    return min(max(ts, lo), hi)


def _row(ts: pd.Timestamp, machine_id: int) -> pd.Series | None:
    df = _fleet(str(ts))
    m = df[df["machineID"] == machine_id]
    return None if m.empty else m.iloc[0]


def _machine_brief(r: pd.Series, lang: str) -> dict:
    comp = r["likely_component"]
    return {"id": int(r["machineID"]), "status": r["status"], "risk": _num(r["risk"]),
            "component": comp, "part": part(comp, lang)}


def _automate(row: pd.Series, lang: str, send_alert: bool = True, force: bool = False) -> tuple[dict, dict | None]:
    """Red machine -> work order (+ supervisor alert). Same rules as the Streamlit app.
    force: a check a person pressed always alerts (the 6-hour repeat limit is for automatic checks)."""
    p = get_predictor()
    reasons = p.explain(row)
    comp = row["likely_component"]
    wo = workorders.create(
        machine_id=int(row["machineID"]),
        problem=f"Predicted {COMPONENT_INFO[comp]['name'].lower()} failure within 24h (risk {row['risk']*100:.0f}%)",
        component=comp, risk=float(row["risk"]), status=row["status"], reasons=reasons, source="auto",
    )
    alert = None
    if send_alert:
        alert = alerts.alert_red_machine(int(row["machineID"]), float(row["risk"]), comp,
                                         COMPONENT_INFO[comp]["name"], reasons, wo, force=force)
    return wo, alert


def _alert_info(alert: dict | None) -> dict | None:
    if not alert:
        return None
    return {"delivered": bool(alert.get("delivered")), "info": alert.get("skipped") or alert.get("info")}


# ------------------------------------------------------------------ routes
async def health(request: Request):
    return _ok({"ok": True})


async def fleet(request: Request):
    lang = _lang(request)
    ts = _parse_ts(request.query_params.get("ts"))
    df = await run_in_threadpool(_fleet, str(ts))
    counts = df["status"].value_counts()
    lo, hi = _timeline()
    machines = [_machine_brief(r, lang) for _, r in df.sort_values("machineID").iterrows()]
    return _ok({
        "time": str(ts), "start": lo, "end": hi, "demo": str(DEMO_TIME),
        "counts": {s: int(counts.get(s, 0)) for s in ("green", "yellow", "red")},
        "machines": machines,
        "workorders_open": sum(1 for o in workorders.load_all() if o["status"] != "Closed"),
    })


def _machine_payload(mid: int, ts: pd.Timestamp, lang: str) -> dict | None:
    row = _row(ts, mid)
    if row is None:
        return None
    from src.history import history_summary, machine_history
    p = get_predictor()
    comp = row["likely_component"]
    tf = test_features()
    hist = tf[(tf.machineID == mid) & (tf.datetime <= ts) & (tf.datetime > ts - pd.Timedelta(days=7))]
    sensors = []
    for s in SENSORS:
        now, norm = _num(row[f"{s}_24h"], 1), _num(row[f"{s}_7d"], 1)
        chg = (now - norm) / norm if now is not None and norm else 0.0
        sensors.append({"key": s, "unit": SENSOR_UNITS[s], "now": now, "normal": norm, "change": _num(chg, 3),
                        "series": [_num(v, 1) for v in hist[s].tolist()]})
    h = machine_history(mid, before=ts, limit=8)
    events = ([{"date": f["date"], "kind": "failure", "component": f["component"], "part": part(f["component"], lang)}
               for f in h["failures"]]
              + [{"date": r["date"], "kind": "replacement", "component": r["component"],
                  "part": part(r["component"], lang)} for r in h["replacements"]]
              + [{"date": e["date"][:10], "kind": "error", "error": e["error"]} for e in h["recent_errors"]])
    events = sorted(events, key=lambda e: e["date"])[-6:]
    tech = workorders.assign_technician(comp, workorders.load_all())
    prio = workorders.priority_for(float(row["risk"]), row["status"])
    return {
        **_machine_brief(row, lang), "time": str(ts), "model": h["model"], "age_years": _num(h["age_years"], 0),
        "total_failures": h["total_failures"], "model_risk": _num(row["model_risk"]),
        "rule_triggered": bool(row["rule_risk"] > 0),
        "reasons": p.explain(row, lang=lang), "sensors": sensors, "events": events,
        "summary": history_summary(mid, comp, ts),
        "assign": {"name": tech["name"], "trade": tech["trade"], "priority": prio,
                   "sla": workorders.PRIORITY_SLA[prio]},
        "label": row.get("label"),
    }


async def machine(request: Request):
    lang = _lang(request)
    try:
        mid = int(request.path_params["mid"])
    except ValueError:
        return _err("bad machine number")
    ts = _parse_ts(request.query_params.get("ts"))
    data = await run_in_threadpool(_machine_payload, mid, ts, lang)
    return _ok(data) if data else _err(f"machine {mid} not found", 404)


async def automate(request: Request):
    """Create work orders (and alerts) for every red machine at a time, or for one machine."""
    body = await request.json()
    lang = body.get("lang", "en")
    ts = _parse_ts(body.get("ts"))
    only = body.get("machine_id")
    send_alert = bool(body.get("alert", True))

    def work():
        df = _fleet(str(ts))
        rows = df[df["machineID"] == int(only)] if only else df[df["status"] == "red"]
        out = []
        for _, row in rows.iterrows():
            wo, alert = _automate(row, lang, send_alert=send_alert)
            out.append({"work_order": wo, "alert": _alert_info(alert)})
        return out
    with _lock:
        results = await run_in_threadpool(work)
    return _ok({"results": results})


async def predict(request: Request):
    body = await request.json()
    lang = body.get("lang", "en")
    auto = bool(body.get("auto", True))
    try:
        rows = pd.DataFrame(body.get("rows") or [])
        if rows.empty:
            return _err("No rows")
        res = await run_in_threadpool(live_predict, rows)
    except Exception as e:  # bad numbers or missing columns: explain to the user
        return _err(str(e))
    p = get_predictor()
    limits = p.meta.get("limits", {})
    hist = recent_telemetry()
    out = []
    for _, row in res[res["updated_by_new_rows"]].iterrows():
        mid = int(row["machineID"])
        comp = row["likely_component"]
        sensor = COMPONENT_INFO[comp]["sensor"]
        h = hist[hist.machineID == mid].tail(72)
        new = rows.copy()
        new.columns = [str(c).strip() for c in new.columns]
        item = {**_machine_brief(row, lang), "model_risk": _num(row["model_risk"]),
                "rule_triggered": bool(row["rule_risk"] > 0), "reasons": p.explain(row, lang=lang),
                "sensor": sensor, "unit": SENSOR_UNITS[sensor], "limit": limits.get(sensor),
                "history": [_num(v, 1) for v in h[sensor].tolist()] if len(h) else [],
                "work_order": None, "alert": None,
                "unknown_machine": mid not in set(hist["machineID"].unique())}
        try:
            from src.predictor import clean_new_rows
            nr = clean_new_rows(rows)
            item["new"] = [_num(v, 1) for v in nr[nr.machineID == mid][sensor].tolist()]
        except Exception:
            item["new"] = []
        if row["status"] == "red" and auto:
            with _lock:
                wo, alert = await run_in_threadpool(_automate, row, lang, True, True)
            item["work_order"], item["alert"] = wo, _alert_info(alert)
        out.append(item)
    return _ok({"results": out})


def _answer_json(a) -> dict:
    return {
        "question": a.question, "language": a.language, "english": a.english, "answer": a.answer,
        "steps": a.steps, "citations": a.citations, "safety": a.safety, "history_note": a.history_note,
        "history_lines": a.history_lines, "likely_component": a.likely_component, "priority": a.priority,
        "machine_id": a.machine_id, "provider": a.provider, "offline": a.offline, "proofs": a.proofs,
        "small_talk": getattr(a, "small_talk", False),
        "sources": [{"manual": h.manual, "page": h.page, "text": h.text[:600], "score": _num(h.score)} for h in a.sources],
    }


async def ask_route(request: Request):
    body = await request.json()
    q = (body.get("question") or "").strip()
    if not q:
        return _err("Empty question")
    machine_id = body.get("machine_id")
    machine_id = int(machine_id) if str(machine_id or "").isdigit() and int(machine_id) > 0 else None
    reply = body.get("reply_language")
    reply = reply if reply in ("english", "roman_urdu", "urdu") else None

    def work():
        from src.agent import ask
        status = None
        if machine_id:
            live = live_predict()
            m = live[live.machineID == machine_id]
            if len(m):
                r = m.iloc[0]
                status = {"status": t(f"st_{r['status']}", "en"), "risk_24h": f"{r['risk']*100:.0f}%",
                          "likely_part": COMPONENT_INFO[r["likely_component"]]["name"],
                          "signals": "; ".join(get_predictor().explain(r)[:3])}
        return ask(q, machine_id=machine_id, machine_status=status, reply_language=reply)
    a = await run_in_threadpool(work)
    return _ok(_answer_json(a))


async def transcribe(request: Request):
    audio = await request.body()
    if not audio:
        return _err("No audio")
    name = request.query_params.get("name", "voice.webm")
    try:
        text = await run_in_threadpool(llm.transcribe, audio, name, _lang(request))
    except Exception as e:
        return _err(f"Voice not understood: {e}", 502)
    return _ok({"text": text})


async def speak(request: Request):
    """The answer read aloud (MP3), in an Urdu voice for Urdu."""
    b = await request.json()
    text = str(b.get("text") or "").strip()
    if not text:
        return _err("Nothing to read")
    try:
        from src.speech import speak as tts
        audio = await run_in_threadpool(tts, text, str(b.get("language") or "english"))
    except Exception as e:
        return _err(f"Could not make the audio: {e}", 502)
    return Response(audio, media_type="audio/mpeg", headers={"Cache-Control": "no-store"})


async def list_workorders(request: Request):
    return _ok({"orders": list(reversed(workorders.load_all()))})


async def create_workorder(request: Request):
    """Work order from an AI answer (technician source)."""
    b = await request.json()
    try:
        mid = int(b.get("machine_id"))
    except (TypeError, ValueError):
        return _err("Machine number needed")
    with _lock:
        wo = await run_in_threadpool(lambda: workorders.create(
            machine_id=mid, problem=b.get("problem") or "Reported by technician",
            component=b.get("component"),
            status={"P1 - Critical": "red", "P2 - High": "yellow"}.get(b.get("priority"), "green"),
            steps=b.get("steps") or None, references=b.get("references") or None,
            source="technician", language=b.get("language") or "english"))
    return _ok(wo)


async def update_workorder(request: Request):
    b = await request.json()
    status = b.get("status")
    if status not in ("Open", "In progress", "Closed"):
        return _err("Bad status")
    with _lock:
        workorders.update_status(request.path_params["wid"], status)
    return _ok({"id": request.path_params["wid"], "status": status})


async def alerts_info(request: Request):
    tg = alerts.telegram_ready()
    return _ok({"ready": alerts.any_ready(), "channels": alerts.channels(), "telegram_ready": tg,
                "chat_ready": bool(alerts.chat_id()) if tg else False,
                "log": list(reversed(alerts.load_log()))[:50]})


async def alerts_test(request: Request):
    ok, info, _ = await run_in_threadpool(alerts.send_all,
                                          "✅ Test from AI Maintenance Engineer: alerts are working.")
    return _ok({"delivered": ok, "info": info})


def _qr_svg(text: str) -> str:
    """QR code (SVG) for the group's invite link, so a judge can scan it with their phone camera."""
    import io

    import segno

    buf = io.BytesIO()
    segno.make(text, error="m").save(buf, kind="svg", scale=5, border=2, dark="#004D4D", light="#FFFFFF",
                                      xmldecl=False, svgns=True)
    return buf.getvalue().decode("utf-8")


async def alerts_group(request: Request):
    """The "Get alerts" page: is the WhatsApp alert group set up, its invite link and QR, member count."""
    info = await run_in_threadpool(alerts.group_info)
    if info.get("invite_link"):
        info["qr_svg"] = _qr_svg(info["invite_link"])
    info["group_id_to_save"] = "" if info["group_saved_in_secrets"] else alerts.group_id()
    return _ok(info)


async def alerts_group_create(request: Request):
    """Make the alert group once. If ALERTS_ADMIN_CODE is set, the code is needed."""
    b = await request.json() if await request.body() else {}
    code = secret("ALERTS_ADMIN_CODE")
    if code and str(b.get("code", "")) != code:
        return _err("Wrong admin code", 403)
    try:
        gid, msg = await run_in_threadpool(alerts.create_group)
    except Exception as e:
        return _err(str(e)[:160], 502)
    return _ok({"message": msg})


async def accuracy(request: Request):
    lang = _lang(request)
    m = json.loads((PROCESSED_DIR / "metrics.json").read_text())
    full = m.get("full_system_at_red", m["binary_at_red"])
    per = [{"component": c, "part": part(c, lang), "precision": _num(m["per_class"][c]["precision"]),
            "recall": _num(m["per_class"][c]["recall"]), "f1": _num(m["per_class"][c]["f1-score"]),
            "cases": int(m["per_class"][c]["support"])} for c in ("comp1", "comp2", "comp3", "comp4")]
    return _ok({
        "precision": _num(full["precision"]), "recall": _num(full["recall"]), "f1": _num(full["f1"]),
        "confusion": full["confusion_matrix"], "caught": m["failure_events_caught"],
        "events": m["failure_events_test"], "warning_hours": _num(m["avg_warning_hours"], 1),
        "roc_auc": _num(m["roc_auc"]), "pr_auc": _num(m["pr_auc"]),
        "component_accuracy": _num(m["component_accuracy_on_failures"]),
        "thresholds": m["thresholds"], "train": m["train_period"], "valid": m["valid_period"],
        "test": m["test_period"], "rows_test": m["rows"]["test"], "per_component": per,
        "model_only": {k: _num(m["binary_at_red"][k]) for k in ("precision", "recall", "f1")},
    })


async def meta(request: Request):
    lang = _lang(request)
    s = llm.spend_summary()
    return _ok({"examples": EXAMPLES[lang], "parts": {c: part(c, lang) for c in COMPONENT_INFO},
                "spend": {"budget": s["gemini_budget_usd"], "gemini_usd": _num(s.get("gemini_usd", 0), 4),
                          "gemini_calls": s.get("gemini_calls", 0), "groq_calls": s.get("groq_calls", 0)},
                "eta": _eta()})


def _eta() -> dict | None:
    """Measured on the test period: hours left before real failures, and how often a red was real."""
    f = MODELS_DIR / "eta.json"
    return json.loads(f.read_text()) if f.exists() else None


async def manual_pdf(request: Request):
    name = request.path_params["name"]
    path = (MANUALS_DIR / name).resolve()
    if path.parent != MANUALS_DIR.resolve() or path.suffix != ".pdf" or not path.exists():
        return _err("not found", 404)
    return FileResponse(path, media_type="application/pdf")


async def index(request: Request):
    return FileResponse(WEB_DIR / "index.html", headers={"Cache-Control": "no-cache"})


class _FreshStatic(StaticFiles):
    """Static files that browsers re-check on every load (cheap 304s), so a redeploy shows at once."""

    def file_response(self, *args, **kwargs):
        resp = super().file_response(*args, **kwargs)
        resp.headers["Cache-Control"] = "no-cache"
        return resp


def warm_up() -> None:
    """Load the model and score the demo hour in the background so the first visit is quick,
    and start the two-way Telegram bot (it waits quietly until a bot token is set)."""
    try:
        from src import telegram_bot
        telegram_bot.start()
    except Exception:
        pass
    try:
        _fleet(str(DEMO_TIME))
    except Exception:
        pass
    try:   # load the manual search and open the AI connection, so the first question is quick too
        from src.rag import get_search
        get_search().search("motor overheating")   # the first search loads the language model
        llm.warm_up()
    except Exception:
        pass


site_routes = [
    Route("/", index),
    Route("/api/health", health),
    Route("/api/fleet", fleet),
    Route("/api/machine/{mid}", machine),
    Route("/api/automate", automate, methods=["POST"]),
    Route("/api/predict", predict, methods=["POST"]),
    Route("/api/ask", ask_route, methods=["POST"]),
    Route("/api/transcribe", transcribe, methods=["POST"]),
    Route("/api/speak", speak, methods=["POST"]),
    Route("/api/workorders", list_workorders, methods=["GET"]),
    Route("/api/workorders", create_workorder, methods=["POST"]),
    Route("/api/workorders/{wid}", update_workorder, methods=["PATCH", "POST"]),
    Route("/api/alerts", alerts_info),
    Route("/api/alerts/test", alerts_test, methods=["POST"]),
    Route("/api/alerts/group", alerts_group),
    Route("/api/alerts/group/create", alerts_group_create, methods=["POST"]),
    Route("/api/accuracy", accuracy),
    Route("/api/meta", meta),
    Route("/manuals/{name}", manual_pdf),
    Mount("/web", app=_FreshStatic(directory=str(WEB_DIR)), name="web"),
]

# The whole web app lives under /ui/ (all its links are relative), so it can sit next to the classic
# Streamlit page on any host: http://localhost:8501/ui/ or https://<app>.streamlit.app/~/+/ui/
UI_PREFIX = "/ui"


async def _to_ui(request: Request):
    # Relative redirects stay correct behind proxies that add a path prefix (Streamlit Cloud's /~/+/).
    return RedirectResponse("ui/")


routes = [Route("/", _to_ui), Route(UI_PREFIX, _to_ui), Mount(UI_PREFIX, routes=site_routes)]

_attached = False


def attach_to_streamlit() -> bool:
    """Add the web app to an already running plain Streamlit server (how Streamlit Cloud runs apps).

    Streamlit's server is a Starlette app; its router reads its route list on every request, so the
    web app's routes can be put in front once per process. Returns True when attached. Any problem
    leaves Streamlit untouched, so the classic interface always keeps working.
    """
    global _attached
    if _attached:
        return True
    try:
        import gc

        from starlette.applications import Starlette
        for obj in gc.get_objects():
            if isinstance(obj, Starlette) and any("_stcore" in str(getattr(r, "path", "")) for r in obj.router.routes):
                if not any(getattr(r, "path", None) == UI_PREFIX for r in obj.router.routes):
                    obj.router.routes[0:0] = [Route(UI_PREFIX, _to_ui), Mount(UI_PREFIX, routes=site_routes)]
                _attached = True
                threading.Thread(target=warm_up, daemon=True).start()
                return True
    except Exception:
        return False
    return False
