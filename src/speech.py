"""Read an answer aloud: Urdu in an Urdu voice, Roman Urdu and English in a Pakistani/Indian-accent voice.

Uses Google Translate's free text-to-speech (no key). It takes about 200 characters per request, so long
answers are split at sentence or word boundaries and the MP3 pieces are joined (MP3 frames join cleanly).
"""
from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache

import requests

# (host, voice language) per reply language; the .co.in host gives a South-Asian English accent,
# which reads Roman Urdu far more naturally than a US voice.
VOICE = {"urdu": ("translate.google.com", "ur"),
         "roman_urdu": ("translate.google.co.in", "en"),
         "english": ("translate.google.co.in", "en")}
MAX_CHARS = 1500


def _pieces(text: str, size: int = 190) -> list[str]:
    out, cur = [], ""
    for part in re.split(r"(?<=[.!?۔؟\n])\s+", text.strip()):
        while len(part) > size:                      # a very long sentence: cut at the last space
            cut = part.rfind(" ", 0, size) if " " in part[:size] else size
            out.append(part[:cut].strip())
            part = part[cut:].strip()
        if len(cur) + len(part) + 1 > size and cur:
            out.append(cur.strip())
            cur = ""
        cur += " " + part
    if cur.strip():
        out.append(cur.strip())
    return [p for p in out if p]


@lru_cache(maxsize=64)
def speak(text: str, language: str = "english") -> bytes:
    """MP3 audio of text. Raises RuntimeError if the speech service cannot be reached."""
    host, tl = VOICE.get(language, VOICE["english"])

    def one(p: str) -> bytes:
        r = requests.get(f"https://{host}/translate_tts", timeout=15, headers={"User-Agent": "Mozilla/5.0"},
                         params={"ie": "UTF-8", "q": p, "tl": tl, "client": "tw-ob"})
        if r.status_code != 200 or not r.headers.get("content-type", "").startswith("audio"):
            raise RuntimeError(f"speech service answered {r.status_code}")
        return r.content

    pieces = _pieces(text[:MAX_CHARS])
    with ThreadPoolExecutor(max_workers=4) as pool:       # all pieces at once; joined in order
        audio = b"".join(pool.map(one, pieces))
    if not audio:
        raise RuntimeError("nothing to read")
    return audio
