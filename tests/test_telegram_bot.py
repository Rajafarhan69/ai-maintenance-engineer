"""Two-way Telegram: replies start, close and list work orders; urgent orders get one reminder."""
from datetime import datetime, timedelta

from src import alerts, telegram_bot, workorders


def _setup(tmp_path, monkeypatch):
    monkeypatch.setattr(workorders, "WO_FILE", tmp_path / "wo.json")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    a = workorders.create(15, "Vibration rising", component="comp4", risk=0.92, status="red",
                          steps=["Check alignment"], references=[], source="auto")
    b = workorders.create(30, "Pressure high", component="comp3", risk=0.5, status="yellow",
                          steps=["Check seal"], references=[], source="auto")
    return a, b


def test_start_done_and_list(tmp_path, monkeypatch):
    a, b = _setup(tmp_path, monkeypatch)
    n = int(a["id"][-3:])
    assert "In progress" in telegram_bot.handle(f"start {n}")
    assert workorders.load_all()[0]["status"] == "In progress"
    assert "Closed" in telegram_bot.handle(f"done {a['id']}")
    assert workorders.load_all()[0]["status"] == "Closed"
    assert "Closed" in telegram_bot.handle(f"{int(b['id'][-3:])} ho gaya")
    assert "No open work orders" in telegram_bot.handle("list")
    assert "could not find" in telegram_bot.handle("done 999")
    assert "machine 15" in telegram_bot.handle("machine 15")
    assert "commands" in telegram_bot.handle("/start")


def test_one_reminder_for_a_waiting_urgent_order(tmp_path, monkeypatch):
    a, _ = _setup(tmp_path, monkeypatch)
    old = (datetime.now() - timedelta(hours=3)).strftime("%Y-%m-%d %H:%M")
    workorders.mark(a["id"], created_at=old)
    sent = []
    monkeypatch.setattr(alerts, "send_telegram", lambda text: (sent.append(text), (True, "sent"))[1])
    telegram_bot._reminders()
    telegram_bot._reminders()
    assert len(sent) == 1 and a["id"] in sent[0]
    assert workorders.load_all()[0]["reminded_at"]
