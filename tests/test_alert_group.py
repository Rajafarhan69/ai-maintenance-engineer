"""The "Ustad Alerts" WhatsApp group: made once, joined by invite link or QR, alerts go to the group.

Green-API is faked here: no network, no real WhatsApp messages.
"""
import pytest
from starlette.testclient import TestClient

from src import alerts, store

SECRETS = {"GREENAPI_ID_INSTANCE": "1101", "GREENAPI_API_TOKEN": "tok", "WHATSAPP_PHONE": "+92 300 1234567"}
GID = "120363000000000001@g.us"


class Resp:
    def __init__(self, data, ok=True):
        self._data, self.ok, self.status_code = data, ok, 200 if ok else 500
        self.text = str(data)

    def json(self):
        return self._data


@pytest.fixture
def green(monkeypatch, tmp_path):
    """Fake secrets, storage in a temp folder, and a fake Green-API that records every call."""
    secrets = dict(SECRETS)
    calls = []
    monkeypatch.setattr(alerts, "secret", lambda k, d="": secrets.get(k, d))
    monkeypatch.setattr(store, "using_database", lambda: False)
    monkeypatch.setattr(store, "STATE_DIR", tmp_path, raising=False)
    saved = {}
    monkeypatch.setattr(alerts.store, "read", lambda name, default=None, path=None: saved.get(name, default))
    monkeypatch.setattr(alerts.store, "write", lambda name, value, path=None: saved.__setitem__(name, value))
    alerts._group_cache.update(at=0.0, data=None)

    def post(url, json=None, timeout=None):
        method = url.split("/")[-2]
        calls.append((method, json))
        if method == "CreateGroup":
            return Resp({"created": True, "chatId": GID, "groupInviteLink": "https://chat.whatsapp.com/abc"})
        if method == "GetGroupData":
            return Resp({"groupInviteLink": "https://chat.whatsapp.com/abc",
                         "participants": [{"id": "923001234567@c.us"}, {"id": "923331112222@c.us"}]})
        if method == "sendMessage":
            return Resp({"idMessage": "X1"})
        return Resp({}, ok=False)

    monkeypatch.setattr(alerts.requests, "post", post)
    return {"secrets": secrets, "calls": calls, "saved": saved}


def test_group_is_made_once_with_the_supervisor(green):
    gid, _ = alerts.create_group()
    assert gid == GID and green["saved"]["wa_group"]["id"] == GID
    method, body = green["calls"][0]
    assert method == "CreateGroup" and body["chatIds"] == ["923001234567@c.us"]
    alerts.create_group()                                   # second time: nothing new is made
    assert [m for m, _ in green["calls"]].count("CreateGroup") == 1


def test_page_info_has_link_and_count_but_no_numbers(green):
    assert alerts.group_info()["ready"] is False             # no group yet
    alerts.create_group()
    info = alerts.group_info()
    assert info["ready"] and info["members"] == 2
    assert info["invite_link"] == "https://chat.whatsapp.com/abc"
    assert "9230" not in str(info)                          # phone numbers never reach the page
    alerts.group_info()                                     # cached: Green-API asked only once
    assert [m for m, _ in green["calls"]].count("GetGroupData") == 1


def test_alerts_go_to_the_group(green):
    green["secrets"]["GREENAPI_GROUP_ID"] = GID
    ok, info = alerts.send_whatsapp("Machine 24 is red")
    assert ok and green["calls"][-1] == ("sendMessage", {"chatId": GID, "message": "Machine 24 is red"})


def test_without_a_group_the_supervisor_gets_it(green):
    ok, _ = alerts.send_whatsapp("Machine 24 is red")
    assert ok and green["calls"][-1][1]["chatId"] == "923001234567@c.us"


def test_strange_invite_links_are_not_shown(green):
    green["secrets"]["GREENAPI_GROUP_ID"] = GID
    green_post = alerts.requests.post
    alerts.requests.post = lambda url, json=None, timeout=None: Resp(
        {"groupInviteLink": "https://evil.example/join", "participants": []})
    try:
        assert alerts.group_info()["invite_link"] == ""
    finally:
        alerts.requests.post = green_post


def test_api_gives_qr_and_needs_the_admin_code(green, monkeypatch):
    from server import api

    monkeypatch.setattr(api, "secret", lambda k, d="": {"ALERTS_ADMIN_CODE": "1234"}.get(k, d))
    from starlette.applications import Starlette
    client = TestClient(Starlette(routes=api.routes))
    assert client.post("/ui/api/alerts/group/create", json={"code": "0000"}).status_code == 403
    assert client.post("/ui/api/alerts/group/create", json={"code": "1234"}).status_code == 200
    d = client.get("/ui/api/alerts/group").json()
    assert d["ready"] and d["members"] == 2 and d["qr_svg"].lstrip().startswith("<svg")
    assert d["group_id_to_save"] == GID                     # shown until it is put in the secrets
