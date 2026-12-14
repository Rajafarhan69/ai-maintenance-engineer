"""Greetings, thanks and goodbyes get a short friendly reply, never repair steps or an AI call."""
import pytest

from src import agent


@pytest.mark.parametrize("msg,kind", [
    ("Hi Buddy", "greet"), ("hi bro", "greet"), ("Assalam o alaikum", "greet"), ("AOA ustad", "greet"),
    ("السلام علیکم", "greet"), ("thanks", "thanks"), ("thank you so much", "thanks"), ("shukriya bhai", "thanks"),
    ("bye", "bye"), ("Allah Hafiz", "bye"), ("ok bye", "bye"),
    ("KYA HAAL HAI", "how"), ("kaise ho bhai", "how"), ("how are you", "how"), ("aoa kya haal hai", "how"),
    ("آپ کیسے ہیں", "how"), ("ہائی بڈی کیا حال ہے تمہارا", "how"), ("hi buddy kya haal hai tumhara", "how"),
    ("ہیلو استاد", "greet"),
])
def test_small_talk_is_recognised(msg, kind):
    assert agent.small_talk_reply(msg, "english") == agent._CHAT_REPLY[kind]["english"]


@pytest.mark.parametrize("msg", [
    "hi, motor is overheating", "hello pump makes noise", "motor garam ho rahi hai", "bye the way vibration is high",
    "machine 17", "", "ok", "how to fix the pump", "motor ka kya haal hai", "kya hai",
])
def test_real_questions_are_not_small_talk(msg):
    assert agent.small_talk_reply(msg, "english") is None


def test_chat_that_is_not_about_a_machine_gets_a_friendly_reply(monkeypatch):
    import json

    class FakeSearch:
        def search(self, q, k=8):
            return []

    reply = {"is_maintenance": False, "answer": "Ji zaroor, poochiye! Machine kya kar rahi hai?",
             "steps": ["Check the bearings (Grundfos p.31)"], "safety": "Wear PPE", "citations": []}
    monkeypatch.setattr(agent, "get_search", lambda: FakeSearch())
    monkeypatch.setattr(agent, "search_history", lambda *a, **k: [])
    monkeypatch.setattr(agent.llm, "generate", lambda *a, **k: agent.llm.LLMResult(json.dumps(reply), "fake", 0.0))
    a = agent.ask("ap se, mainne ek chiz tumase poochhani hai", reply_language="roman_urdu")
    assert a.small_talk and a.answer == reply["answer"]
    assert a.steps == [] and a.citations == [] and a.safety == "" and a.sources == []


def test_small_talk_reply_needs_no_ai(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("no AI call for small talk")
    monkeypatch.setattr(agent, "understand", boom)
    monkeypatch.setattr(agent.llm, "generate", boom)
    a = agent.ask("hi bro", machine_id=22)
    assert a.small_talk and a.steps == [] and a.citations == [] and not a.safety
    assert a.machine_id == 22
    ur = agent.ask("thanks", reply_language="urdu")
    assert ur.answer == agent._CHAT_REPLY["thanks"]["urdu"]
