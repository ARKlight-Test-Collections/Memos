"""Run with python -m tests.calendar_day against the port."""
from playwright.sync_api import expect

from tests.browser import run


def calendar_day(browser, origin, width):
    page = browser.new_page(base_url=origin, viewport={"width": width, "height": 810})
    page.set_default_timeout(6000)
    try:
        page.goto("/")
        page.fill("#username", f"calendar{width}")
        page.fill("#password", "sample-password")
        page.click("#signup")
        expect(page.locator(".empty")).to_be_visible()

        def save(text, container):
            page.fill("#editor", text)
            page.press("#editor", "Control+Enter")
            expect(page.locator(container).filter(has_text=text).first).to_be_visible()

        past = "/calendar/2024/02/29"
        editor = page.locator("#editor")
        editor.fill("Home draft")
        page.goto("/calendar/2024/02/28")
        expect(editor).to_be_visible()
        expect(editor).to_have_value("")
        editor.fill("Previous day draft")
        page.goto(past)
        expect(page.locator("#cal-panel")).to_be_visible()
        expect(editor).to_have_value("")
        save("Leap day note", "#cal-memos")
        # Use a local browser-generated image so the preview needs no network access.
        image = page.screenshot(clip={"x":0, "y":0, "width":8, "height":8})
        panel = page.locator("#cal-memos")
        panel.locator("input[type=file]").set_input_files(
            {"name":"preview.png", "mimeType":"image/png", "buffer":image})
        expect(panel.get_by_text("preview.png")).to_be_visible()
        page.reload()
        expect(page).to_have_url(origin + past)
        expect(page.locator("#cal-memos")).to_contain_text("Leap day note")
        photo = page.locator('[data-date="2024-02-29"] .cal-photos img')
        expect(photo).to_be_visible()
        expect(photo).to_have_js_property("naturalWidth", 8)
        expect(photo).to_have_css("width", "16px" if width < 768 else "36px")
        expect(editor).to_have_value("")
        page.goto("/calendar/2024/02/28")
        expect(editor).to_have_value("Previous day draft")

        if page.locator("#drawer").is_visible():
            page.click("#drawer")
        page.click("#home")
        expect(page.locator("#calendar-view")).to_be_hidden()
        expect(editor).to_have_value("Home draft")
        today = page.evaluate("new Date().toLocaleDateString('sv-SE')")
        save("Regular note", "article")
        page.goto("/calendar/" + today.replace("-", "/"))
        expect(page.locator("#cal-memos")).to_contain_text("Regular note")
        expect(page.locator("#cal-memos")).not_to_contain_text("Leap day note")
        print(f"PASS calendar day {width}px")
    finally:
        page.close()


if __name__ == "__main__":
    run(calendar_day)
