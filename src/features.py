"""Turn raw telemetry, error, maintenance and machine records into model features.

The SAME function is used for training and for live predictions on new sensor rows,
so the model always sees features computed the same way.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .config import COMPONENTS, ERRORS, HORIZON_HOURS, SENSORS

MACHINE_MODELS = ["model1", "model2", "model3", "model4"]


def _rolling(g: pd.DataFrame, window: int, how: str) -> pd.DataFrame:
    r = g[SENSORS].rolling(window, min_periods=1)
    return getattr(r, how)()


def sensor_features(tel: pd.DataFrame) -> pd.DataFrame:
    """Rolling means/std of each sensor over 3h, 24h and 7 days (per machine)."""
    tel = tel.sort_values(["machineID", "datetime"]).reset_index(drop=True)
    out = tel[["datetime", "machineID"] + SENSORS].copy()
    grouped = tel.groupby("machineID", group_keys=False)
    windows = {"3h": (3, "mean"), "24h": (24, "mean"), "7d": (168, "mean"), "std24h": (24, "std")}
    for name, (w, how) in windows.items():
        part = grouped.apply(lambda g: _rolling(g, w, how))
        part.columns = [f"{s}_{name}" for s in SENSORS]
        out = out.join(part)
    for s in SENSORS:
        out[f"{s}_std24h"] = out[f"{s}_std24h"].fillna(0.0)
        # Relative change of the last day vs the machine's own weekly baseline.
        out[f"{s}_chg24h"] = (out[f"{s}_24h"] - out[f"{s}_7d"]) / out[f"{s}_7d"].replace(0, np.nan)
        out[f"{s}_chg24h"] = out[f"{s}_chg24h"].fillna(0.0)
    return out


def error_features(feat: pd.DataFrame, errors: pd.DataFrame) -> pd.DataFrame:
    """Number of each error type raised in the previous 24 hours."""
    if errors is None or errors.empty:
        for e in ERRORS:
            feat[f"{e}_24h"] = 0.0
        return feat
    e = errors.copy()
    e["datetime"] = e["datetime"].dt.floor("h")
    counts = (
        pd.crosstab([e["machineID"], e["datetime"]], e["errorID"])
        .reindex(columns=ERRORS, fill_value=0)
        .reset_index()
    )
    # feat is sorted by machine/time with a 0..n index; a left merge keeps that order.
    merged = feat[["machineID", "datetime"]].merge(counts, on=["machineID", "datetime"], how="left")
    merged.index = feat.index
    merged[ERRORS] = merged[ERRORS].fillna(0)
    rolled = (
        merged.groupby("machineID")[ERRORS].rolling(24, min_periods=1).sum()
        .reset_index(level=0, drop=True).sort_index()
    )
    for col in ERRORS:
        feat[f"{col}_24h"] = rolled[col].values
    return feat


def maintenance_features(feat: pd.DataFrame, maint: pd.DataFrame) -> pd.DataFrame:
    """Days since each component was last replaced on that machine."""
    feat = feat.sort_values("datetime").reset_index(drop=True)
    for comp in COMPONENTS:
        col = f"days_since_{comp}"
        sub = maint[maint["comp"] == comp][["machineID", "datetime"]].rename(columns={"datetime": "last"})
        if sub.empty:
            feat[col] = 365.0
            continue
        sub = sub.sort_values("last")
        m = pd.merge_asof(
            feat[["datetime", "machineID"]], sub, left_on="datetime", right_on="last",
            by="machineID", direction="backward",
        )
        days = (m["datetime"] - m["last"]).dt.total_seconds() / 86400.0
        feat[col] = days.fillna(365.0).clip(upper=730).values
    return feat


def machine_features(feat: pd.DataFrame, machines: pd.DataFrame) -> pd.DataFrame:
    m = machines.set_index("machineID")
    feat["age"] = feat["machineID"].map(m["age"]).fillna(m["age"].median())
    model = feat["machineID"].map(m["model"]).fillna("model3")
    for name in MACHINE_MODELS:
        feat[f"is_{name}"] = (model == name).astype(int)
    return feat


def build_features(tel, errors, maint, machines) -> pd.DataFrame:
    feat = sensor_features(tel)
    feat = error_features(feat, errors)
    feat = maintenance_features(feat, maint)
    feat = machine_features(feat, machines)
    return feat.sort_values(["machineID", "datetime"]).reset_index(drop=True)


def feature_columns(feat: pd.DataFrame) -> list[str]:
    return [c for c in feat.columns if c not in ("datetime", "machineID", "label")]


def add_labels(feat: pd.DataFrame, failures: pd.DataFrame) -> pd.DataFrame:
    """Label = the component that fails within the next HORIZON_HOURS, else 'none'."""
    f = failures.sort_values("datetime").rename(columns={"datetime": "fail_time"})
    f = f.drop_duplicates(["machineID", "fail_time"])  # if 2 comps fail together keep the first
    feat = feat.sort_values("datetime").reset_index(drop=True)
    m = pd.merge_asof(
        feat[["datetime", "machineID"]], f, left_on="datetime", right_on="fail_time",
        by="machineID", direction="forward",
        tolerance=pd.Timedelta(hours=HORIZON_HOURS),
    )
    feat["label"] = m["failure"].fillna("none").values
    return feat.sort_values(["machineID", "datetime"]).reset_index(drop=True)
