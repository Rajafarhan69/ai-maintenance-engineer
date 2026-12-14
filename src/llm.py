"""LLM access with two providers and a hard spending cap.

Order: Gemini (primary) -> Groq (free fallback). If Gemini's estimated spend reaches
GEMINI_BUDGET_USD, Gemini is skipped automatically. Every call's token usage is logged
to state/llm_spend.json, so the cap survives app restarts on the same machine.
"""
from __future__ import annotations

import json
import re
import threading
import time
from dataclasses import dataclass

from .config import (
    GEMINI_BUDGET_USD, GEMINI_MODEL, GEMINI_PRICE_IN, GEMINI_PRICE_OUT, GROQ_MODEL,
    GROQ_WHISPER_MODEL, STATE_DIR, secret,
)

SPEND_FILE = STATE_DIR / "llm_spend.json"
_lock = threading.Lock()


class LLMUnavailable(RuntimeError):
    pass


@dataclass
class LLMResult:
    text: str
    provider: str
    cost_usd: float = 0.0


# ---------------- spend tracking
def _read_spend() -> dict:
    from . import store
    data = store.read("llm_spend", None, SPEND_FILE)
    if isinstance(data, dict):
        return data
    return {"gemini_usd": 0.0, "gemini_calls": 0, "groq_calls": 0, "input_tokens": 0, "output_tokens": 0}


def _add_spend(**kw) -> None:
    with _lock:
        s = _read_spend()
        for k, v in kw.items():
            s[k] = s.get(k, 0) + v
        from . import store
        store.write("llm_spend", s, SPEND_FILE)


def spend_summary() -> dict:
    s = _read_spend()
    s["gemini_budget_usd"] = GEMINI_BUDGET_USD
    s["gemini_remaining_usd"] = round(max(GEMINI_BUDGET_USD - s.get("gemini_usd", 0), 0), 4)
    return s


def gemini_allowed() -> bool:
    # Stop at 95% of the cap so one last call can never push it over.
    return bool(secret("GEMINI_API_KEY")) and _read_spend().get("gemini_usd", 0) < 0.95 * GEMINI_BUDGET_USD


# ---------------- providers
_clients: dict = {}


def _client(kind: str):
    """One client per provider and key, so every question reuses the same open connection."""
    key = secret("GEMINI_API_KEY" if kind == "gemini" else "GROQ_API_KEY")
    if (kind, key) not in _clients:
        if kind == "gemini":
            from google import genai
            _clients[(kind, key)] = genai.Client(api_key=key)
        else:
            from groq import Groq
            _clients[(kind, key)] = Groq(api_key=key)
    return _clients[(kind, key)]


def warm_up() -> None:
    """Open the Gemini connection ahead of the first question (a free model lookup, no tokens used)."""
    try:
        if secret("GEMINI_API_KEY"):
            _client("gemini").models.get(model=GEMINI_MODEL)
    except Exception:
        pass


def _gemini(system: str, prompt: str, json_mode: bool, max_tokens: int) -> LLMResult:
    from google import genai
    from google.genai import types

    client = _client("gemini")
    cfg = dict(system_instruction=system, temperature=0.2, max_output_tokens=max_tokens)
    if json_mode:
        cfg["response_mime_type"] = "application/json"
    # Thinking tokens are billed as output; minimal thinking keeps each answer ~0.2 cents.
    cfg["thinking_config"] = types.ThinkingConfig(thinking_level="minimal")
    resp = client.models.generate_content(
        model=GEMINI_MODEL, contents=prompt, config=types.GenerateContentConfig(**cfg)
    )
    u = resp.usage_metadata
    tin = getattr(u, "prompt_token_count", 0) or 0
    tout = (getattr(u, "candidates_token_count", 0) or 0) + (getattr(u, "thoughts_token_count", 0) or 0)
    cost = tin / 1e6 * GEMINI_PRICE_IN + tout / 1e6 * GEMINI_PRICE_OUT
    _add_spend(gemini_usd=cost, gemini_calls=1, input_tokens=tin, output_tokens=tout)
    if not resp.text:
        raise RuntimeError("Gemini returned an empty answer")
    return LLMResult(resp.text, f"Gemini ({GEMINI_MODEL})", cost)


def _groq(system: str, prompt: str, json_mode: bool, max_tokens: int) -> LLMResult:
    client = _client("groq")
    kw = {}
    if json_mode:
        kw["response_format"] = {"type": "json_object"}
    resp = client.chat.completions.create(
        model=GROQ_MODEL, temperature=0.2, max_tokens=max_tokens,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": prompt}], **kw,
    )
    _add_spend(groq_calls=1)
    return LLMResult(resp.choices[0].message.content, f"Groq ({GROQ_MODEL})", 0.0)


def generate(system: str, prompt: str, json_mode: bool = False, max_tokens: int = 1500) -> LLMResult:
    """Try Gemini, then Groq. Raises LLMUnavailable if both fail."""
    errors = []
    providers = []
    if gemini_allowed():
        providers.append(("gemini", _gemini))
    if secret("GROQ_API_KEY"):
        providers.append(("groq", _groq))
    for name, fn in providers:
        for attempt in range(2):
            try:
                return fn(system, prompt, json_mode, max_tokens)
            except Exception as e:  # rate limit, network, bad key...
                errors.append(f"{name}: {str(e)[:160]}")
                if attempt == 0 and ("429" in str(e) or "503" in str(e) or "rate" in str(e).lower()):
                    time.sleep(1.5)
                    continue
                break
    raise LLMUnavailable("; ".join(errors) or "No LLM API key configured")


def parse_json(text: str) -> dict:
    """Parse JSON even if the model wrapped it in ```json fences or added text around it."""
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, re.S)
        if m:
            return json.loads(m.group(0))
        raise


# ---------------- speech to text
VOICE_HINT = {   # Whisper copies the writing style of its hint, so the hint is in the script we want back
    "roman": "Yaar meri machine bohat garam ho rahi hai, motor se awaaz aa rahi hai. Pump ka pressure kam hai, "
             "bearing check karun? Motor overheating, vibration, coupling.",
    "urdu": "میری مشین بہت گرم ہو رہی ہے اور موٹر سے آواز آ رہی ہے۔ پمپ کا پریشر کم ہے، بیئرنگ چیک کروں؟",
}


def transcribe(audio_bytes: bytes, filename: str = "audio.wav", ui_lang: str = "en") -> str:
    """Groq Whisper (free). With the app in Urdu, Urdu speech comes back in Urdu script; otherwise
    Urdu/Hindustani speech comes back in Roman Urdu, and English stays English. Hindi letters never reach
    the user: any Devanagari is turned into Roman Urdu."""
    from groq import Groq

    from src.language import devanagari_to_roman

    if not secret("GROQ_API_KEY"):
        raise LLMUnavailable("Voice input needs GROQ_API_KEY")
    client = Groq(api_key=secret("GROQ_API_KEY"))
    args = {"prompt": VOICE_HINT["urdu" if ui_lang == "ur" else "roman"]}
    if ui_lang == "ur":
        args["language"] = "ur"
    resp = client.audio.transcriptions.create(
        file=(filename, audio_bytes), model=GROQ_WHISPER_MODEL, temperature=0.0, **args)
    return devanagari_to_roman(resp.text.strip())
