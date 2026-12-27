"""Exercise task rendering, updates and archive behavior on the compiled site."""

from playwright.sync_api import expect

from browser import run


def tasks(browser, origin, width):
    page = browser.new_page(base_url=origin, viewport={"width": width, "height": 810})
    page.set_default_timeout(6000)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    try:
        page.goto("/")
        page.fill("#username", f"tasks{width}")
        page.fill("#password", "sample-password")
        page.click("#signup")
        expect(page.locator(".empty")).to_be_visible()
        page.fill("#editor", """**Packing list** #travel

- [ ] Pack bag
  - [x] Passport
  - [ ] Charger

```
- [ ] Example only
```""")
        page.click("#save")
        card = page.locator("article").filter(has_text="Packing list")
        boxes = card.locator("input[type=checkbox]")

        def action(label):
            card.get_by_role("button", name="More").click()
            page.get_by_role("menuitem", name=label, exact=True).click()

        def check_state(*states):
            expect(boxes).to_have_count(len(states))
            for index, checked in enumerate(states):
                expect(boxes.nth(index)).to_be_checked(checked=checked)
            expect(card.locator("pre code")).to_contain_text("- [ ] Example only")

        expect(card.locator("strong")).to_have_text("Packing list")
        expect(card.get_by_text("#travel", exact=True).first).to_be_visible()
        expect(card.locator("li li input[type=checkbox]")).to_have_count(2)
        check_state(False, True, False)
        boxes.nth(2).click()
        check_state(False, True, True)
        page.reload()
        check_state(False, True, True)
        action("Check all tasks")
        check_state(True, True, True)
        action("Uncheck all tasks")
        check_state(False, False, False)
        page.reload()
        check_state(False, False, False)
        action("Archive")
        expect(card).to_have_count(0)
        if page.locator("#drawer").is_visible():
            page.click("#drawer")
        page.click("#views-toggle")
        page.click("#archive")
        check_state(False, False, False)
        for box in boxes.all():
            expect(box).to_be_disabled()
        assert not errors, errors
        print(f"PASS tasks Chromium {width}px")
    finally:
        page.close()


if __name__ == "__main__":
    run(scenario=tasks)
