"""Central settings: paths, thresholds and secrets (read from .env, never hard-coded)."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

DATA_DIR = ROOT / "data"            # raw Kaggle CSVs (not committed, see scripts/download_data.py)
PROCESSED_DIR = ROOT / "processed"  # small files the app needs at runtime (committed)
MODELS_DIR = ROOT / "models"
MANUALS_DIR = ROOT / "manuals"
STATE_DIR = ROOT / "state"          # work orders, alert log, LLM spend (created at runtime)

for _d in (PROCESSED_DIR, MODELS_DIR, STATE_DIR):
    _d.mkdir(exist_ok=True)

KAGGLE_URL = (
    "https://www.kaggle.com/api/v1/datasets/download/"
    "arnabbiswas1/microsoft-azure-predictive-maintenance"
)

SENSORS = ["volt", "rotate", "pressure", "vibration"]
COMPONENTS = ["comp1", "comp2", "comp3", "comp4"]
ERRORS = ["error1", "error2", "error3", "error4", "error5"]

# How far ahead we predict, and how failure probability maps to the traffic light.
HORIZON_HOURS = 24
YELLOW_AT = float(os.getenv("YELLOW_THRESHOLD", "0.30"))
RED_AT = float(os.getenv("RED_THRESHOLD", "0.60"))


def secret(name: str, default: str = "") -> str:
    """Read a secret from the environment, falling back to Streamlit secrets on hosted deploys."""
    val = os.getenv(name)
    if val:
        return val
    try:
        import streamlit as st

        return str(st.secrets.get(name, default))
    except Exception:
        return default


# LLM settings. Gemini is primary (paid credit, hard budget cap), Groq is the free fallback.
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
GROQ_WHISPER_MODEL = os.getenv("GROQ_WHISPER_MODEL", "whisper-large-v3")
GEMINI_BUDGET_USD = float(os.getenv("GEMINI_BUDGET_USD", "5.0"))
# Price per 1M tokens, set on the high side so the spend counter over-estimates, never under.
GEMINI_PRICE_IN = float(os.getenv("GEMINI_PRICE_IN_PER_M", "0.75"))
GEMINI_PRICE_OUT = float(os.getenv("GEMINI_PRICE_OUT_PER_M", "3.75"))

EMBED_MODEL = os.getenv(
    "EMBED_MODEL", "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
)
