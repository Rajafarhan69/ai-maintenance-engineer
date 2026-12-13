"""Train the failure-prediction model and write everything the app needs.

Run:  python -m scripts.train

Split by time (no shuffling, so the model is tested on data from the "future"):
  train  2015-01-01 .. 2015-07-31
  valid  2015-08-01 .. 2015-09-30   (early stopping + choosing the red threshold)
  test   2015-10-01 .. 2016-01-01   (the numbers in the accuracy report)
"""
from __future__ import annotations

import json
import shutil
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.metrics import (
    classification_report, confusion_matrix, f1_score, precision_score, recall_score,
    roc_auc_score, average_precision_score,
)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.config import DATA_DIR, MODELS_DIR, PROCESSED_DIR, HORIZON_HOURS  # noqa: E402
from src.data import FILES, load_raw  # noqa: E402
from src.features import add_labels, build_features, feature_columns  # noqa: E402

CLASSES = ["none", "comp1", "comp2", "comp3", "comp4"]
TRAIN_END = pd.Timestamp("2015-08-01")
VALID_END = pd.Timestamp("2015-10-01")


def binary_metrics(y_true, risk, thr):
    pred = (risk >= thr).astype(int)
    return {
        "threshold": round(float(thr), 3),
        "precision": round(float(precision_score(y_true, pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y_true, pred, zero_division=0)), 4),
        "confusion_matrix": confusion_matrix(y_true, pred).tolist(),
    }


def main():
    t0 = time.time()
    raw = load_raw()
    print("loaded", {k: len(v) for k, v in raw.items()})

    feat = build_features(raw["telemetry"], raw["errors"], raw["maint"], raw["machines"])
    feat = add_labels(feat, raw["failures"])
    # One row every 3 hours is plenty and keeps training fast.
    feat = feat[feat["datetime"].dt.hour % 3 == 0].reset_index(drop=True)
    # Skip the first week (rolling windows still warming up).
    feat = feat[feat["datetime"] >= pd.Timestamp("2015-01-08")].reset_index(drop=True)
    cols = feature_columns(feat)
    print(f"features: {len(feat)} rows x {len(cols)} cols in {time.time()-t0:.0f}s")
    print(feat["label"].value_counts().to_dict())

    y = feat["label"].map({c: i for i, c in enumerate(CLASSES)}).values
    tr = (feat["datetime"] < TRAIN_END).values
    va = ((feat["datetime"] >= TRAIN_END) & (feat["datetime"] < VALID_END)).values
    te = (feat["datetime"] >= VALID_END).values

    # Failures are rare (~2% of rows), so give them more weight.
    pos_weight = (y[tr] == 0).sum() / max((y[tr] > 0).sum(), 1)
    w = np.where(y[tr] > 0, min(pos_weight, 20.0), 1.0)

    model = xgb.XGBClassifier(
        objective="multi:softprob", num_class=len(CLASSES), n_estimators=600,
        learning_rate=0.05, max_depth=6, subsample=0.8, colsample_bytree=0.8,
        tree_method="hist", eval_metric="mlogloss", early_stopping_rounds=40,
        n_jobs=-1, random_state=42,
    )
    model.fit(feat.loc[tr, cols], y[tr], sample_weight=w,
              eval_set=[(feat.loc[va, cols], y[va])], verbose=100)

    def risk_of(mask):
        p = model.predict_proba(feat.loc[mask, cols])
        return 1.0 - p[:, 0], p

    # Choose the red threshold that gives the best F1 on the VALIDATION period.
    va_risk, _ = risk_of(va)
    yb_va = (y[va] > 0).astype(int)
    grid = np.arange(0.05, 0.96, 0.01)
    f1s = [f1_score(yb_va, (va_risk >= t).astype(int), zero_division=0) for t in grid]
    red = round(float(grid[int(np.argmax(f1s))]), 2)
    yellow = round(red / 2, 2)
    print(f"red threshold {red:.2f} (valid F1 {max(f1s):.3f}), yellow {yellow}")

    # Final, honest numbers on the untouched TEST period.
    te_risk, te_proba = risk_of(te)
    yb_te = (y[te] > 0).astype(int)
    comp_pred = te_proba.argmax(1)
    comp_mask = y[te] > 0
    metrics = {
        "task": f"Will this machine fail in the next {HORIZON_HOURS} hours? (and which component)",
        "train_period": "2015-01-08 to 2015-07-31",
        "valid_period": "2015-08-01 to 2015-09-30",
        "test_period": "2015-10-01 to 2016-01-01",
        "rows": {"train": int(tr.sum()), "valid": int(va.sum()), "test": int(te.sum())},
        "positives_test": int(yb_te.sum()),
        "binary_at_red": binary_metrics(yb_te, te_risk, red),
        "binary_at_yellow": binary_metrics(yb_te, te_risk, yellow),
        "roc_auc": round(float(roc_auc_score(yb_te, te_risk)), 4),
        "pr_auc": round(float(average_precision_score(yb_te, te_risk)), 4),
        "component_accuracy_on_failures": round(float((comp_pred[comp_mask] == y[te][comp_mask]).mean()), 4),
        "per_class": classification_report(y[te], comp_pred, labels=list(range(5)),
                                           target_names=CLASSES, output_dict=True, zero_division=0),
        "thresholds": {"yellow": yellow, "red": red},
        "best_iteration": int(model.best_iteration),
    }
    # Event-level view: of the real failures in the test period, how many were flagged red
    # at least once in the 24h before they happened?
    te_df = feat.loc[te, ["machineID", "datetime", "label"]].copy()
    te_df["risk"] = te_risk
    fails = raw["failures"][raw["failures"]["datetime"] >= VALID_END].drop_duplicates(["machineID", "datetime"])
    caught, lead = 0, []
    for _, f in fails.iterrows():
        win = te_df[(te_df.machineID == f.machineID) & (te_df.datetime <= f.datetime)
                    & (te_df.datetime > f.datetime - pd.Timedelta(hours=HORIZON_HOURS))]
        hit = win[win.risk >= red]
        if len(hit):
            caught += 1
            lead.append((f.datetime - hit.datetime.min()).total_seconds() / 3600)
    metrics["failure_events_test"] = int(len(fails))
    metrics["failure_events_caught"] = int(caught)
    metrics["avg_warning_hours"] = round(float(np.mean(lead)), 1) if lead else 0.0
    print(json.dumps({k: v for k, v in metrics.items() if k != "per_class"}, indent=2))

    # ---- save model + metadata
    # Safety limits for the rule layer, from each sensor's 3-hour average on HEALTHY training
    # rows: outside the 0.1%-99.9% range -> at least yellow; beyond anything ever seen on a
    # healthy machine -> red.
    limits = {}
    healthy = tr & (y == 0)
    for s in ["volt", "rotate", "pressure", "vibration"]:
        v = feat.loc[healthy, f"{s}_3h"]
        q = v.quantile([0.001, 0.999]).tolist()
        limits[s] = {"red_low": round(float(v.min()), 2), "yellow_low": round(q[0], 2),
                     "yellow_high": round(q[1], 2), "red_high": round(float(v.max()), 2)}

    model.save_model(MODELS_DIR / "model.json")
    (MODELS_DIR / "meta.json").write_text(json.dumps(
        {"features": cols, "classes": CLASSES, "thresholds": metrics["thresholds"],
         "horizon_hours": HORIZON_HOURS, "limits": limits}, indent=2))
    # Score the full system (ML model + safety limits) exactly as the app runs it.
    from src.predictor import Predictor
    full = Predictor().score(feat.loc[te].reset_index(drop=True))
    metrics["full_system_at_red"] = binary_metrics(yb_te, full["risk"].values, red)
    print("full system:", metrics["full_system_at_red"])
    (PROCESSED_DIR / "metrics.json").write_text(json.dumps(metrics, indent=2))

    # ---- small runtime files for the app (so the deployed app never needs the 80 MB CSV)
    te_out = feat.loc[te, ["datetime", "machineID", "label"] + cols].copy()
    te_out.to_parquet(PROCESSED_DIR / "test_features.parquet", index=False)
    tel = raw["telemetry"]
    recent = tel[tel["datetime"] > tel["datetime"].max() - pd.Timedelta(days=8)]
    recent.to_csv(PROCESSED_DIR / "recent_telemetry.csv", index=False)
    for k in ("errors", "maint", "failures", "machines"):
        shutil.copy(DATA_DIR / FILES[k], PROCESSED_DIR / FILES[k])
    print(f"done in {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
