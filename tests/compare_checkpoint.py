"""Capture the same timeline and time keyboard save to visible text on both servers."""
from pathlib import Path
import secrets
from statistics import median
from time import perf_counter

from browser import run
from compare_tasks import compare


def measure(browser, origin, width, upstream):
    name = "original" if upstream else "port"
    page = browser.new_page(base_url=origin, viewport={"width": width, "height": 810})
    page.set_default_timeout(8000)
    try:
        credentials = dict(username=f"notebook{width}", password=secrets.token_hex(16))
        if upstream:
            response = page.request.post("/api/users", data=credentials, headers={"Origin": origin})
            assert response.ok, response.status
        page.goto("/auth" if upstream else "/")
        page.locator("form input:visible" if upstream else "#username").first.fill(credentials["username"])
        page.fill("input[type=password]", credentials["password"])
        page.click("button[type=submit]" if upstream else "#signup")
        if upstream:
            skip = page.get_by_role("button", name="Skip", exact=True)
            skip.click()
            skip.wait_for(state="hidden")
        else:
            page.locator(".empty").wait_for()
        editor = page.locator("[contenteditable=true]:visible" if upstream else "#editor").first
        folder = Path(__file__).resolve().parents[1] / "docs" / "comparison"
        folder.mkdir(exist_ok=True)

        def capture(state=""):
            page.mouse.move(0, 0)
            page.evaluate("document.fonts.ready")
            page.screenshot(path=folder / f"{name}-{width}{state}.png", animations="disabled")

        editor.wait_for()
        capture("-empty")
        timings = []
        for i in range(21):
            message = f"Notebook entry {i:02d}" if i else "Pack a notebook for the train #travel"
            editor.wait_for()
            editor.focus()
            page.keyboard.insert_text(message)
            if not i:
                capture("-writing")
            start = perf_counter()
            page.keyboard.press("Control+Enter")
            page.locator("article").filter(has_text=message).first.wait_for()
            elapsed = (perf_counter() - start) * 1000
            if i:
                timings.append(elapsed)
            else:
                page.get_by_text("#travel", exact=True).first.wait_for()
                page.wait_for_timeout(600)  # settle entrance animations outside the timed samples
                capture()
        print("RESULT", browser.version, name, width, "median", round(median(timings), 1),
              "p95", round(sorted(timings)[18], 1), flush=True)
    finally:
        page.close()


def checkpoint(browser, origin, width):
    compare(browser, origin, width, scenario=measure)


if __name__ == "__main__":
    run(scenario=checkpoint)
