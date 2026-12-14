"""Two-way Telegram: the supervisor's chat can start, close and list work orders, and gets a reminder
when an urgent order has waited too long.

It long-polls Telegram's getUpdates in one background thread, so it works on any host (no public webhook).
Only the supervisor's chat (the first chat that pressed Start, or TELEGRAM_CHAT_ID) may change orders.

Messages it understands (Roman Urdu words work too):
  start WO-20261214-005   or   start 5       -> In progress
  done WO-20261214-005    or   done 5        -> Closed   (also: close, ho gaya, khatam)
  list                                       -> open work orders
  machine 15                                 -> that machine's work orders
  help                                       -> this list
"""
from __future__ import annotations

import re
import threading
import time
from datetime import datetime, timedelta

import requests

from . import alerts, workorders

REMIND_AFTER = timedelta(hours=2)        # an urgent order still "Open" this long gets one reminder
REMIND_WINDOW = timedelta(hours=24)      # older orders are left alone (no reminder flood after a restart)
_started = False
_lock = threading.Lock()

HELP = ("🤖 Maintenance bot commands\n"
        "• start 5 – work on order …-005 has begun\n"
        "• done 5 – order …-005 is fixed and closed\n"
        "• list – open work orders\n"
        "• machine 15 – orders for machine 15\n"
        "You can also write the full id, e.g. done WO-20261214-005")

_START_WORDS = ("start", "shuru", "begin", "/start_wo")
_DONE_WORDS = ("done", "close", "closed", "fixed", "ho gaya", "hogaya", "khatam", "theek", "/done")


def _find(ref: str, orders: list[dict]) -> dict | None:
    """An order by full id (WO-20261214-005) or by its last number (5 or 005); newest match wins."""
    ref = ref.strip().upper()
    for o in reversed(orders):
        if o["id"].upper() == ref:
            return o
    if ref.isdigit():
        for o in reversed(orders):
            if o["id"].endswith(f"-{int(ref):03d}"):
                return o
    return None


def _line(o: dict) -> str:
    return f"{o['id']} · machine {o['machine_id']} · {o.get('part') or '-'} · {o['priority'].split(' ')[0]} · {o['status']} · {o['assigned_to']}"


def handle(text: str) -> str:
    """The bot's reply to one message from the supervisor (also used by the tests)."""
    t = " ".join(text.strip().lower().split())
    orders = workorders.load_all()
    if t in ("/start", "help", "/help", "madad", "?"):
        return HELP
    if t in ("list", "/list", "orders", "open"):
        open_ = [o for o in orders if o["status"] != "Closed"]
        if not open_:
            return "✅ No open work orders. All machines are being looked after."
        return f"📋 {len(open_)} open work order(s):\n" + "\n".join("• " + _line(o) for o in open_[-10:])
    m = re.match(r"^/?machine\s+(\d+)$", t)
    if m:
        mine = [o for o in orders if o["machine_id"] == int(m.group(1))]
        if not mine:
            return f"No work orders for machine {m.group(1)}."
        return "\n".join("• " + _line(o) for o in mine[-5:])
    for words, status, emoji in ((_DONE_WORDS, "Closed", "✅"), (_START_WORDS, "In progress", "🔧")):
        for w in words:
            if t.startswith(w + " ") or t.endswith(" " + w):
                ref = t[len(w):].strip() if t.startswith(w + " ") else t[: -len(w)].strip()
                ref = ref.replace("wo ", "").replace("order ", "").strip()
                o = _find(ref, orders)
                if not o:
                    return f"I could not find work order '{ref}'. Send 'list' to see open orders."
                workorders.update_status(o["id"], status)
                return f"{emoji} {o['id']} (machine {o['machine_id']}, {o.get('part') or '-'}) is now {status}."
    return "I did not understand that. " + HELP


def _reminders() -> None:
    now = datetime.now()
    for o in workorders.load_all():
        if o["status"] != "Open" or o.get("reminded_at") or not str(o.get("priority", "")).startswith(("P1", "P2")):
            continue
        try:
            made = datetime.strptime(o["created_at"], "%Y-%m-%d %H:%M")
        except Exception:
            continue
        if REMIND_AFTER <= now - made <= REMIND_WINDOW:
            ok, _ = alerts.send_telegram(f"⏰ Reminder: {o['id']} for machine {o['machine_id']} ({o.get('part') or '-'}, "
                                         f"{o['priority']}) has not been started after 2 hours.\n"
                                         f"Assigned to {o['assigned_to']}. Reply 'start {int(o['id'][-3:])}' when work begins.")
            if ok:
                workorders.mark(o["id"], reminded_at=now.strftime("%Y-%m-%d %H:%M"))


def _loop() -> None:
    offset, last_remind = None, 0.0
    while True:
        try:
            if not alerts.telegram_ready():
                time.sleep(60)
                continue
            boss = alerts.chat_id()
            r = requests.get(alerts._api("getUpdates"), timeout=40,
                             params={"timeout": 25, **({"offset": offset} if offset else {})}).json()
            for u in r.get("result", []):
                offset = u["update_id"] + 1
                msg = u.get("message") or {}
                chat, text = str((msg.get("chat") or {}).get("id", "")), msg.get("text") or ""
                if not chat or not text:
                    continue
                if not boss:   # the first chat to write becomes the supervisor's chat
                    alerts.remember_chat(chat)
                    boss = chat
                reply = handle(text) if chat == boss else "Sorry, only the maintenance supervisor's chat can use this bot."
                requests.post(alerts._api("sendMessage"), timeout=15, data={"chat_id": chat, "text": reply})
            if time.time() - last_remind > 300:
                last_remind = time.time()
                _reminders()
        except Exception:
            time.sleep(15)


def start() -> None:
    """Start the bot thread once per process."""
    global _started
    with _lock:
        if _started:
            return
        _started = True
    threading.Thread(target=_loop, name="telegram-bot", daemon=True).start()
