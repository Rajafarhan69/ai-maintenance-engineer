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

    def neural_down(*a, **k):
        raise RuntimeError("offline")

    monkeypatch.setattr(speech.requests, "get", fake_get)
    monkeypatch.setattr(speech, "_neural", neural_down)      # the neural voice is down: Google takes over
    speech.speak.cache_clear()
    audio = speech.speak("پہلا جملہ۔ " * 40, "urdu")
    assert audio == b"ID3" * len(calls) and len(calls) > 1
    assert all(tl == "ur" for _, tl in calls)


def test_urdu_uses_the_neural_voice_first(monkeypatch):
    used = []
    monkeypatch.setattr(speech, "_neural", lambda text, *a, **k: used.append(text) or b"NEURAL")
    monkeypatch.setattr(speech.requests, "get", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no Google")))
    speech.speak.cache_clear()
    assert speech.speak("موٹر بند کریں۔", "urdu") == b"NEURAL" and used == ["موٹر بند کریں۔"]


def test_roman_urdu_is_written_in_urdu_script_then_read_by_the_urdu_voice(monkeypatch):
    voices = []
    monkeypatch.setattr(speech, "to_urdu_script", lambda t: "موٹر بند کریں۔")
    monkeypatch.setattr(speech, "_neural", lambda text, voice=speech.URDU_NEURAL_VOICE, **k: voices.append((text, voice)) or b"UR")
    speech.speak.cache_clear()
    assert speech.speak("Motor band karein.", "roman_urdu") == b"UR"
    assert voices == [("موٹر بند کریں۔", speech.URDU_NEURAL_VOICE)]


def test_roman_urdu_falls_back_to_a_neural_then_google_voice(monkeypatch):
    def no_script(t):
        raise RuntimeError("AI down")
    monkeypatch.setattr(speech, "to_urdu_script", no_script)
    monkeypatch.setattr(speech, "_neural", lambda text, voice=speech.URDU_NEURAL_VOICE, **k: b"IN" if voice == speech.ROMAN_BACKUP_VOICE else b"")
    speech.speak.cache_clear()
    assert speech.speak("Motor band karein.", "roman_urdu") == b"IN"

    def all_down(*a, **k):
        raise RuntimeError("down")
    monkeypatch.setattr(speech, "_neural", all_down)

    class R:
        status_code = 200
        headers = {"content-type": "audio/mpeg"}
        content = b"G"
    monkeypatch.setattr(speech.requests, "get", lambda url, **kw: R())
    speech.speak.cache_clear()
    assert speech.speak("Motor band karein.", "roman_urdu") == b"G"


def test_english_keeps_the_google_voice(monkeypatch):
    monkeypatch.setattr(speech, "_neural", lambda *a, **k: (_ for _ in ()).throw(AssertionError("not for English")))

    class R:
        status_code = 200
        headers = {"content-type": "audio/mpeg"}
        content = b"G"
    monkeypatch.setattr(speech.requests, "get", lambda url, **kw: R())
    speech.speak.cache_clear()
    assert speech.speak("Switch off the motor.", "english") == b"G"


def test_hindi_letters_become_roman_urdu():
    from src.language import devanagari_to_roman, has_devanagari
    out = devanagari_to_roman("यार मेरी मशीन बहुत गरम हो रही है, क्या चेक करूँ?")
    assert out.startswith("yaar meri mashin bahut garam ho rahi hai")
    assert "kya" in out and not has_devanagari(out)
    assert devanagari_to_roman("motor garam hai") == "motor garam hai"          # Roman stays as it is
    assert devanagari_to_roman("موٹر گرم ہے") == "موٹر گرم ہے"                  # Urdu script stays as it is


def test_voice_follows_app_language(monkeypatch):
    import sys
    import types

    from src import llm
    seen = {}

    class FakeGroq:
        def __init__(self, **kw):
            self.audio = types.SimpleNamespace(transcriptions=types.SimpleNamespace(create=self.create))

        def create(self, **kw):
            seen.update(kw)
            return types.SimpleNamespace(text="यार मोटर गरम है")

    monkeypatch.setitem(sys.modules, "groq", types.SimpleNamespace(Groq=FakeGroq))
    monkeypatch.setattr(llm, "secret", lambda k: "x")
    assert llm.transcribe(b"a", "v.webm", "ru") == "yaar motar garam hai"
    assert "language" not in seen and seen["prompt"].startswith("Yaar")
    llm.transcribe(b"a", "v.webm", "ur")
    assert seen["language"] == "ur"
