"""Automatic work orders: machine, problem, priority, steps, assigned technician."""
from __future__ import annotations

import json
import re
import threading
from datetime import datetime

from . import store
from .config import STATE_DIR
from .predictor import COMPONENT_INFO

WO_FILE = STATE_DIR / "work_orders.json"
_lock = threading.Lock()

# Small demo roster. Each technician has a trade; work goes to the least-busy match.
TECHNICIANS = [
    {"name": "Shahid Iqbal", "trade": "Electrical", "phone": "0300-0000001"},
    {"name": "Muhammad Asif", "trade": "Electrical", "phone": "0300-0000002"},
    {"name": "Usman Tariq", "trade": "Mechanical", "phone": "0300-0000003"},
    {"name": "Kamran Ali", "trade": "Mechanical", "phone": "0300-0000004"},
    {"name": "Naveed Akhtar", "trade": "Pumps & Hydraulics", "phone": "0300-0000005"},
]
TRADE_FOR_COMPONENT = {"comp1": "Electrical", "comp2": "Mechanical",
                       "comp3": "Pumps & Hydraulics", "comp4": "Mechanical"}
PRIORITY_SLA = {"P1 - Critical": "Fix within 4 hours", "P2 - High": "Fix within 24 hours",
                "P3 - Normal": "Next planned stop"}


def load_all() -> list[dict]:
    data = store.read("work_orders", [], WO_FILE)
    return data if isinstance(data, list) else []


def _save(orders: list[dict]) -> None:
    store.write("work_orders", orders, WO_FILE)


def priority_for(risk: float | None, status: str | None = None) -> str:
    if status == "red" or (risk is not None and risk >= 0.69):
        return "P1 - Critical"
    if status == "yellow" or (risk is not None and risk >= 0.35):
        return "P2 - High"
    return "P3 - Normal"


def assign_technician(component: str | None, orders: list[dict]) -> dict:
    trade = TRADE_FOR_COMPONENT.get(component or "", "Mechanical")
    pool = [t for t in TECHNICIANS if t["trade"] == trade] or TECHNICIANS
    open_load = {t["name"]: 0 for t in pool}
    for o in orders:
        if o["status"] != "Closed" and o["assigned_to"] in open_load:
            open_load[o["assigned_to"]] += 1
    name = min(open_load, key=open_load.get)
    return next(t for t in pool if t["name"] == name)


def steps_from_manual(component: str, k: int = 3) -> tuple[list[str], list[dict]]:
    """Repair steps for a component straight from the manuals' troubleshooting tables (no LLM)."""
    from .rag import get_search

    hits = get_search().search(COMPONENT_INFO[component]["query"] + " troubleshooting", k=k)
    steps, refs = [], []
    for h in hits:
        for cause, fix in re.findall(r"- Cause: (.+?) -> Fix: (.+)", h.text):
            step = f"{fix.strip().rstrip('.')} (if cause is: {cause.strip().rstrip('.').lower()})"
            if step not in steps:
                steps.append(step)
        refs.append({"manual": h.manual, "page": h.page})
        if len(steps) >= 5:
            break
    if not steps:
        steps = ["Inspect the component and compare with the manual section referenced below."]
    base = ["Lock-out / tag-out the machine before any work (isolate power)."]
    return base + steps[:5] + ["Test-run the machine and confirm sensor readings are back to normal."], refs


def create(machine_id: int, problem: str, component: str | None = None, risk: float | None = None,
           status: str | None = None, steps: list[str] | None = None, references: list[dict] | None = None,
           reasons: list[str] | None = None, source: str = "manual", language: str = "english") -> dict:
    with _lock:
        orders = load_all()
        # Do not open a duplicate for the same machine+component while one is still open.
        for o in orders:
            if (o["machine_id"] == machine_id and o.get("component") == component and o["status"] != "Closed"
                    and source == "auto"):
                return o
        if steps is None and component:
            steps, references = steps_from_manual(component)
        tech = assign_technician(component, orders)
        prio = priority_for(risk, status)
        now = datetime.now()
        wo = {
            "id": f"WO-{now:%Y%m%d}-{len(orders) + 1:03d}",
            "created_at": now.strftime("%Y-%m-%d %H:%M"),
            "machine_id": int(machine_id),
            "problem": problem,
            "component": component,
            "part": COMPONENT_INFO[component]["name"] if component in COMPONENT_INFO else None,
            "risk": round(float(risk), 3) if risk is not None else None,
            "priority": prio,
            "sla": PRIORITY_SLA[prio],
            "assigned_to": tech["name"],
            "trade": tech["trade"],
            "steps": steps or [],
            "references": references or [],
            "reasons": reasons or [],
            "status": "Open",
            "source": source,
            "language": language,
        }
        orders.append(wo)
        _save(orders)
        return wo


def update_status(wo_id: str, status: str) -> None:
    with _lock:
        orders = load_all()
        for o in orders:
            if o["id"] == wo_id:
                o["status"] = status
                o["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
        _save(orders)


def mark(wo_id: str, **fields) -> None:
    """Save extra fields on one order (e.g. when a reminder was sent)."""
    with _lock:
        orders = load_all()
        for o in orders:
            if o["id"] == wo_id:
                o.update(fields)
        _save(orders)


def to_text(wo: dict) -> str:
    lines = [
        f"WORK ORDER {wo['id']}  ({wo['priority']} · {wo['sla']})",
        f"Machine: {wo['machine_id']}   Part: {wo.get('part') or '-'} ({wo.get('component') or '-'})",
        f"Problem: {wo['problem']}",
        f"Assigned to: {wo['assigned_to']} ({wo['trade']})   Created: {wo['created_at']}",
    ]
    if wo.get("reasons"):
        lines.append("Why: " + "; ".join(wo["reasons"][:3]))
    lines.append("Steps:")
    lines += [f"  {i}. {s}" for i, s in enumerate(wo["steps"], 1)]
    if wo.get("references"):
        lines.append("Manual: " + "; ".join(f"{r['manual']} p.{r['page']}" for r in wo["references"][:3]))
    return "\n".join(lines)
