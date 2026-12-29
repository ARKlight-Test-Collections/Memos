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
        page.reload()
        expect(page).to_have_url(origin + past)
        expect(page.locator("#cal-memos")).to_contain_text("Leap day note")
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
