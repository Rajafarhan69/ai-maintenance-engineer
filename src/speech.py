"""Read an answer aloud: Urdu in an Urdu voice, Roman Urdu and English in a Pakistani/Indian-accent voice.

Urdu is read by Microsoft's free neural Pakistani voice (ur-PK-UzmaNeural, through edge-tts, no key), which
pronounces Urdu naturally. If that service cannot be reached, and for Roman Urdu and English, Google
Translate's free text-to-speech is used. It takes about 200 characters per request, so long answers are
split at sentence or word boundaries and the MP3 pieces are joined (MP3 frames join cleanly).
"""
from __future__ import annotations

import asyncio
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
URDU_NEURAL_VOICE = "ur-PK-UzmaNeural"
ROMAN_BACKUP_VOICE = "en-IN-NeerjaNeural"
_SCRIPT_SYSTEM = ("Rewrite this Roman Urdu text (Urdu written in English letters) in Urdu script, word for word, "
                  "so an Urdu voice can read it aloud. Do not translate, add or drop anything. Write English "
                  "technical words (motor, bearing, pressure) in Urdu letters as Pakistanis say them, keep numbers "
                  "as digits, and drop page references like \"(ABB manual p.20)\". Return only the Urdu text.")


@lru_cache(maxsize=64)
def to_urdu_script(text: str) -> str:
    """Roman Urdu written in Urdu script by the AI (about $0.0005), for natural pronunciation."""
    from . import llm
    out = llm.generate(_SCRIPT_SYSTEM, text, max_tokens=900).text.strip()
    if not re.search(r"[؀-ۿ]", out):
        raise RuntimeError("no Urdu script came back")
    return out


def _neural(text: str, voice: str = URDU_NEURAL_VOICE, timeout: float = 9) -> bytes:
    """MP3 from Microsoft's neural voice. Raises if the service or the edge-tts package is unavailable."""
    import edge_tts

    async def run() -> bytes:
        out = b""
        async for chunk in edge_tts.Communicate(text, voice).stream():
            if chunk.get("type") == "audio":
                out += chunk["data"]
        return out

    audio = asyncio.run(asyncio.wait_for(run(), timeout))   # called from a worker thread: its own loop
    if not audio:
        raise RuntimeError("no audio from the neural voice")
    return audio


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
    if language == "urdu":
        try:
            return _neural(text[:MAX_CHARS])
        except Exception:
            pass                                          # fall back to Google's Urdu voice
    if language == "roman_urdu":
        # Roman Urdu read by an English voice sounds wrong, so write it in Urdu script and use the Urdu voice.
        try:
            return _neural(to_urdu_script(text[:MAX_CHARS]))
        except Exception:
            pass
        try:
            return _neural(text[:MAX_CHARS], ROMAN_BACKUP_VOICE)   # a South-Asian neural voice
        except Exception:
            pass                                          # last resort: Google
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
