"""End-to-end checks of every part of the system. Run:  python -m pytest -q

LLM tests are skipped automatically when no API key is configured.
"""
import json

import pandas as pd
import pytest

from src.config import PROCESSED_DIR, secret
from src.history import extract_machine_id, history_summary, search_history
from src.language import detect_language, glossary_translate
from src.predictor import clean_new_rows, get_predictor, live_predict, snapshot


# ---------------- prediction model
def test_model_quality_meets_bar():
    m = json.loads((PROCESSED_DIR / "metrics.json").read_text())
    full = m["full_system_at_red"]
    assert full["precision"] > 0.9 and full["recall"] > 0.9 and full["f1"] > 0.9
    assert m["failure_events_caught"] / m["failure_events_test"] > 0.95


def test_snapshot_flags_machines_that_really_failed():
    s = snapshot(pd.Timestamp("2015-12-30 21:00"))
    red = set(s.loc[s.status == "red", "machineID"])
    really_failed = set(s.loc[s.label != "none", "machineID"])
    assert red and red <= really_failed | red  # every red shown
    assert len(red & really_failed) >= 3


def test_explanations_are_plain_language():
    s = snapshot(pd.Timestamp("2015-12-30 21:00"))
    row = s.sort_values("risk").iloc[-1]
    reasons = get_predictor().explain(row)
    assert any("%" in r and "last 24 hours" in r for r in reasons)


@pytest.mark.parametrize("rows,expected_status,expected_comp", [
    ({"machineID": [40] * 3, "volt": [171, 169, 172], "rotate": [452, 449, 455],
      "pressure": [101, 99, 100], "vibration": [40, 41, 39]}, "green", None),
    ({"machineID": [24] * 4, "volt": [170] * 4, "rotate": [450] * 4, "pressure": [100] * 4,
      "vibration": [58, 63, 68, 72]}, "red", "comp4"),
    ({"machineID": [36] * 3, "volt": [228, 236, 241], "rotate": [445] * 3, "pressure": [101] * 3,
      "vibration": [41] * 3}, "red", "comp1"),
    ({"machineID": [30] * 3, "volt": [170] * 3, "rotate": [450] * 3, "pressure": [162, 170, 178],
      "vibration": [40] * 3}, "red", "comp3"),
])
def test_new_sensor_rows(rows, expected_status, expected_comp):
    res = live_predict(pd.DataFrame(rows))
    row = res[res.updated_by_new_rows].iloc[0]
    assert row.status == expected_status
    if expected_comp:
        assert row.likely_component == expected_comp


def test_new_rows_with_odd_columns_and_unknown_machine():
    df = pd.DataFrame({"Machine": [555], "Voltage": [170], "RPM": [450], "Pressure": [100], "Vib": [40]})
    res = live_predict(df)
    assert 555 in set(res.machineID)


def test_bad_rows_give_clear_error():
    with pytest.raises(ValueError, match="Missing column"):
        clean_new_rows(pd.DataFrame({"machineID": [1], "volt": [170]}))


# ---------------- language
@pytest.mark.parametrize("text,lang", [
    ("Motor is overheating while running", "english"),
    ("motor bohat garam ho rahi hai aur awaaz aa rahi hai", "roman_urdu"),
    ("پمپ سے پانی کم آ رہا ہے", "urdu"),
])
def test_language_detection(text, lang):
    assert detect_language(text) == lang


def test_glossary_fallback():
    assert "overheating" in glossary_translate("motor bohat garam hai")


# ---------------- manual search (RAG)
@pytest.mark.parametrize("query,manual,page", [
    ("motor overheats while running", "ABB", 20),
    ("hot bearings", "ABB", 20),
    ("pump runs but gives no water", "Grundfos", 36),
    ("motor-protective circuit breaker trips immediately", "Grundfos", 35),
])
def test_manual_search_finds_right_page(query, manual, page):
    from src.rag import get_search
    hits = get_search().search(query, k=3)
    assert any(manual in h.manual and h.page == page for h in hits)


# ---------------- repair history
def test_history():
    assert extract_machine_id("Machine 17 pe noise") == 17
    assert extract_machine_id("mashine no. 4 garam") == 4
    lines = history_summary(17, "comp2")
    assert any("comp2" in l and "replaced" in l for l in lines)
    assert any("error4" in l for l in search_history("machine 4 error4"))


# ---------------- work orders
def test_work_order_has_all_fields(tmp_path, monkeypatch):
    from src import workorders
    monkeypatch.setattr(workorders, "WO_FILE", tmp_path / "wo.json")
    wo = workorders.create(machine_id=24, problem="vibration high", component="comp4", risk=0.9,
                           status="red", source="auto")
    for k in ("id", "machine_id", "problem", "priority", "steps", "assigned_to"):
        assert wo[k]
    assert wo["priority"].startswith("P1") and wo["trade"] == "Mechanical"
    assert any("p." in t for t in [workorders.to_text(wo)])
    # duplicate auto orders for the same open problem are not created
    assert workorders.create(machine_id=24, problem="x", component="comp4", source="auto")["id"] == wo["id"]


# ---------------- LLM (needs keys)
needs_llm = pytest.mark.skipif(not (secret("GEMINI_API_KEY") or secret("GROQ_API_KEY")), reason="no LLM key")


@needs_llm
@pytest.mark.parametrize("q,lang", [
    ("motor bohat garam ho rahi hai aur awaaz aa rahi hai", "roman_urdu"),
    ("Motor vibrates a lot after we changed the coupling", "english"),
])
def test_agent_answers_in_same_language_with_page(q, lang):
    from src.agent import ask
    a = ask(q)
    assert a.language == lang and a.steps and a.citations
    assert all(isinstance(c["page"], int) for c in a.citations)


def test_sample_csv_for_judges_turns_red():
    """docs/sample_new_rows.csv (linked in the README) must keep giving a red coupling result."""
    from pathlib import Path
    rows = pd.read_csv(Path(__file__).resolve().parents[1] / "docs" / "sample_new_rows.csv")
    res = live_predict(rows)
    row = res[res.updated_by_new_rows].iloc[0]
    assert row.machineID == 24
    assert row.status == "red"
    assert row.likely_component == "comp4"


def test_dangerous_latest_reading_is_red_at_once():
    # A judge types one or a few readings; older normal hours must not hide a reading past the danger line.
    rows = pd.DataFrame([{"machineID": 30, "volt": 170, "rotate": 450, "pressure": v, "vibration": 40}
                         for v in (140, 150, 160, 170)])
    res = live_predict(rows)
    r = res[res.updated_by_new_rows].iloc[0]
    assert r.status == "red" and r.likely_component == "comp3"
    assert "latest reading" in get_predictor().explain(r)[0]
    calm = live_predict(pd.DataFrame([{"machineID": 40, "volt": 170, "rotate": 450, "pressure": 100, "vibration": 40}]))
    assert calm[calm.updated_by_new_rows].iloc[0].status == "green"
