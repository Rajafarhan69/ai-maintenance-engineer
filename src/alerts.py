"""Supervisor alerts via Telegram when a machine turns red (with an in-app log as backup)."""
from __future__ import annotations

import json
import threading
from datetime import datetime, timedelta

import requests

from .config import STATE_DIR, secret

ALERT_LOG = STATE_DIR / "alerts.json"
CHAT_FILE = STATE_DIR / "telegram_chat_id.txt"
COOLDOWN = timedelta(hours=6)  # don't spam the supervisor about the same machine
_lock = threading.Lock()


def _api(method: str) -> str:
    return f"https://api.telegram.org/bot{secret('TELEGRAM_BOT_TOKEN')}/{method}"


def chat_id() -> str:
    """Configured chat id, or discover it from the latest message sent to the bot."""
    cid = secret("TELEGRAM_CHAT_ID") or (CHAT_FILE.read_text().strip() if CHAT_FILE.exists() else "")
    if cid or not secret("TELEGRAM_BOT_TOKEN"):
        return cid
    try:
        upd = requests.get(_api("getUpdates"), timeout=10).json().get("result", [])
        for u in reversed(upd):
            msg = u.get("message") or u.get("my_chat_member") or {}
            chat = msg.get("chat")
            if chat:
                cid = str(chat["id"])
                CHAT_FILE.write_text(cid)
                return cid
    except Exception:
        pass
    return ""


def telegram_ready() -> bool:
    return bool(secret("TELEGRAM_BOT_TOKEN"))


def send_telegram(text: str) -> tuple[bool, str]:
    if not telegram_ready():
        return False, "TELEGRAM_BOT_TOKEN not set"
    cid = chat_id()
    if not cid:
        return False, "No chat id yet: open the bot in Telegram and press Start"
    try:
        r = requests.post(_api("sendMessage"), timeout=15,
                          data={"chat_id": cid, "text": text, "disable_web_page_preview": True})
        ok = r.ok and r.json().get("ok", False)
        return ok, "sent" if ok else r.text[:200]
    except Exception as e:
        return False, f"Telegram unreachable: {str(e)[:120]}"


def load_log() -> list[dict]:
    if ALERT_LOG.exists():
        try:
            return json.loads(ALERT_LOG.read_text(encoding="utf-8"))
        except Exception:
            return []
    return []


def recently_alerted(machine_id: int) -> bool:
    now = datetime.now()
    for a in reversed(load_log()):
        if a["machine_id"] == machine_id and a.get("delivered") is not None:
            t = datetime.strptime(a["time"], "%Y-%m-%d %H:%M:%S")
            if now - t < COOLDOWN:
                return True
    return False


def alert_red_machine(machine_id: int, risk: float, component: str, part: str, reasons: list[str],
                      work_order: dict | None = None, force: bool = False) -> dict:
    """Send the supervisor a red alert for one machine (once per cooldown window)."""
    with _lock:
        if not force and recently_alerted(machine_id):
            return {"machine_id": machine_id, "skipped": "already alerted in the last 6 hours"}
        lines = [
            "🔴 MACHINE ALERT",
            f"Machine {machine_id} is at HIGH risk of failure ({risk*100:.0f}%) in the next 24 hours.",
            f"Likely part: {part} ({component})",
            "Why:",
        ] + [f"• {r}" for r in reasons[:3]]
        if work_order:
            lines += ["", f"Work order {work_order['id']} created ({work_order['priority']}), "
                          f"assigned to {work_order['assigned_to']}."]
            lines += [f"{i}. {s}" for i, s in enumerate(work_order["steps"][:4], 1)]
        text = "\n".join(lines)
        ok, info = send_telegram(text)
        entry = {"time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "machine_id": int(machine_id),
                 "risk": round(float(risk), 3), "channel": "telegram", "delivered": ok, "info": info,
                 "text": text}
        log = load_log()
        log.append(entry)
        ALERT_LOG.write_text(json.dumps(log, indent=2, ensure_ascii=False), encoding="utf-8")
        return entry
