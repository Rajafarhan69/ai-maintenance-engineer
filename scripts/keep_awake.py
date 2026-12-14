"""Keep the free Streamlit Community Cloud app awake by visiting it in a real browser.

Streamlit Cloud puts apps to sleep after about 12 hours without visitors, and plain HTTP requests
don't count as visits. This opens the app in headless Chromium, presses the wake-up button if the app
is asleep, and waits until the web interface has really loaded. Run by .github/workflows/keep-awake.yml.

    pip install playwright && playwright install chromium
    python scripts/keep_awake.py [url]
"""
import sys
import time

from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "https://ai-maintenance-engineer-pk.streamlit.app/"
READY_TEXT = "Factory floor"        # shown in the web interface's menu once it has loaded
WAKE_TEXT = "get this app back up"  # Streamlit's "Yes, get this app back up!" button on a sleeping app
TIMEOUT_S = 300


def page_has(page, text: str) -> bool:
    for frame in page.frames:
        try:
            if frame.get_by_text(text, exact=False).count():
                return True
        except Exception:
            pass
    return False


def shows_app(page) -> bool:
    """True only when a visitor can SEE the app: the tab itself is on the web app and its menu is visible.
    (Text inside a hidden frame does not count: on 14 Dec 2026 the app loaded inside Streamlit Cloud's
    hidden frame and visitors saw a white page with a spinner, while a frame search said all was fine.)"""
    try:
        return "/ui/" in page.url and page.main_frame.get_by_text(READY_TEXT, exact=False).first.is_visible()
    except Exception:
        return False


def main() -> int:
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.goto(URL, wait_until="domcontentloaded", timeout=120_000)
        start, woke = time.time(), False
        while time.time() - start < TIMEOUT_S:
            if shows_app(page):
                print(f"App is awake and the interface loaded in {time.time() - start:.0f}s"
                      + (" (it was asleep; woke it up)" if woke else ""))
                page.wait_for_timeout(5_000)  # stay a moment, like a real visitor
                browser.close()
                return 0
            if not woke:
                for frame in page.frames:
                    try:
                        btn = frame.get_by_role("button", name=WAKE_TEXT, exact=False)
                        if btn.count():
                            btn.first.click()
                            woke = True
                            print("App was asleep: pressed the wake-up button")
                            break
                    except Exception:
                        pass
            page.wait_for_timeout(5_000)
        page_url = page.url
        page.screenshot(path="keep_awake_failed.png", full_page=True)
        browser.close()
    print(f"Visitors would NOT see the app: it did not show within {TIMEOUT_S}s (page: {page_url})",
          file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
