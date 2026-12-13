"""Language switch: every interface string exists in English, Roman Urdu and Urdu,
and machine explanations follow the chosen language."""
import re

import pandas as pd

from src.i18n import EXAMPLES, LANGS, PART_NAMES, S, part, t
from src.predictor import get_predictor, snapshot

URDU_SCRIPT = re.compile(r"[؀-ۿ]")


def test_every_string_has_all_languages():
    for key, entry in S.items():
        for lang in LANGS:
            assert entry.get(lang, "").strip(), f"{key} missing {lang}"


def test_placeholders_match_across_languages():
    for key, entry in S.items():
        names = {lang: set(re.findall(r"{(\w+)", text)) for lang, text in entry.items()}
        assert len(set(map(frozenset, names.values()))) == 1, f"{key} placeholders differ: {names}"


def test_roman_urdu_and_english_have_no_urdu_script():
    for key, entry in S.items():
        for lang in ("en", "ru"):
            assert not URDU_SCRIPT.search(entry[lang]), f"{key} [{lang}] contains Urdu script"
    for lang in ("en", "ru"):
        assert not any(URDU_SCRIPT.search(q) for q in EXAMPLES[lang])


def test_part_names_and_fallback():
    for comp in PART_NAMES:
        assert part(comp, "ru") and part(comp, "ur")
    assert t("nonexistent_key", "ru") == "nonexistent_key"
    assert t("run_auto_btn", "ru", n=3).startswith("⚡ 3")


def test_explanations_follow_language():
    p = get_predictor()
    df = snapshot(pd.Timestamp("2015-12-30 21:00"))
    row = df.sort_values("risk").iloc[-1]
    en, ru, ur = (p.explain(row, lang=lang) for lang in ("en", "ru", "ur"))
    assert len(en) == len(ru) == len(ur)
    assert any("ghante" in r for r in ru)
    assert not any(URDU_SCRIPT.search(r) for r in ru)
    assert any(URDU_SCRIPT.search(r) for r in ur)
