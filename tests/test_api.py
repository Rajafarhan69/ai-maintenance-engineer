"""Tests for the JSON API behind the web front end (server/api.py).

Work orders and alerts go to temporary files, phone alerts are switched off and the AI answer is faked,
so these tests never touch the demo data, the network or the paid AI services.
"""
import pytest
from starlette.applications import Starlette
from starlette.testclient import TestClient

from server import api


@pytest.fixture()
def client(tmp_path, monkeypatch):
    from src import alerts, workorders
    monkeypatch.setattr(workorders, "WO_FILE", tmp_path / "wo.json")
    monkeypatch.setattr(alerts, "ALERT_LOG", tmp_path / "alerts.json")
    for name in ("whatsapp_ready", "telegram_ready"):
        monkeypatch.setattr(alerts, name, lambda: False)
    monkeypatch.setattr(alerts, "CHANNELS", [(n, lambda: False, s) for n, _, s in alerts.CHANNELS])
    return TestClient(Starlette(routes=api.routes))


def test_site_and_static_files(client):
    r = client.get("/", follow_redirects=False)
    assert r.status_code in (302, 307) and r.headers["location"] == "ui/"
    assert client.get("/ui", follow_redirects=False).headers["location"] == "ui/"
    r = client.get("/ui/")
    assert r.status_code == 200 and 'src="web/app.js"' in r.text
    for f in ("app.js", "app.css", "i18n.js", "brand.js"):
        r = client.get(f"/ui/web/{f}")
        assert r.status_code == 200 and r.headers["cache-control"] == "no-cache"
    assert client.get("/ui/api/health").json() == {"ok": True}


def test_attach_to_running_streamlit_server(monkeypatch):
    """On Streamlit Cloud the web app is added to Streamlit's own running server."""
    from starlette.responses import PlainTextResponse
    from starlette.routing import Route
    monkeypatch.setattr(api, "_attached", False)
    monkeypatch.setattr(api, "warm_up", lambda: None)
    st_server = Starlette(routes=[Route("/_stcore/health", lambda r: PlainTextResponse("ok")),
                                  Route("/{path:path}", lambda r: PlainTextResponse("streamlit page"))])
    c = TestClient(st_server)
    assert c.get("/ui/api/health").text == "streamlit page"
    assert api.attach_to_streamlit() is True
    assert c.get("/ui/api/health").json() == {"ok": True}
    assert c.get("/ui/").status_code == 200 and c.get("/").text == "streamlit page"
    assert c.get("/_stcore/health").text == "ok"


def test_fleet_demo_hour(client):
    d = client.get("/ui/api/fleet").json()
    assert len(d["machines"]) == 100
    assert sum(d["counts"].values()) == 100 and d["counts"]["red"] >= 1
    red = [m for m in d["machines"] if m["status"] == "red"]
    assert all(m["part"] and 0 <= m["risk"] <= 1 for m in red)
    # time outside the test period is clamped, never an error
    assert client.get("/ui/api/fleet?ts=1990-01-01").json()["time"] == d["start"]


@pytest.mark.parametrize("lang", ["en", "ru", "ur"])
def test_machine_page_in_each_language(client, lang):
    d = client.get(f"/ui/api/machine/15?lang={lang}").json()
    assert d["status"] == "red" and d["component"] == "comp4"
    assert d["reasons"] and len(d["sensors"]) == 4 and d["assign"]["name"]
    assert all(s["series"] for s in d["sensors"])
    if lang == "ur":
        assert any("؀" <= ch <= "ۿ" for ch in d["part"])


def test_unknown_machine(client):
    assert client.get("/ui/api/machine/999").status_code == 404
    assert client.get("/ui/api/machine/abc").status_code == 400


def test_predict_red_makes_one_work_order(client):
    rows = [{"machineID": 24, "volt": 170, "rotate": 450, "pressure": 100, "vibration": v} for v in (58, 63, 68, 72)]
    d = client.post("/ui/api/predict", json={"rows": rows, "auto": True}).json()["results"][0]
    assert d["status"] == "red" and d["sensor"] == "vibration" and d["new"] == [58, 63, 68, 72]
    assert d["work_order"]["assigned_to"] and d["alert"] is not None
    orders = client.get("/ui/api/workorders").json()["orders"]
    assert len(orders) == 1
    # same open problem again: no duplicate order
    client.post("/ui/api/predict", json={"rows": rows, "auto": True})
    assert len(client.get("/ui/api/workorders").json()["orders"]) == 1


def test_predict_bad_rows(client):
    r = client.post("/ui/api/predict", json={"rows": [{"foo": 1}]})
    assert r.status_code == 400 and "Missing" in r.json()["error"]
    assert client.post("/ui/api/predict", json={"rows": []}).status_code == 400


def test_automate_and_status_changes(client):
    res = client.post("/ui/api/automate", json={}).json()["results"]
    red = client.get("/ui/api/fleet").json()["counts"]["red"]
    assert len(res) == red
    wid = res[0]["work_order"]["id"]
    assert client.patch(f"/ui/api/workorders/{wid}", json={"status": "Closed"}).status_code == 200
    assert client.patch(f"/ui/api/workorders/{wid}", json={"status": "Nope"}).status_code == 400
    o = next(o for o in client.get("/ui/api/workorders").json()["orders"] if o["id"] == wid)
    assert o["status"] == "Closed"
    assert client.get("/ui/api/alerts").json()["log"]


def test_ask_uses_agent_and_work_order_from_answer(client, monkeypatch):
    from src import agent
    from src.rag import Hit

    def fake_ask(q, machine_id=None, machine_status=None, reply_language=None):
        return agent.Answer(question=q, language="roman_urdu", english="Motor is hot", answer="Motor garam hai",
                            steps=["Bijli band karein"], citations=[{"manual": "ABB Low Voltage Motors Manual", "page": 8}],
                            likely_component="comp1", priority="P2 - High", machine_id=machine_id,
                            sources=[Hit(text="page text", manual="ABB Low Voltage Motors Manual", page=8, score=0.9)])
    monkeypatch.setattr(agent, "ask", fake_ask)
    a = client.post("/ui/api/ask", json={"question": "motor garam hai", "machine_id": "15"}).json()
    assert a["machine_id"] == 15 and a["citations"][0]["page"] == 8 and a["sources"][0]["text"]
    assert client.post("/ui/api/ask", json={"question": "  "}).status_code == 400
    wo = client.post("/ui/api/workorders", json={"machine_id": 15, "problem": a["english"], "component": "comp1",
                                              "priority": a["priority"], "steps": a["steps"]}).json()
    assert wo["source"] == "technician" and wo["trade"] == "Electrical"
    assert client.post("/ui/api/workorders", json={"problem": "x"}).status_code == 400


def test_accuracy_meta_and_manuals(client):
    acc = client.get("/ui/api/accuracy").json()
    assert acc["recall"] > 0.9 and acc["caught"] <= acc["events"] and len(acc["per_component"]) == 4
    meta = client.get("/ui/api/meta?lang=ru").json()
    assert meta["examples"] and set(meta["parts"]) == {"comp1", "comp2", "comp3", "comp4"}
    r = client.get("/ui/manuals/abb_lv_motor_manual.pdf")
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf"
    assert client.get("/ui/manuals/..%2Fapp.py").status_code in (400, 404)
    assert client.get("/ui/manuals/nothing.pdf").status_code == 404
