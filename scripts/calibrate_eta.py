"""How soon, and how sure? Measured on the test period the model never trained on.

For every hour the full system (model + safety limits) said red, look at what really happened:
did the machine fail in the next 24 hours, and if so, how many hours later? Grouped by risk band,
this gives the app two honest, plain-word numbers for a red machine:
  - "likely within about N hours"   (median hours left before the real failure)
  - "N of 10 such warnings were real" (how often a red at that risk really ended in a failure)

Run:  python -m scripts.calibrate_eta      -> writes models/eta.json
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from src.config import MODELS_DIR, PROCESSED_DIR
from src.predictor import Predictor

BANDS = [(0.0, 0.8), (0.8, 0.9), (0.9, 0.97), (0.97, 1.01)]


def main() -> None:
    feat = pd.read_parquet(PROCESSED_DIR / "test_features.parquet")
    p = Predictor()
    scored = p.score(feat.reset_index(drop=True))
    feat = feat.reset_index(drop=True).assign(risk=scored["risk"].values)
    fails = pd.read_csv(PROCESSED_DIR / "PdM_failures.csv", parse_dates=["datetime"])
    fails = fails.drop_duplicates(["machineID", "datetime"]).sort_values("datetime")
    red = p.meta["thresholds"]["red"]
    reds = feat[feat.risk >= red].sort_values("datetime")
    nxt = pd.merge_asof(reds[["datetime", "machineID", "risk"]], fails[["datetime", "machineID"]]
                        .rename(columns={"datetime": "fail_at"}), left_on="datetime", right_on="fail_at",
                        by="machineID", direction="forward")
    nxt["hours"] = (nxt.fail_at - nxt.datetime).dt.total_seconds() / 3600
    nxt["real"] = nxt.hours.between(0, 24)
    out = []
    for lo, hi in BANDS:
        b = nxt[(nxt.risk >= max(lo, red)) & (nxt.risk < hi)]
        if not len(b):
            continue
        out.append({"from": round(max(lo, red), 2), "to": round(min(hi, 1.0), 2), "warnings": int(len(b)),
                    "real_share": round(float(b.real.mean()), 3)})
    h = nxt[nxt.real].hours   # the small low bands are too few to time on their own, so one window for all reds
    res = {"measured_on": "test period 2015-10-01 to 2016-01-01 (never used in training)",
           "red_warnings": int(len(nxt)), "real_share": round(float(nxt.real.mean()), 3),
           "hours_left": {"p25": float(np.percentile(h, 25)), "median": float(h.median()),
                          "p75": float(np.percentile(h, 75))},
           "bands": out}
    (MODELS_DIR / "eta.json").write_text(json.dumps(res, indent=2))
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
