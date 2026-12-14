"""Failure prediction at runtime: health status, likely component and plain-language reasons."""
from __future__ import annotations

import json
from functools import lru_cache

import numpy as np
import pandas as pd
import xgboost as xgb

from .config import MODELS_DIR, PROCESSED_DIR, SENSORS
from .data import load_logs
from .features import build_features

# The dataset names parts comp1..comp4. In this dataset each part's failures follow one sensor,
# so we give them factory names a technician understands.
COMPONENT_INFO = {
    "comp1": {"name": "Electrical supply / motor winding", "urdu": "بجلی کی سپلائی / موٹر وائنڈنگ",
              "sensor": "volt",
              "query": "motor overheating voltage problem winding insulation troubleshooting"},
    "comp2": {"name": "Rotor & bearings", "urdu": "روٹر اور بیئرنگ", "sensor": "rotate",
              "query": "bearing noise speed drop lubrication bearing replacement"},
    "comp3": {"name": "Pump seal / pressure system", "urdu": "پمپ سیل / پریشر سسٹم", "sensor": "pressure",
              "query": "pump pressure abnormal discharge seal leak troubleshooting"},
    "comp4": {"name": "Coupling & alignment", "urdu": "کپلنگ اور الائنمنٹ", "sensor": "vibration",
              "query": "excessive vibration misalignment coupling shaft alignment"},
}
SENSOR_NAMES = {"volt": "Voltage", "rotate": "Rotation speed", "pressure": "Pressure", "vibration": "Vibration"}
SENSOR_UNITS = {"volt": "V", "rotate": "rpm", "pressure": "psi", "vibration": "mm/s"}
STATUS_EMOJI = {"green": "🟢", "yellow": "🟡", "red": "🔴"}

# Explanation wording in English (en), Roman Urdu (ru) and Urdu script (ur).
SENSOR_NAMES_L = {
    "en": SENSOR_NAMES,
    "ru": {"volt": "Voltage", "rotate": "Rotation speed", "pressure": "Pressure", "vibration": "Vibration"},
    "ur": {"volt": "وولٹیج", "rotate": "گھومنے کی رفتار", "pressure": "پریشر", "vibration": "وائبریشن"},
}
_TXT = {
    "trend": {"en": "{n} {w} {p}% in the last 24 hours ({a} {u} vs normal {b})",
              "ru": "{n} pichle 24 ghante mein {p}% {w} ({a} {u}, normal {b})",
              "ur": "{n} پچھلے 24 گھنٹوں میں {p}% {w} ({a} {u}، نارمل {b})"},
    "up": {"en": "up", "ru": "barh gaya", "ur": "بڑھ گیا"},
    "down": {"en": "down", "ru": "kam ho gaya", "ur": "کم ہو گیا"},
    "error": {"en": "error{e} raised {n} time(s) in the last 24 hours",
              "ru": "error{e} pichle 24 ghante mein {n} baar aaya",
              "ur": "error{e} پچھلے 24 گھنٹوں میں {n} بار آیا"},
    "age": {"en": "{c} ({name}) last replaced {d} days ago", "ru": "{c} ({name}) aakhri baar {d} din pehle badla gaya",
            "ur": "{c} ({name}) آخری بار {d} دن پہلے بدلا گیا"},
    "normal": {"en": "All sensors within this machine's normal range", "ru": "Saare sensors is machine ki normal range mein hain",
               "ur": "تمام سینسر اس مشین کی نارمل حد میں ہیں"},
    "signals": {"en": "Model's strongest signals: ", "ru": "Model ke sab se mazboot signals: ", "ur": "ماڈل کے سب سے مضبوط اشارے: "},
    "limit": {"en": "{n} {v} {u} (3h avg) is {side} the {kind} limit {b}",
              "ru": "{n} {v} {u} (3 ghante ki average) {kind} limit {b} se {side} hai",
              "ur": "{n} {v} {u} (3 گھنٹے کی اوسط) {kind} حد {b} سے {side} ہے"},
    "limit_now": {"en": "{n} {v} {u} (latest reading) is {side} the {kind} limit {b}",
                  "ru": "{n} {v} {u} (taaza reading) {kind} limit {b} se {side} hai",
                  "ur": "{n} {v} {u} (تازہ ریڈنگ) {kind} حد {b} سے {side} ہے"},
    "above": {"en": "above", "ru": "upar", "ur": "اوپر"},
    "below": {"en": "below", "ru": "neeche", "ur": "نیچے"},
    "danger": {"en": "danger", "ru": "khatre ki", "ur": "خطرے کی"},
    "warning": {"en": "warning", "ru": "warning", "ur": "وارننگ"},
}


def _tx(key: str, lang: str, **kw) -> str:
    return _TXT[key].get(lang, _TXT[key]["en"]).format(**kw)


def _part_name(comp: str, lang: str) -> str:
    from .i18n import part
    return part(comp, lang)


def feature_label(col: str) -> str:
    for s, name in SENSOR_NAMES.items():
        if col.startswith(s + "_"):
            suffix = col[len(s) + 1:]
            return {
                "3h": f"{name} (last 3h avg)", "24h": f"{name} (last 24h avg)",
                "7d": f"{name} (7-day avg)", "std24h": f"{name} fluctuation (24h)",
                "chg24h": f"{name} change vs normal",
            }.get(suffix, col)
        if col == s:
            return f"{name} (current)"
    if col.startswith("error"):
        return f"{col.split('_')[0]} count (24h)"
    if col.startswith("days_since_"):
        return f"days since {col[11:]} replaced"
    if col.startswith("is_model"):
        return "machine model"
    return col


class Predictor:
    def __init__(self):
        self.meta = json.loads((MODELS_DIR / "meta.json").read_text())
        self.booster = xgb.Booster()
        self.booster.load_model(str(MODELS_DIR / "model.json"))
        self.cols = self.meta["features"]
        self.classes = self.meta["classes"]
        self.yellow = self.meta["thresholds"]["yellow"]
        self.red = self.meta["thresholds"]["red"]

    # ---------- scoring
    def score(self, feat: pd.DataFrame) -> pd.DataFrame:
        """Add risk (0-1), status (green/yellow/red) and likely failing component."""
        out = feat.copy().reset_index(drop=True)
        proba = self.booster.predict(xgb.DMatrix(out[self.cols].astype(float)))
        out["model_risk"] = 1.0 - proba[:, 0]
        comp_idx = proba[:, 1:].argmax(1) + 1
        out["likely_component"] = [self.classes[i] for i in comp_idx]
        out["component_prob"] = proba[np.arange(len(out)), comp_idx]
        # Rule layer: a reading far outside the safe range is never shown as green,
        # even before the 24h trend the ML model relies on has built up.
        rule_risk, rule_comp, rule_note = self._limit_check(out)
        out["rule_risk"] = rule_risk
        out["limit_breach"] = rule_note
        out["risk"] = np.maximum(out["model_risk"], rule_risk)
        use_rule = (rule_risk > out["model_risk"]) & (rule_comp != "")
        out.loc[use_rule, "likely_component"] = rule_comp[use_rule]
        out["status"] = np.select([out["risk"] >= self.red, out["risk"] >= self.yellow],
                                  ["red", "yellow"], "green")
        return out

    def _limit_check(self, df: pd.DataFrame, lang: str = "en", suffix: str = "_3h"):
        limits = self.meta.get("limits", {})
        n = len(df)
        risk = np.zeros(n)
        comp = np.array([""] * n, dtype=object)
        note = np.array([""] * n, dtype=object)
        sensor_to_comp = {v["sensor"]: k for k, v in COMPONENT_INFO.items()}
        for s, lim in limits.items():
            v = df[f"{s}{suffix}"].to_numpy(dtype=float)
            red = (v >= lim["red_high"]) | (v <= lim["red_low"])
            yellow = ~red & ((v >= lim["yellow_high"]) | (v <= lim["yellow_low"]))
            level = np.where(red, max(self.red + 0.05, 0.9), np.where(yellow, (self.yellow + self.red) / 2, 0.0))
            better = level > risk
            risk = np.where(better, level, risk)
            comp = np.where(better, sensor_to_comp[s], comp)
            for i in np.where(red | yellow)[0]:
                side = "above" if v[i] >= lim["yellow_high"] else "below"
                bound = lim["red_high" if red[i] and side == "above" else "red_low" if red[i] else
                            "yellow_high" if side == "above" else "yellow_low"]
                msg = _tx("limit" if suffix == "_3h" else "limit_now", lang, n=SENSOR_NAMES_L.get(lang, SENSOR_NAMES)[s], v=f"{v[i]:.1f}",
                          u=SENSOR_UNITS[s], side=_tx(side, lang), kind=_tx("danger" if red[i] else "warning", lang),
                          b=f"{bound:.1f}")
                note[i] = (note[i] + "; " if note[i] else "") + msg
        return risk, comp, note

    def status_of(self, risk: float) -> str:
        return "red" if risk >= self.red else "yellow" if risk >= self.yellow else "green"

    # ---------- explanations
    def explain(self, row: pd.Series, top_k: int = 3, lang: str = "en") -> list[str]:
        """Plain-language reasons, e.g. 'Vibration up 40% in the last 24 hours'.
        lang: en (English), ru (Roman Urdu) or ur (Urdu script)."""
        reasons: list[str] = []
        comp = row.get("likely_component", "comp4")
        names = SENSOR_NAMES_L.get(lang, SENSOR_NAMES)
        now = row.get("now_reading")
        if isinstance(now, dict) and now:
            note = self._limit_check(pd.DataFrame([now]), lang, suffix="")[2][0]
            reasons.extend(note.split("; ") if note else [])
        if row.get("limit_breach"):
            if lang == "en":
                reasons.extend(str(row["limit_breach"]).split("; "))
            else:
                note = self._limit_check(row[[f"{x}_3h" for x in SENSORS]].to_frame().T.reset_index(drop=True), lang)[2][0]
                reasons.extend(note.split("; ") if note else [])
        # 1) What pushed the model towards this failure (XGBoost's own feature contributions).
        contrib = self.booster.predict(
            xgb.DMatrix(row[self.cols].to_frame().T.astype(float)), pred_contribs=True
        )
        cls = self.classes.index(comp)
        c = contrib[0, cls, :-1] if contrib.ndim == 3 else contrib[0, :-1]
        top = [self.cols[i] for i in np.argsort(-c)[:6] if c[i] > 0]

        # 2) Sensor trends: last 24h vs this machine's own 7-day normal.
        sensors_ranked = sorted(SENSORS, key=lambda s: -abs(row.get(f"{s}_chg24h", 0)))
        for s in sensors_ranked:
            chg = float(row.get(f"{s}_chg24h", 0.0))
            mentioned = any(t.startswith(s) for t in top)
            if abs(chg) >= 0.05 or (mentioned and abs(chg) >= 0.02):
                reasons.append(_tx("trend", lang, n=names[s], w=_tx("up" if chg > 0 else "down", lang),
                                   p=f"{abs(chg)*100:.0f}", a=f"{row[f'{s}_24h']:.1f}", u=SENSOR_UNITS[s],
                                   b=f"{row[f'{s}_7d']:.1f}"))
        # 3) Recent errors.
        for e in range(1, 6):
            n = int(row.get(f"error{e}_24h", 0))
            if n > 0:
                reasons.append(_tx("error", lang, e=e, n=n))
        # 4) Component age.
        days = row.get(f"days_since_{comp}")
        if days is not None and (f"days_since_{comp}" in top or days > 120):
            reasons.append(_tx("age", lang, c=comp, name=_part_name(comp, lang), d=f"{days:.0f}"))
        if not reasons:
            reasons.append(_tx("normal", lang))
        reasons = reasons[: top_k + 2]
        if top:
            reasons.append(_tx("signals", lang) + ", ".join(feature_label(t) for t in top[:top_k]))
        return reasons


@lru_cache(maxsize=1)
def get_predictor() -> Predictor:
    return Predictor()


# ---------- data for the dashboard
@lru_cache(maxsize=1)
def test_features() -> pd.DataFrame:
    return pd.read_parquet(PROCESSED_DIR / "test_features.parquet")


@lru_cache(maxsize=1)
def recent_telemetry() -> pd.DataFrame:
    df = pd.read_csv(PROCESSED_DIR / "recent_telemetry.csv", parse_dates=["datetime"])
    return df


def snapshot(ts: pd.Timestamp) -> pd.DataFrame:
    """Fleet health at a historic moment of the test period (for the time-travel view)."""
    tf = test_features()
    rows = tf[tf["datetime"] == ts]
    return get_predictor().score(rows)


def clean_new_rows(new_rows: pd.DataFrame) -> pd.DataFrame:
    """Validate sensor rows a user/judge typed or uploaded."""
    df = new_rows.copy()
    df.columns = [c.strip() for c in df.columns]
    rename = {c: c for c in df.columns}
    for c in df.columns:
        lc = c.lower()
        if lc in ("machineid", "machine_id", "machine"):
            rename[c] = "machineID"
        elif lc in ("datetime", "timestamp", "time", "date"):
            rename[c] = "datetime"
        elif lc in ("volt", "voltage"):
            rename[c] = "volt"
        elif lc in ("rotate", "rotation", "rpm"):
            rename[c] = "rotate"
        elif lc in ("pressure",):
            rename[c] = "pressure"
        elif lc in ("vibration", "vib"):
            rename[c] = "vibration"
    df = df.rename(columns=rename)
    missing = [c for c in ["machineID"] + SENSORS if c not in df.columns]
    if missing:
        raise ValueError(f"Missing column(s): {', '.join(missing)}")
    df["machineID"] = pd.to_numeric(df["machineID"], errors="raise").astype(int)
    for s in SENSORS:
        df[s] = pd.to_numeric(df[s], errors="raise").astype(float)
    if "datetime" in df.columns:
        df["datetime"] = pd.to_datetime(df["datetime"], errors="coerce")
    else:
        df["datetime"] = pd.NaT
    return df[["datetime", "machineID"] + SENSORS]


def live_predict(new_rows: pd.DataFrame | None = None) -> pd.DataFrame:
    """Latest health of every machine, optionally after appending new sensor rows.

    New rows are added to the end of each machine's stored history. If they carry no
    timestamp, or a timestamp far after the stored history (e.g. today's date), they are
    re-timed to follow the history hour by hour, so rolling windows stay meaningful.
    """
    hist = recent_telemetry()
    logs = load_logs()
    tel = hist
    touched: list[int] = []
    if new_rows is not None and len(new_rows):
        nr = clean_new_rows(new_rows)
        parts = []
        for mid, g in nr.groupby("machineID", sort=False):
            h = hist[hist.machineID == mid]
            last = h["datetime"].max() if len(h) else hist["datetime"].max()
            g = g.copy()
            ts = g["datetime"]
            if ts.isna().any() or ts.min() <= last or ts.min() > last + pd.Timedelta(days=2):
                g["datetime"] = [last + pd.Timedelta(hours=i + 1) for i in range(len(g))]
            parts.append(g)
            touched.append(int(mid))
        tel = pd.concat([hist] + parts, ignore_index=True)
        # Unknown machine IDs get an average profile.
        known = set(logs["machines"]["machineID"])
        extra = [m for m in touched if m not in known]
        if extra:
            add = pd.DataFrame({"machineID": extra, "model": "model3",
                                "age": logs["machines"]["age"].median()})
            logs["machines"] = pd.concat([logs["machines"], add], ignore_index=True)
    feat = build_features(tel, logs["errors"], logs["maint"], logs["machines"])
    latest = feat.sort_values("datetime").groupby("machineID").tail(1)
    p = get_predictor()
    scored = p.score(latest).sort_values("machineID").reset_index(drop=True)
    scored["updated_by_new_rows"] = scored["machineID"].isin(touched)
    scored["now_reading"] = None
    if touched:
        # The 3-hour average can hide a reading the user just typed (older normal hours pull it down).
        # A latest reading that is itself past a limit counts on its own, so a dangerous number shows at once.
        last_new = nr.groupby("machineID").tail(1).set_index("machineID")
        for i in scored.index[scored["updated_by_new_rows"]]:
            vals = {s: float(last_new.loc[scored.at[i, "machineID"], s]) for s in SENSORS}
            r, c, _ = p._limit_check(pd.DataFrame([vals]), suffix="")
            if r[0] > 0:
                scored.at[i, "now_reading"] = vals
            if r[0] > scored.at[i, "risk"]:
                scored.at[i, "risk"] = r[0]
                scored.at[i, "rule_risk"] = max(float(scored.at[i, "rule_risk"]), float(r[0]))
                scored.at[i, "likely_component"] = c[0]
                scored.at[i, "status"] = p.status_of(r[0])
    return scored
