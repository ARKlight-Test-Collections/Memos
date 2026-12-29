"""Launch a disposable local instance and exercise the compiled ARKlight page."""
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright


def notebook(browser, origin, width):
    page = browser.new_page(base_url=origin, viewport={"width": width, "height": 810})
    page.set_default_timeout(6000)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto("/")
    page.fill("#username", f"notebook{width}")
    page.fill("#password", "sample-password")
    page.click("#signup")
    expect(page.locator(".empty")).to_be_visible()
    page.click("#open-guide")
    expect(page.locator(".empty")).to_contain_text("Write your first memo")
    expect(page.locator("#editor")).to_be_focused()
    first = page.locator("article").first

    def open_rail():
        if page.locator("#drawer").is_visible():
            page.click("#drawer")

    def action(label):
        first.get_by_role("button", name="More").click()
        page.get_by_role("menuitem", name=label, exact=True).click()

    for text in ["First #personal", "Second #work"]:
        page.fill("#editor", text)
        page.press("#editor", "Control+Enter")
        expect(first).to_contain_text(text)
        if text.startswith("First"):
            action("Pin")
            expect(first.get_by_role("img", name="Pinned")).to_be_visible()
    page.reload()
    expect(first).to_contain_text("First")
    open_rail()
    page.click("#find")
    page.fill("#search", "Second")
    expect(page.locator("article")).to_have_count(1)
    page.click("#clear-search")
    expect(page.locator("article")).to_have_count(2)
    page.fill("#search", "First")
    expect(page.locator("article")).to_have_count(1)
    page.click("#clear-filters")
    expect(page.locator("article")).to_have_count(2)
    expect(page.locator("#search")).to_have_value("")
    expect(page.locator("#clear-search")).to_be_hidden()
    action("Unpin")
    expect(first).to_contain_text("Second")
    action("Archive")
    expect(page.locator("article")).to_have_count(1)
    open_rail()
    page.click("#views-toggle")
    page.click("#archive")
    expect(first).to_contain_text("Second")
    action("Restore")
    expect(page.locator(".empty")).to_be_visible()
    open_rail()
    page.click("#home")
    action("Delete")
    expect(page.locator("#cancel-delete")).to_be_focused()
    page.keyboard.press("Escape")
    expect(page.locator("#delete-dialog")).to_be_hidden()
    action("Delete")
    page.click("#confirm-delete")
    expect(page.locator("article")).to_have_count(1)
    page.reload()
    expect(first).to_contain_text("First")
    open_rail()
    page.click("#storage")
    page.click("#logout")
    expect(page.locator("#auth")).to_be_visible()
    assert not errors, errors
    page.close()
    print(f"PASS Chromium {width}px")


def run(scenario=notebook):
    with tempfile.TemporaryDirectory() as folder, socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        origin = f"http://127.0.0.1:{sock.getsockname()[1]}"
        server = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "server:app", "--ws", "none",
             "--fd", str(sock.fileno()), "--log-level", "warning"],
            cwd=Path(__file__).resolve().parents[1], pass_fds=(sock.fileno(),),
            env=dict(os.environ, MEMOS_DB=str(Path(folder) / "browser.sqlite")),
        )
        try:
            for _ in range(100):
                if server.poll() is not None:
                    raise RuntimeError("FastAPI failed to start")
                try:
                    with urlopen(origin, timeout=1):
                        break
                except OSError:
                    time.sleep(.1)
            else:
                raise TimeoutError("FastAPI startup")
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=os.getenv("CHROME"))
                try:
                    for width in (1280, 375):
                        scenario(browser, origin, width)
                finally:
                    browser.close()
        finally:
            server.terminate()
            server.wait(timeout=10)


if __name__ == "__main__":
    run()
