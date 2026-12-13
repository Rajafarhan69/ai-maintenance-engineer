"""Repair-history search over the maintenance, error and failure logs.

Answers questions like "has machine 4 had this before?" with facts such as
"Machine 4 had the same error before; comp2 was replaced".
"""
from __future__ import annotations

import re
from functools import lru_cache

import pandas as pd

from .data import load_logs
from .predictor import COMPONENT_INFO

# Which error codes tend to come before which component's failure in this dataset
# (computed from the logs in error_component_links()).


@lru_cache(maxsize=1)
def logs() -> dict[str, pd.DataFrame]:
    return load_logs()


@lru_cache(maxsize=1)
def error_component_links() -> dict[str, dict[str, int]]:
    """For each error code: how often it appeared in the 48h before each component failure."""
    lg = logs()
    err, fail = lg["errors"], lg["failures"]
    links: dict[str, dict[str, int]] = {}
    m = err.merge(fail, on="machineID", suffixes=("_e", "_f"))
    m = m[(m["datetime_f"] >= m["datetime_e"]) & (m["datetime_f"] - m["datetime_e"] <= pd.Timedelta(hours=48))]
    for (e, c), n in m.groupby(["errorID", "failure"]).size().items():
        links.setdefault(e, {})[c] = int(n)
    return links


def extract_machine_id(text: str) -> int | None:
    m = re.search(r"(?:machine|mashine|machin|mc|m|مشین)\s*(?:no\.?|number|#|نمبر)?\s*[-#:]?\s*(\d{1,3})", text, re.I)
    return int(m.group(1)) if m else None


def extract_components(text: str) -> list[str]:
    return sorted(set(re.findall(r"comp\s*([1-4])", text.lower())))


def machine_history(machine_id: int, component: str | None = None, before=None, limit: int = 6) -> dict:
    """Structured history of one machine, newest first."""
    lg = logs()
    def sel(df):
        d = df[df["machineID"] == machine_id]
        if before is not None:
            d = d[d["datetime"] <= before]
        return d.sort_values("datetime", ascending=False)

    fails, maint, errs = sel(lg["failures"]), sel(lg["maint"]), sel(lg["errors"])
    machines = lg["machines"].set_index("machineID")
    info = machines.loc[machine_id].to_dict() if machine_id in machines.index else {}
    if component:
        fails_c = fails[fails["failure"] == component]
        maint_c = maint[maint["comp"] == component]
    else:
        fails_c, maint_c = fails, maint
    return {
        "machine_id": machine_id,
        "model": info.get("model"),
        "age_years": info.get("age"),
        "total_failures": int(len(fails)),
        "failures": [
            {"date": str(r.datetime.date()), "component": r.failure,
             "part": COMPONENT_INFO[r.failure]["name"]} for r in fails_c.head(limit).itertuples()
        ],
        "replacements": [
            {"date": str(r.datetime.date()), "component": r.comp,
             "part": COMPONENT_INFO[r.comp]["name"]} for r in maint_c.head(limit).itertuples()
        ],
        "recent_errors": [
            {"date": str(r.datetime), "error": r.errorID} for r in errs.head(limit).itertuples()
        ],
        "error_counts": errs["errorID"].value_counts().to_dict(),
    }


def similar_cases(component: str, exclude_machine: int | None = None, limit: int = 3) -> list[dict]:
    """Other machines where this component failed, and what was done (the replacement record)."""
    lg = logs()
    f = lg["failures"][lg["failures"]["failure"] == component]
    if exclude_machine is not None:
        f = f[f["machineID"] != exclude_machine]
    f = f.sort_values("datetime", ascending=False).head(limit)
    out = []
    for r in f.itertuples():
        errs = lg["errors"]
        before = errs[(errs.machineID == r.machineID) & (errs.datetime <= r.datetime)
                      & (errs.datetime > r.datetime - pd.Timedelta(hours=48))]["errorID"].tolist()
        out.append({"machine_id": int(r.machineID), "date": str(r.datetime.date()), "component": component,
                    "errors_before": before, "action": f"{component} ({COMPONENT_INFO[component]['name']}) replaced"})
    return out


def history_summary(machine_id: int, component: str | None = None, before=None) -> list[str]:
    """Short human sentences for the UI and the LLM prompt."""
    h = machine_history(machine_id, component, before)
    lines = [f"Machine {machine_id} ({h['model']}, {h['age_years']} years old): "
             f"{h['total_failures']} failure(s) on record."]
    if h["failures"]:
        f = h["failures"][0]
        lines.append(f"Machine {machine_id} had a {f['component']} ({f['part']}) failure before on "
                     f"{f['date']}; {f['component']} was replaced.")
        if len(h["failures"]) > 1:
            lines.append("Earlier failures: " + ", ".join(f"{x['component']} on {x['date']}" for x in h["failures"][1:4]))
    elif component:
        lines.append(f"No previous {component} failure on machine {machine_id}.")
    if h["replacements"]:
        r = h["replacements"][0]
        lines.append(f"Last {'replacement' if not component else component + ' replacement'}: "
                     f"{r['component']} on {r['date']}.")
    if h["recent_errors"]:
        lines.append("Recent errors: " + ", ".join(f"{e['error']} ({e['date'][:10]})" for e in h["recent_errors"][:4]))
    if component:
        links = error_component_links()
        typical = [e for e, d in links.items() if d.get(component, 0) == max(d.values())]
        if typical:
            lines.append(f"Across the fleet, {', '.join(sorted(typical))} usually appear(s) before {component} failures.")
    return lines


def search_history(query: str, before=None) -> list[str]:
    """Free-text history search: finds machine numbers, components and error codes in the question."""
    lg = logs()
    mid = extract_machine_id(query)
    comps = [f"comp{c}" for c in extract_components(query)]
    errors = sorted(set(f"error{e}" for e in re.findall(r"error\s*([1-5])", query.lower())))
    lines: list[str] = []
    if mid is not None:
        lines += history_summary(mid, comps[0] if comps else None, before)
    for e in errors:
        d = lg["errors"][lg["errors"]["errorID"] == e]
        if mid is not None:
            d = d[d["machineID"] == mid]
        if len(d):
            last = d.sort_values("datetime").iloc[-1]
            lines.append(f"{e} logged {len(d)} time(s){' on machine ' + str(mid) if mid else ''}; "
                         f"last on machine {int(last.machineID)} at {last.datetime}.")
        links = error_component_links().get(e, {})
        if links:
            c = max(links, key=links.get)
            lines.append(f"{e} most often precedes {c} ({COMPONENT_INFO[c]['name']}) failures "
                         f"({links[c]} cases in the logs).")
    if not lines and comps:
        for c in comps:
            for s in similar_cases(c):
                lines.append(f"Machine {s['machine_id']} had a {c} failure on {s['date']} "
                             f"(errors before: {', '.join(s['errors_before']) or 'none'}); {s['action']}.")
    return lines
