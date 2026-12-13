"""Loading the Microsoft Azure Predictive Maintenance dataset."""
from __future__ import annotations

import io
import zipfile

import pandas as pd
import requests

from .config import DATA_DIR, KAGGLE_URL, PROCESSED_DIR

FILES = {
    "telemetry": "PdM_telemetry.csv",
    "errors": "PdM_errors.csv",
    "maint": "PdM_maint.csv",
    "failures": "PdM_failures.csv",
    "machines": "PdM_machines.csv",
}


def download_raw() -> None:
    """Download the dataset zip from Kaggle's public download link into data/."""
    if all((DATA_DIR / f).exists() for f in FILES.values()):
        return
    DATA_DIR.mkdir(exist_ok=True)
    resp = requests.get(KAGGLE_URL, timeout=300)
    resp.raise_for_status()
    zipfile.ZipFile(io.BytesIO(resp.content)).extractall(DATA_DIR)


def _read(path, parse_dates=True) -> pd.DataFrame:
    df = pd.read_csv(path)
    if parse_dates and "datetime" in df.columns:
        df["datetime"] = pd.to_datetime(df["datetime"])
    return df


def load_raw() -> dict[str, pd.DataFrame]:
    download_raw()
    return {k: _read(DATA_DIR / f) for k, f in FILES.items()}


def load_logs() -> dict[str, pd.DataFrame]:
    """Small history tables the app needs at runtime (errors, maintenance, failures, machines)."""
    out = {}
    for k in ("errors", "maint", "failures", "machines"):
        p = PROCESSED_DIR / FILES[k]
        out[k] = _read(p if p.exists() else DATA_DIR / FILES[k])
    return out
