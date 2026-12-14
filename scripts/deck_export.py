"""Build the pitch deck's pictures and files from the running app.

    python scripts/deck_export.py shots  http://localhost:8501/ui/   # app screenshots for slide 3
    python scripts/deck_export.py export http://localhost:8501/ui/   # docs/Pitch_Deck.pdf + .pptx

The live, animated deck is web/deck.html (served at <app>/ui/web/deck.html). The PDF and PPTX are
pictures of each slide with every animation finished, for upload forms that need a file.
"""
import sys
from pathlib import Path

import shutil
import subprocess
import tempfile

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
    videos = record_videos(base)
    build_pptx(imgs, videos)
    for f in imgs + videos:
        f.unlink()
    print("saved docs/Pitch_Deck.pdf and docs/Pitch_Deck.pptx")


FPS = 25
SECONDS = {1: 8, 2: 8, 3: 16, 4: 8, 5: 8}   # slide 3 cycles through four app screens

# Every CSS animation is paused and moved to an exact time for each frame, and the page's timers run on a
# fake clock, so each frame is captured sharp and in step, however slow the screenshot is.
_STEP_JS = """(ms) => {
  window.__vt = (window.__vt || 0) + ms;
  for (const a of document.getAnimations()) {
    if (a.__born === undefined) { a.__born = window.__vt - ms; a.pause(); }
    a.currentTime = window.__vt - a.__born;
  }
}"""


def record_videos(base: str) -> list:
    import imageio_ffmpeg
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    out = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        for i in range(1, 6):
            pg = b.new_page(viewport={"width": 1920, "height": 1080})
            pg.clock.install()
            pg.goto(f"{base}web/deck.html?slide={i}")
            pg.wait_for_load_state("networkidle")
            pg.evaluate("document.fonts.ready")
            pg.evaluate("document.querySelector('.hint').style.display='none'")
            tmp = Path(tempfile.mkdtemp())
            step = 1000 // FPS
            for f in range(SECONDS[i] * FPS):
                pg.clock.run_for(step)
                pg.evaluate(_STEP_JS, step)
                pg.screenshot(path=str(tmp / f"f{f:04d}.jpg"), type="jpeg", quality=92)
            pg.close()
            mp4 = DOCS / f"_slide{i}.mp4"
            subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(tmp / "f%04d.jpg"),
                            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-preset", "slow",
                            "-movflags", "+faststart", str(mp4)], check=True)
            shutil.rmtree(tmp)
            out.append(mp4)
            print("recorded slide", i)
        b.close()
    return out


def _autoplay_timing(spid: int, dur_ms: int) -> str:
    # play the video as soon as the slide opens, once, then hold the last frame
    return f"""<p:timing xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"><p:tnLst><p:par><p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot"><p:childTnLst>
<p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq"><p:childTnLst>
<p:par><p:cTn id="3" fill="hold"><p:stCondLst><p:cond delay="indefinite"/><p:cond evt="onBegin" delay="0"><p:tn val="2"/></p:cond></p:stCondLst><p:childTnLst>
<p:par><p:cTn id="4" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>
<p:par><p:cTn id="5" presetID="1" presetClass="mediacall" presetSubtype="0" fill="hold" nodeType="afterEffect"><p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>
<p:cmd type="call" cmd="playFrom(0.0)"><p:cBhvr><p:cTn id="6" dur="{dur_ms}" fill="hold"/><p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl></p:cBhvr></p:cmd>
</p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:par>
</p:childTnLst></p:cTn><p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst><p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst></p:seq>
<p:video><p:cMediaNode vol="80000" mute="1"><p:cTn id="7" fill="hold" display="0"><p:stCondLst><p:cond delay="indefinite"/></p:stCondLst><p:endCondLst><p:cond evt="onStopAudio" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:endCondLst></p:cTn><p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl></p:cMediaNode></p:video>
</p:childTnLst></p:cTn></p:par></p:tnLst></p:timing>"""


def build_pptx(imgs: list, videos: list) -> None:
    from lxml import etree
    from pptx import Presentation
    from pptx.util import Emu
    prs = Presentation()
    prs.slide_width, prs.slide_height = Emu(12192000), Emu(6858000)
    notes = ["Problem", "Solution", "Demo: live at ai-maintenance-engineer-pk.streamlit.app", "Tech", "Impact"]
    ns = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
    for n, (im, mp4, note) in enumerate(zip(imgs, videos, notes), start=1):
        s = prs.slides.add_slide(prs.slide_layouts[6])
        # the still picture underneath: shows in print, PDF and any viewer that cannot play video
        s.shapes.add_picture(str(im), 0, 0, prs.slide_width, prs.slide_height)
        mv = s.shapes.add_movie(str(mp4), 0, 0, prs.slide_width, prs.slide_height,
                                poster_frame_image=str(im), mime_type="video/mp4")
        sld = s._element
        for old in sld.findall(ns + "timing"):
            sld.remove(old)
        trans = etree.fromstring('<p:transition xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" spd="slow"><p:push dir="l"/></p:transition>')
        timing = etree.fromstring(_autoplay_timing(mv.shape_id, SECONDS[n] * 1000))
        anchor = sld.find(ns + "clrMapOvr")
        anchor.addnext(trans)
        trans.addnext(timing)
        s.notes_slide.notes_text_frame.text = note + ". Animated web version: <live app>/ui/web/deck.html"
    prs.save(str(DOCS / "Pitch_Deck.pptx"))


# Google Slides drops videos from an uploaded PowerPoint but plays animated GIFs, so this version uses one
# looping GIF per slide: everything already on screen, with Ustad, the glow and the flowing parts moving.
GIF_FPS = {1: 10, 2: 10, 3: 5, 4: 10, 5: 10}   # slide 3 is mostly screenshots: fewer frames keep it small
GIF_LOOP_MS = {1: 8000, 2: 8000, 3: 15200, 4: 8000, 5: 8000}   # slide 3: four app screens, 3.8 s each


def record_gifs(base: str) -> list:
    import imageio_ffmpeg
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    out_dir = DOCS / "deck_gifs"
    out_dir.mkdir(exist_ok=True)
    out = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        for i in range(1, 6):
            pg = b.new_page(viewport={"width": 1920, "height": 1080})
            pg.clock.install()
            pg.goto(f"{base}web/deck.html?slide={i}")
            pg.wait_for_load_state("networkidle")
            pg.evaluate("document.fonts.ready")
            pg.evaluate("document.querySelector('.hint').style.display='none'")
            for _ in range(40):                       # play the entrance (4 s) without recording it
                pg.clock.run_for(100)
                pg.evaluate(_STEP_JS, 100)
            tmp = Path(tempfile.mkdtemp())
            step = 1000 // GIF_FPS[i]
            for f in range(GIF_LOOP_MS[i] // step):
                pg.clock.run_for(step)
                pg.evaluate(_STEP_JS, step)
                pg.screenshot(path=str(tmp / f"f{f:04d}.png"))
            pg.close()
            gif = out_dir / f"slide{i}.gif"
            vf = "scale=1280:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=256:stats_mode=full[p];[b][p]paletteuse=dither=sierra2_4a"
            subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-framerate", str(GIF_FPS[i]), "-i", str(tmp / "f%04d.png"),
                            "-filter_complex", vf if i != 3 else vf.replace("stats_mode=full", "stats_mode=diff").replace("dither=sierra2_4a", "dither=bayer:bayer_scale=4:diff_mode=rectangle"), "-loop", "0", str(gif)], check=True)
            shutil.rmtree(tmp)
            out.append(gif)
            print(f"gif slide {i}: {gif.stat().st_size // 1024} KB")
        b.close()
    return out


def google(base: str) -> None:
    from lxml import etree
    from pptx import Presentation
    from pptx.util import Emu
    gifs = record_gifs(base) if base != 'reuse/' else sorted((DOCS / 'deck_gifs').glob('slide*.gif'))
    prs = Presentation()
    prs.slide_width, prs.slide_height = Emu(12192000), Emu(6858000)
    ns = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
    for gif in gifs:
        s = prs.slides.add_slide(prs.slide_layouts[6])
        s.shapes.add_picture(str(gif), 0, 0, prs.slide_width, prs.slide_height)
        trans = etree.fromstring('<p:transition xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" spd="slow"><p:fade/></p:transition>')
        s._element.find(ns + "clrMapOvr").addnext(trans)
    prs.save(str(DOCS / "Pitch_Deck_GoogleSlides.pptx"))
    print("saved docs/Pitch_Deck_GoogleSlides.pptx")


if __name__ == "__main__":
    cmd, base = sys.argv[1], sys.argv[2]
    {"shots": shots, "export": export, "google": google}[cmd](base if base.endswith("/") else base + "/")
