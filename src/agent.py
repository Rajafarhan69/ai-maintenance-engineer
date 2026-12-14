"""The AI Maintenance Engineer: technician question -> repair steps with manual page references.

Flow (2 small LLM calls, ~0.2 US cents on Gemini Flash-Lite):
  1. understand: detect language, translate the problem into an English search query,
     pick out the machine number and the likely component.
  2. retrieve:   manual chunks (hybrid vector + keyword search) + repair history + live
     machine status.
  3. answer:     repair steps in the technician's own language, citing only retrieved pages.
If both LLM providers fail, an offline answer is built straight from the manual tables.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import llm
from .history import extract_machine_id, history_summary, search_history
from .language import LANG_NAMES, detect_language, glossary_translate
from .predictor import COMPONENT_INFO
from .rag import Hit, get_search

UNDERSTAND_SYSTEM = """You help a maintenance assistant in a Pakistani factory understand a technician's message.
The message may be English, Urdu script, or Roman Urdu (Urdu written in English letters), often mixed with English technical words.
Return ONLY JSON with keys:
  "english": faithful English translation of the problem,
  "search_query": short English query for searching motor/pump manuals' troubleshooting sections (symptoms, e.g. "motor overheats while running noisy operation"),
  "machine_id": integer machine number if mentioned else null,
  "component": one of "comp1","comp2","comp3","comp4" or null. comp1 = electrical supply / motor winding (voltage, overheating, breaker trips), comp2 = rotor & bearings (noise, speed drop, hot bearings), comp3 = pump seal / pressure system (pressure, flow, leaks), comp4 = coupling & alignment (vibration),
  "equipment": "motor" if the problem is about the electric motor (winding, motor bearings, insulation, motor overheating, breaker), "pump" if about the pump (pressure, flow, seal, impeller, cavitation, priming), else null,
  "is_maintenance_question": true/false"""

ANSWER_SYSTEM = """You are an experienced maintenance engineer helping a floor technician in a Pakistani factory.
Use ONLY the manual excerpts and machine records provided. Never invent page numbers.
Write for a technician on the shop floor: short, clear, numbered, practical steps, safety first.
Reply language: {lang_rule}
If the message is NOT about a machine, equipment or maintenance problem (a greeting, small talk, "how are you",
"I want to ask you something", a joke, an unrelated topic), set "is_maintenance" to false, make "answer" one or two
warm, friendly sentences in the reply language that reply to what they said and invite them to describe what the
machine is doing, and leave "steps", "quotes", "citations" empty and "safety" "".
Return ONLY JSON with keys:
  "is_maintenance": true if the message is about a machine or maintenance problem, else false,
  "answer": 1-2 sentence diagnosis in the reply language,
  "steps": list of 3-7 repair steps in the reply language (each step one short sentence; put the page reference at the end like "(ABB manual p.20)"),
  "quotes": list with one entry per step: the exact English sentence (at most 30 words) copied word for word from the manual excerpt that step is based on, or "" if the step does not come from a manual excerpt,
  "answer_found": true if the excerpts or records really answer the question, false if they do not (then say so briefly in "answer" and give no page references),
  "citations": list of {{"manual": "<manual title exactly as given>", "page": <int>}} for the excerpts you actually used ([] if answer_found is false),
  "history_note": one sentence in the reply language about this machine's past repairs if records are given, else "",
  "likely_component": "comp1".."comp4" or null,
  "priority": "P1 - Critical" | "P2 - High" | "P3 - Normal",
  "safety": one short safety warning in the reply language"""

LANG_RULES = {
    "english": "English.",
    "urdu": "Urdu in Urdu script (اردو). Keep technical words like motor, bearing, coupling in Urdu script or English as technicians say them.",
    "roman_urdu": "Roman Urdu (Urdu written in English letters, like 'motor ka load kam karein'). Do NOT use Urdu script. Keep technical words in English.",
}


@dataclass
class Answer:
    question: str
    language: str
    english: str
    answer: str
    steps: list[str]
    citations: list[dict]
    history_note: str = ""
    history_lines: list[str] = field(default_factory=list)
    likely_component: str | None = None
    priority: str = "P3 - Normal"
    safety: str = ""
    machine_id: int | None = None
    machine_status: dict | None = None
    sources: list[Hit] = field(default_factory=list)
    provider: str = ""
    cost_usd: float = 0.0
    offline: bool = False
    proofs: list = field(default_factory=list)   # per step: {"quote", "manual", "page"} or None
    small_talk: bool = False                     # a greeting, thanks or goodbye: no repair steps


# Greetings, thanks and goodbyes get a short friendly reply (no AI call, no manual search).
_GREET = {"hi", "hii", "hello", "hey", "salam", "salaam", "assalam", "assalamualaikum", "aoa", "asalam",
          "o", "alaikum", "walaikum", "wa", "good", "morning", "evening", "afternoon",
          "سلام", "السلام", "علیکم", "اسلام", "وعلیکم", "ہائی", "ہیلو", "ہائے", "ہیلو"}
_THANKS = {"thanks", "thank", "thx", "shukriya", "shukria", "jazakallah", "شکریہ", "مہربانی"}
_HOW = {"haal", "hal", "kaise", "kese", "kaisay", "kesy", "kaisi", "kaisa", "how", "حال", "کیسے", "کیسی", "کیسا"}
_BYE = {"bye", "goodbye", "allah", "hafiz", "khuda", "khudahafiz", "allahhafiz", "اللہ", "حافظ", "خدا"}
_FILLER = {"buddy", "bro", "ustad", "sir", "ji", "jee", "you", "u", "so", "much", "very", "ok", "okay",
           "there", "dear", "yaar", "bhai", "the", "ai", "engineer", "استاد", "جی", "بھائی", "آپ", "کا", "بہت",
           "kya", "kia", "hai", "hain", "ho", "are", "aap", "ap", "chal", "raha", "rahe", "doing", "کیا", "ہے", "ہیں", "ہو",
           "tumhara", "tumhare", "tum", "apka", "aapka", "aapke", "your", "is", "everything", "sab", "theek", "thik",
           "بڈی", "تمہارا", "تمہارے", "تم", "آپکا", "آپ", "یار", "سب", "ٹھیک"}
_CHAT_REPLY = {
    "how": {
        "english": "I'm doing well, thanks for asking! I check all the machines every hour. Tell me what a machine is doing, and add its number if you know it.",
        "roman_urdu": "Main theek hoon, shukriya! Main har ghante saari machines check karta hoon. Batayein machine kya kar rahi hai, aur machine number bhi likh dein.",
        "urdu": "میں ٹھیک ہوں، شکریہ! میں ہر گھنٹے ساری مشینیں چیک کرتا ہوں۔ بتائیں مشین کیا کر رہی ہے، اور مشین نمبر بھی لکھ دیں۔",
    },
    "greet": {
        "english": "Hello! I'm Ustad, your maintenance helper. Tell me what the machine is doing, for example \"motor is overheating\" or \"pump is making noise\", and add the machine number if you know it.",
        "roman_urdu": "Assalam-o-alaikum! Main Ustad hoon, aap ka maintenance helper. Batayein machine kya kar rahi hai, jaise \"motor garam ho rahi hai\" ya \"pump se awaaz aa rahi hai\", aur machine number bhi likh dein.",
        "urdu": "السلام علیکم! میں استاد ہوں، آپ کا مینٹیننس مددگار۔ بتائیں مشین کیا کر رہی ہے، جیسے \"موٹر گرم ہو رہی ہے\" یا \"پمپ سے آواز آ رہی ہے\"، اور مشین نمبر بھی لکھ دیں۔",
    },
    "thanks": {
        "english": "You're welcome! Ask me any time a machine starts acting up.",
        "roman_urdu": "Koi baat nahi! Jab bhi machine tang kare, pooch lein.",
        "urdu": "کوئی بات نہیں! جب بھی مشین تنگ کرے، پوچھ لیں۔",
    },
    "bye": {
        "english": "Allah Hafiz! Stay safe on the floor. I'll keep watching the machines.",
        "roman_urdu": "Allah Hafiz! Floor par mehfooz rahein. Main machines par nazar rakhunga.",
        "urdu": "اللہ حافظ! فلور پر محفوظ رہیں۔ میں مشینوں پر نظر رکھوں گا۔",
    },
}


def small_talk_reply(question: str, language: str) -> str | None:
    """A friendly reply when the whole message is only a greeting, thanks or goodbye; otherwise None."""
    words = re.findall(r"\w+", question.lower())
    if not words or len(words) > 6:
        return None
    kind = None
    for w in words:
        if w in _BYE:
            kind = "bye"
        elif w in _THANKS:
            kind = "thanks" if kind in (None, "greet", "how") else kind
        elif w in _HOW:
            kind = "how" if kind in (None, "greet") else kind
        elif w in _GREET:
            kind = kind or "greet"
        elif w not in _FILLER:
            return None          # any other word means it may be a real question
    if kind is None:
        return None
    return _CHAT_REPLY[kind].get(language, _CHAT_REPLY[kind]["english"])


MANUAL_OF = {"motor": "ABB Low Voltage Motors Manual", "pump": "Grundfos CR/CRI/CRN Pump Manual"}


def _equipment_guess(text: str) -> str | None:
    t = text.lower()
    pump = any(w in t for w in ("pump", "پمپ", "impeller", "seal", "cavitation", "priming"))
    motor = any(w in t for w in ("motor", "موٹر", "winding", "insulation", "breaker"))
    return "pump" if pump and not motor else "motor" if motor and not pump else None


def understand(question: str, language: str) -> tuple[dict, float, str]:
    if language == "english":
        base = {"english": question, "search_query": question,
                "machine_id": extract_machine_id(question), "component": None,
                "is_maintenance_question": True, "equipment": _equipment_guess(question)}
        return base, 0.0, ""   # English: no translation needed, so one AI call per question instead of two
    else:
        base = {"english": glossary_translate(question), "search_query": glossary_translate(question),
                "machine_id": extract_machine_id(question), "component": None,
                "is_maintenance_question": True, "equipment": _equipment_guess(question + " " + glossary_translate(question))}
    try:
        r = llm.generate(UNDERSTAND_SYSTEM, f"Technician message:\n{question}", json_mode=True, max_tokens=300)
        data = llm.parse_json(r.text)
        for k in base:
            if data.get(k) not in (None, ""):
                base[k] = data[k]
        if base["machine_id"] is not None:
            base["machine_id"] = int(base["machine_id"])
        return base, r.cost_usd, r.provider
    except Exception:
        return base, 0.0, ""


def _norm(t: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(t).lower()).strip()


def _proofs(quotes: list, steps: list[str], hits: list[Hit]) -> list:
    """Keep a quote only if it really appears in one of the manual pages shown to the AI."""
    out = []
    for i in range(len(steps)):
        q = str(quotes[i]).strip() if i < len(quotes) else ""
        nq = _norm(q)
        hit = next((h for h in hits if len(nq) >= 15 and nq in _norm(h.text)), None) if nq else None
        out.append({"quote": q.strip('"“” '), "manual": hit.manual, "page": hit.page} if hit else None)
    return out


def _format_sources(hits: list[Hit]) -> str:
    return "\n\n".join(f"[{h.manual} | page {h.page}]\n{h.text}" for h in hits)


def offline_answer(language: str, hits: list[Hit]) -> tuple[str, list[str], list[dict]]:
    """No LLM available: list the causes/fixes from the best troubleshooting table."""
    steps, cites = [], []
    for h in hits:
        pairs = re.findall(r"- Cause: (.+?) -> Fix: (.+)", h.text)
        for cause, fix in pairs[:5]:
            steps.append(f"{fix.strip()} — if cause: {cause.strip()} ({h.manual} p.{h.page})")
        if pairs:
            cites.append({"manual": h.manual, "page": h.page})
        if len(steps) >= 5:
            break
    if not steps and hits:
        steps = [f"See {hits[0].manual}, page {hits[0].page}: {hits[0].text[:300]}"]
        cites = [{"manual": hits[0].manual, "page": hits[0].page}]
    head = {"english": "AI service is busy, showing the manual's troubleshooting table directly:",
            "roman_urdu": "AI abhi busy hai, manual ki troubleshooting table yeh kehti hai:",
            "urdu": "اے آئی ابھی مصروف ہے، مینوئل کی ٹربل شوٹنگ ٹیبل یہ کہتی ہے:"}[language]
    return head, steps, cites


def ask(question: str, machine_id: int | None = None, machine_status: dict | None = None,
        history_before=None, reply_language: str | None = None) -> Answer:
    """reply_language: None = answer in the question's own language (default),
    or force "english" / "urdu" / "roman_urdu"."""
    asked_in = detect_language(question)
    chat_lang = reply_language if reply_language in LANG_RULES else asked_in
    chat = small_talk_reply(question, chat_lang)
    if chat:
        return Answer(question=question, language=chat_lang, english=question, answer=chat, steps=[],
                      citations=[], machine_id=machine_id, provider="small talk", small_talk=True)
    info, cost1, prov1 = understand(question, asked_in)
    language = reply_language if reply_language in LANG_RULES else asked_in
    mid = machine_id if machine_id is not None else info.get("machine_id")

    search = get_search()
    hits = search.search(info["search_query"], k=8)
    # Also search with the raw English translation; merge without duplicates.
    if info["english"] != info["search_query"]:
        for h in search.search(info["english"], k=3):
            if all((h.manual, h.page, h.text[:50]) != (x.manual, x.page, x.text[:50]) for x in hits):
                hits.append(h)
    # A motor question should be answered from the motor manual, a pump question from the pump manual.
    equip = info.get("equipment")
    if equip in MANUAL_OF:
        same = [h for h in hits if h.manual == MANUAL_OF[equip]]
        if len(same) >= 2:
            hits = same
    hits = sorted(hits, key=lambda h: -h.score)[:6]

    comp = info.get("component") if info.get("component") in COMPONENT_INFO else None
    hist_lines: list[str] = []
    if mid is not None:
        hist_lines = history_summary(int(mid), comp, history_before)
    else:
        hist_lines = search_history(question + " " + info["english"], history_before)

    context = [f"TECHNICIAN MESSAGE ({LANG_NAMES[asked_in]}): {question}",
               f"ENGLISH MEANING: {info['english']}"]
    if machine_status:
        context.append("LIVE MACHINE STATUS: " + "; ".join(f"{k}: {v}" for k, v in machine_status.items()))
    if hist_lines:
        context.append("MACHINE RECORDS:\n" + "\n".join(hist_lines))
    context.append("MANUAL EXCERPTS:\n" + _format_sources(hits))
    prompt = "\n\n".join(context)

    try:
        r = llm.generate(ANSWER_SYSTEM.format(lang_rule=LANG_RULES[language]), prompt,
                         json_mode=True, max_tokens=1400)
        data = llm.parse_json(r.text)
        if data.get("is_maintenance") is False:
            # Not about a machine: a friendly reply, no steps, no safety box, no pages, no work order.
            reply = str(data.get("answer") or "").strip() or _CHAT_REPLY["greet"].get(language, _CHAT_REPLY["greet"]["english"])
            return Answer(question=question, language=language, english=info["english"], answer=reply, steps=[],
                          citations=[], machine_id=mid, provider=r.provider or prov1,
                          cost_usd=cost1 + r.cost_usd, small_talk=True)
        valid = {(h.manual, h.page) for h in hits}
        found = data.get("answer_found", True) is not False and info.get("is_maintenance_question", True) is not False
        cites = [c for c in data.get("citations", []) if (c.get("manual"), int(c.get("page", -1))) in valid] if found else []
        if not cites and hits and found:
            cites = [{"manual": hits[0].manual, "page": hits[0].page}]
        if not found:
            hits = []   # nothing in the manuals answers this, so show no pages
        steps = [str(s) for s in data.get("steps", []) if str(s).strip()]
        proofs = _proofs(data.get("quotes") or [], steps, hits)
        return Answer(
            question=question, language=language, english=info["english"],
            answer=str(data.get("answer", "")), steps=steps, citations=cites,
            history_note=str(data.get("history_note", "") or ""), history_lines=hist_lines,
            likely_component=data.get("likely_component") or comp,
            priority=data.get("priority") or "P3 - Normal", safety=str(data.get("safety", "") or ""),
            machine_id=mid, machine_status=machine_status, sources=hits,
            provider=r.provider or prov1, cost_usd=cost1 + r.cost_usd, proofs=proofs,
        )
    except Exception:
        head, steps, cites = offline_answer(language, hits)
        return Answer(question=question, language=language, english=info["english"], answer=head,
                      steps=steps, citations=cites, history_lines=hist_lines, likely_component=comp,
                      machine_id=mid, machine_status=machine_status, sources=hits,
                      provider="offline (manual tables)", cost_usd=cost1, offline=True)
