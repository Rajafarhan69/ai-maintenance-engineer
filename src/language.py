"""Language detection for English / Urdu (script) / Roman Urdu, plus an offline glossary.

The LLM does the real translation; the glossary keeps manual search working even if
both LLM providers are down or rate-limited.
"""
from __future__ import annotations

import re

URDU_CHARS = re.compile(r"[؀-ۿݐ-ݿﭐ-﷿ﹰ-﻿]")

# Common Roman Urdu words used on a factory floor.
ROMAN_URDU_MARKERS = {
    "hai", "hain", "ho", "raha", "rahi", "rahe", "nahi", "nahin", "bohat", "bahut", "boht",
    "kya", "kyun", "kaise", "kaisay", "kar", "karna", "karein", "karo", "mein", "main", "se",
    "ka", "ki", "ke", "ko", "aur", "awaaz", "awaz", "garam", "garm", "thanda", "chal", "chalti",
    "chalta", "band", "aa", "gaya", "gayi", "gai", "hilti", "hil", "zyada", "ziada", "kam",
    "masla", "mushkil", "theek", "thik", "kharab", "jal", "dhuan", "pani", "tez", "ahista",
    "bata", "batao", "batain", "chahiye", "lagta", "lag", "rehti", "rehta", "wala", "wali",
    "abhi", "phir", "dobara", "kab", "kaun", "konsi", "kis", "hota", "hoti", "kyunke",
}

# Roman Urdu / Urdu word -> English technical word (used for offline search fallback).
GLOSSARY = {
    "garam": "overheating hot", "garm": "overheating hot", "gram": "hot", "گرم": "overheating hot",
    "awaaz": "noise noisy", "awaz": "noise noisy", "شور": "noise", "آواز": "noise",
    "hil": "vibration", "hilti": "vibration vibrates", "hilta": "vibration", "kaanp": "vibration",
    "thartharahat": "vibration", "کانپ": "vibration", "ہل": "vibration", "وائبریشن": "vibration",
    "band": "stops does not run", "chalti": "run", "chalta": "run", "chal": "run start",
    "start": "start", "nahi": "not", "nahin": "not", "نہیں": "not", "بند": "stops",
    "pani": "water flow", "پانی": "water flow", "kam": "low", "کم": "low",
    "zyada": "high excessive", "ziada": "high excessive", "زیادہ": "high excessive",
    "dabao": "pressure", "pressure": "pressure", "دباؤ": "pressure", "پریشر": "pressure",
    "bijli": "power supply electric", "بجلی": "power supply electric", "current": "current",
    "breaker": "circuit breaker trips", "trip": "trips", "fuse": "fuse",
    "tel": "oil lubricant", "grease": "grease", "گریس": "grease", "تیل": "oil",
    "bearing": "bearing", "بیئرنگ": "bearing", "motor": "motor", "موٹر": "motor",
    "pump": "pump", "پمپ": "pump", "leak": "leak", "tapak": "leak", "رس": "leak",
    "dhuan": "smoke burning", "jal": "burning", "جل": "burning", "دھواں": "smoke",
    "speed": "speed", "raftar": "speed", "رفتار": "speed", "ahista": "slow", "آہستہ": "slow",
    "kharab": "fault defective", "خراب": "fault defective", "toot": "broken", "ٹوٹ": "broken",
    "seal": "seal", "سیل": "seal", "coupling": "coupling", "alignment": "alignment",
}


def detect_language(text: str) -> str:
    """Return 'urdu' (Urdu script), 'roman_urdu' or 'english'."""
    if not text.strip():
        return "english"
    if len(URDU_CHARS.findall(text)) >= max(3, 0.3 * len(re.sub(r"\s", "", text))):
        return "urdu"
    words = re.findall(r"[a-zA-Z']+", text.lower())
    if not words:
        return "english"
    hits = sum(w in ROMAN_URDU_MARKERS for w in words)
    if hits >= 2 and hits / len(words) >= 0.2:
        return "roman_urdu"
    return "english"


def glossary_translate(text: str) -> str:
    """Rough offline English keywords for a Urdu/Roman Urdu problem description."""
    tokens = re.findall(r"[\w؀-ۿ]+", text.lower())
    out = [GLOSSARY[t] for t in tokens if t in GLOSSARY]
    # Keep English technical words the technician mixed in (very common in Pakistan).
    out += [t for t in tokens if t.isascii() and t not in ROMAN_URDU_MARKERS and t not in GLOSSARY
            and len(t) > 3]
    return " ".join(out) or text


LANG_NAMES = {"english": "English", "urdu": "Urdu (Urdu script)", "roman_urdu": "Roman Urdu"}
