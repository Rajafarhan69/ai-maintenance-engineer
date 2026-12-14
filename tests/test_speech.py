"""Answers read aloud: long text is split into short pieces and the audio pieces are joined."""
from src import speech


def test_pieces_are_short_and_keep_every_word():
    text = "موٹر کو بند کریں۔ " * 30 + "Check the coupling alignment carefully before you start the motor again."
    parts = speech._pieces(text)
    assert all(len(p) <= 190 for p in parts)
    assert " ".join(parts).split() == text.split()


def test_speak_joins_audio(monkeypatch):
    calls = []

    class R:
        status_code = 200
        headers = {"content-type": "audio/mpeg"}
        content = b"ID3"

    def fake_get(url, **kw):
        calls.append((url, kw["params"]["tl"]))
        return R()

    monkeypatch.setattr(speech.requests, "get", fake_get)
    speech.speak.cache_clear()
    audio = speech.speak("پہلا جملہ۔ " * 40, "urdu")
    assert audio == b"ID3" * len(calls) and len(calls) > 1
    assert all(tl == "ur" for _, tl in calls)
