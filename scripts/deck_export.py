"""Build the pitch deck's pictures and files from the running app.

    python scripts/deck_export.py shots  http://localhost:8501/ui/   # app screenshots for slide 3
    python scripts/deck_export.py export http://localhost:8501/ui/   # docs/Pitch_Deck.pdf + .pptx

The live, animated deck is web/deck.html (served at <app>/ui/web/deck.html). The PDF and PPTX are
pictures of each slide with every animation finished, for upload forms that need a file.
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SHOTS = ROOT / "web" / "deck"
DOCS = ROOT / "docs"


def shots(base: str) -> None:
    SHOTS.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1440, "height": 810}, device_scale_factor=1.5)
        pg.add_init_script("localStorage.setItem('lang','en')")

        def snap(name: str, wait_text: str, settle: int = 2500):
            pg.get_by_text(wait_text, exact=False).first.wait_for(timeout=120_000)
            pg.wait_for_timeout(settle)
            pg.screenshot(path=str(SHOTS / f"shot-{name}.jpg"), quality=84)
            print("saved", name)

        pg.goto(base + "#/floor"); snap("floor", "Live factory floor", 3500)
        pg.goto(base + "#/machine/15"); snap("machine", "Why the AI thinks so", 3000)
        pg.goto(base + "#/new")
        pg.get_by_text("Vibration rising", exact=False).first.click()
        pg.get_by_role("button", name="Check these readings").click()
        snap("readings", "RESULT · MACHINE 24", 3500)
        pg.goto(base + "#/ask")
        pg.locator("#askQ").fill("motor bohat garam ho rahi hai aur awaaz aa rahi hai")
        pg.locator("#askQ").press("Enter")
        pg.get_by_text("Open manual page", exact=False).first.wait_for(timeout=180_000)
        pg.wait_for_timeout(2500)
        pg.locator("#thread").evaluate("el => el.scrollTop = 0")
        pg.wait_for_timeout(500)
        pg.screenshot(path=str(SHOTS / "shot-ask.jpg"), quality=84)
        print("saved ask")
        b.close()


def export(base: str) -> None:
    from pptx import Presentation
    from pptx.util import Emu
    imgs = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1920, "height": 1080})
        for i in range(1, 6):
            pg.goto(f"{base}web/deck.html?still&slide={i}")
            pg.wait_for_load_state("networkidle")
            pg.wait_for_timeout(1800)
            path = DOCS / f"_slide{i}.png"
            pg.screenshot(path=str(path))
            imgs.append(path)
        b.close()
    from PIL import Image
    pages = [Image.open(im).convert("RGB") for im in imgs]
    pages[0].save(DOCS / "Pitch_Deck.pdf", save_all=True, append_images=pages[1:], resolution=144)
    prs = Presentation()
    prs.slide_width, prs.slide_height = Emu(12192000), Emu(6858000)
    notes = ["Problem", "Solution", "Demo: live at ai-maintenance-engineer-pk.streamlit.app", "Tech", "Impact"]
    for im, note in zip(imgs, notes):
        s = prs.slides.add_slide(prs.slide_layouts[6])
        s.shapes.add_picture(str(im), 0, 0, prs.slide_width, prs.slide_height)
        s.notes_slide.notes_text_frame.text = note + ". Animated version: <live app>/ui/web/deck.html"
    prs.save(str(DOCS / "Pitch_Deck.pptx"))
    for im in imgs:
        im.unlink()
    print("saved docs/Pitch_Deck.pdf and docs/Pitch_Deck.pptx")


if __name__ == "__main__":
    cmd, base = sys.argv[1], sys.argv[2]
    {"shots": shots, "export": export}[cmd](base if base.endswith("/") else base + "/")
