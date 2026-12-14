"""Supervisor alerts when a machine turns red: WhatsApp (plus Telegram, and an in-app log).

WhatsApp is the main channel because Telegram does not work reliably in Pakistan without a VPN or
proxy, while almost every supervisor already has WhatsApp. An alert goes to each channel whose secrets
are set, and it is always saved in the app's alert log as well. Slack and email are planned next.
"""
from __future__ import annotations

import json
import re
import threading
from datetime import datetime, timedelta

import requests

from . import store
from .config import STATE_DIR, secret

ALERT_LOG = STATE_DIR / "alerts.json"
CHAT_FILE = STATE_DIR / "telegram_chat_id.txt"
COOLDOWN = timedelta(hours=6)  # don't spam the supervisor about the same machine
_lock = threading.Lock()


# ------------------------------------------------------------------ WhatsApp (Green-API, Twilio or CallMeBot)
def _greenapi_ready() -> bool:
    return bool(secret("GREENAPI_ID_INSTANCE") and secret("GREENAPI_API_TOKEN"))


def _twilio_ready() -> bool:
    return bool(secret("TWILIO_ACCOUNT_SID") and secret("TWILIO_AUTH_TOKEN"))


def whatsapp_ready() -> bool:
    return bool(secret("WHATSAPP_PHONE") and (_greenapi_ready() or _twilio_ready() or secret("WHATSAPP_APIKEY")))


def _send_greenapi(text: str) -> tuple[bool, str]:
    """WhatsApp via Green-API (https://green-api.com): a WhatsApp account linked by QR code sends the alert.

    Free developer plan, works from Pakistan. Use a spare number for the linked account and put the
    supervisor's own number in WHATSAPP_PHONE, so the alert arrives as a normal message that rings.
    """
    base = (secret("GREENAPI_URL", "https://api.green-api.com") or "https://api.green-api.com").rstrip("/")
    digits = re.sub(r"\D", "", secret("WHATSAPP_PHONE"))
    try:
        r = requests.post(f"{base}/waInstance{secret('GREENAPI_ID_INSTANCE')}/sendMessage/"
                          f"{secret('GREENAPI_API_TOKEN')}", timeout=20,
                          json={"chatId": f"{digits}@c.us", "message": text})
        if r.ok and "idMessage" in r.text:
            return True, "sent"
        return False, (re.sub(r"\s+", " ", r.text).strip()[:160] or f"HTTP {r.status_code}")
    except Exception as e:
        return False, f"WhatsApp unreachable: {str(e)[:120]}"


def _send_twilio(text: str) -> tuple[bool, str]:
    """WhatsApp via Twilio (the free sandbox works for a demo; a WhatsApp Business sender in production)."""
    sid = secret("TWILIO_ACCOUNT_SID")
    to = secret("WHATSAPP_PHONE").replace(" ", "")
    frm = secret("TWILIO_WHATSAPP_FROM", "whatsapp:+14155238886") or "whatsapp:+14155238886"
    try:
        r = requests.post(f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json", timeout=20,
                          auth=(sid, secret("TWILIO_AUTH_TOKEN")),
                          data={"From": frm if frm.startswith("whatsapp:") else f"whatsapp:{frm}",
                                "To": f"whatsapp:{to}", "Body": text[:1500]})
        if r.ok:
            return True, "sent"
        try:
            return False, str(r.json().get("message", r.text))[:160]
        except Exception:
            return False, r.text[:160]
    except Exception as e:
        return False, f"WhatsApp unreachable: {str(e)[:120]}"


# ------------------------------------------------------------------ WhatsApp group "Ustad Alerts"
# Green-API's free plan talks to only 3 chats a month, and a group counts as one. So alerts go to ONE
# group, and people JOIN it themselves through its invite link or QR code (the "Get alerts" page).
# Nobody is ever added by typing a number, so no stranger can be pulled into the group.
GROUP_NAME = "Ustad Alerts · AI Maintenance Engineer"
_group_cache: dict = {"at": 0.0, "data": None}
GROUP_CACHE_S = 60


def _greenapi(method: str, payload: dict) -> dict:
    """Call a Green-API method. Raises RuntimeError with a short reason on failure."""
    base = (secret("GREENAPI_URL", "https://api.green-api.com") or "https://api.green-api.com").rstrip("/")
    r = requests.post(f"{base}/waInstance{secret('GREENAPI_ID_INSTANCE')}/{method}/"
                      f"{secret('GREENAPI_API_TOKEN')}", json=payload, timeout=20)
    if not r.ok:
        raise RuntimeError(re.sub(r"\s+", " ", r.text).strip()[:160] or f"HTTP {r.status_code}")
    try:
        return r.json() or {}
    except ValueError:
        raise RuntimeError("Green-API gave an answer that is not JSON")


def group_id() -> str:
    """The alert group's id: the GREENAPI_GROUP_ID secret, else the one saved when the group was made."""
    return secret("GREENAPI_GROUP_ID") or store.read("wa_group", {}).get("id", "")


def create_group() -> tuple[str, str]:
    """Make the alert group once (with the supervisor in it). Returns (group id, message)."""
    if group_id():
        return group_id(), "The alert group already exists"
    if not (_greenapi_ready() and secret("WHATSAPP_PHONE")):
        raise RuntimeError("Add WHATSAPP_PHONE and the Green-API keys to the app secrets first")
    digits = re.sub(r"\D", "", secret("WHATSAPP_PHONE"))
    data = _greenapi("CreateGroup", {"groupName": GROUP_NAME, "chatIds": [f"{digits}@c.us"]})
    gid = data.get("chatId", "")
    if not data.get("created") or not gid.endswith("@g.us"):
        raise RuntimeError("WhatsApp did not create the group")
    store.write("wa_group", {"id": gid, "created": datetime.now().strftime("%Y-%m-%d %H:%M")})
    _group_cache.update(at=0.0, data=None)
    return gid, "Group created"


def group_info() -> dict:
    """What the "Get alerts" page shows: is it set up, the invite link, how many people joined.

    Phone numbers never leave this function. GetGroupData is cached for a minute to stay well inside
    Green-API's limits when many people open the page."""
    import time

    base = {"ready": False, "whatsapp_ready": _greenapi_ready() and bool(secret("WHATSAPP_PHONE")),
            "group_saved_in_secrets": bool(secret("GREENAPI_GROUP_ID")), "invite_link": "", "members": 0}
    gid = group_id()
    if not gid or not _greenapi_ready():
        return base
    if _group_cache["data"] is None or time.time() - _group_cache["at"] > GROUP_CACHE_S:
        try:
            d = _greenapi("GetGroupData", {"groupId": gid})
            link = d.get("groupInviteLink", "") or ""
            _group_cache.update(at=time.time(), data={
                "invite_link": link if link.startswith("https://chat.whatsapp.com/") else "",
                "members": len(d.get("participants") or [])})
        except Exception as e:
            return {**base, "error": str(e)[:160]}
    return {**base, **_group_cache["data"], "ready": True}


def send_whatsapp(text: str) -> tuple[bool, str]:
    """WhatsApp: to the "Ustad Alerts" group if there is one (Green-API), else to the supervisor:
    Green-API, else Twilio, else free CallMeBot (whichever keys are set)."""
    if _greenapi_ready() and group_id():
        try:
            data = _greenapi("sendMessage", {"chatId": group_id(), "message": text})
            return ("idMessage" in data), "sent to the alert group" if "idMessage" in data else str(data)[:160]
        except Exception as e:
            return False, f"WhatsApp group: {str(e)[:140]}"
    if not whatsapp_ready():
        return False, "WHATSAPP_PHONE and a WhatsApp key (Green-API, Twilio or CallMeBot) not set"
    if _greenapi_ready():
        return _send_greenapi(text)
    if _twilio_ready():
        return _send_twilio(text)
    try:
        r = requests.get("https://api.callmebot.com/whatsapp.php", timeout=20,
                         params={"phone": secret("WHATSAPP_PHONE"), "text": text,
                                 "apikey": secret("WHATSAPP_APIKEY")})
        body = re.sub(r"<[^>]+>", " ", r.text)
        body = re.sub(r"\s+", " ", body).strip()
        low = body.lower()
        ok = r.ok and ("queued" in low or "sent" in low) and "error" not in low and "invalid" not in low
        return ok, "sent" if ok else (body[:160] or f"HTTP {r.status_code}")
    except Exception as e:
        return False, f"WhatsApp unreachable: {str(e)[:120]}"


# ------------------------------------------------------------------ Telegram
def _api(method: str) -> str:
    return f"https://api.telegram.org/bot{secret('TELEGRAM_BOT_TOKEN')}/{method}"


def chat_id() -> str:
    """Configured chat id, or discover it from the latest message sent to the bot."""
    cid = secret("TELEGRAM_CHAT_ID") or str(store.read("telegram_chat", "", CHAT_FILE.with_suffix(".json")) or "") \
        or (CHAT_FILE.read_text().strip() if CHAT_FILE.exists() else "")
    if cid or not secret("TELEGRAM_BOT_TOKEN"):
        return cid
    try:
        upd = requests.get(_api("getUpdates"), timeout=10).json().get("result", [])
        for u in reversed(upd):
            msg = u.get("message") or u.get("my_chat_member") or {}
            chat = msg.get("chat")
            if chat:
                cid = str(chat["id"])
                store.write("telegram_chat", cid, CHAT_FILE.with_suffix(".json"))
                return cid
    except Exception:
        pass
    return ""


def remember_chat(cid: str) -> None:
    store.write("telegram_chat", str(cid), CHAT_FILE.with_suffix(".json"))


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


# ------------------------------------------------------------------ all channels
CHANNELS = [  # (name, is it set up?, send function) in order of preference
    ("WhatsApp", whatsapp_ready, send_whatsapp),
    ("Telegram", telegram_ready, send_telegram),
]


def channels() -> list[dict]:
    """Every channel and whether its secrets are set, for the Alerts page."""
    return [{"name": n, "ready": bool(ready())} for n, ready, _ in CHANNELS]


def any_ready() -> bool:
    return any(ready() for _, ready, _ in CHANNELS)


def send_all(text: str, telegram_extra: str = "") -> tuple[bool, str, list[str]]:
    """Send to every channel that is set up. Returns (delivered anywhere, summary, channel names).

    telegram_extra is added only on Telegram: it is the one channel the app reads replies from
    (src/telegram_bot.py), so "reply start 5" would mislead a supervisor on WhatsApp.
    """
    used, parts, ok_any = [], [], False
    for name, ready, send in CHANNELS:
        if not ready():
            continue
        ok, info = send(text + telegram_extra if name == "Telegram" else text)
        used.append(name)
        ok_any = ok_any or ok
        parts.append(f"{name}: {info}")
    if not used:
        return False, "No alert channel set up (add WHATSAPP_PHONE and your Green-API keys)", []
    return ok_any, " · ".join(parts), used


def load_log() -> list[dict]:
    data = store.read("alerts", [], ALERT_LOG)
    return data if isinstance(data, list) else []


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
        reply = ""
        if work_order:
            n = int(work_order["id"][-3:])
            reply = f"\n\nReply 'start {n}' when work begins and 'done {n}' when it is fixed."
        text = "\n".join(lines)
        ok, info, used = send_all(text, telegram_extra=reply)
        entry = {"time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "machine_id": int(machine_id),
                 "risk": round(float(risk), 3), "channel": ", ".join(used) or "app only",
                 "delivered": ok, "info": info, "text": text}
        log = load_log()
        log.append(entry)
        store.write("alerts", log, ALERT_LOG)
        return entry
