"""Compare the calendar year picker's routes, dismissal, and history."""
import os
import secrets
from pathlib import Path

from playwright.sync_api import expect

from browser import run
from compare_tasks import compare


def exercise(browser, origin, width, upstream):
    page = browser.new_page(base_url=origin, viewport={"width": width, "height": 810})
    page.set_default_timeout(7000)
    credentials = {"username": "year" + secrets.token_hex(4), "password": secrets.token_hex(16)}
    routes = []
    captures = []

    def route(path):
        expect(page).to_have_url(origin + path)
        routes.append(page.url.removeprefix(origin))

    try:
        response = page.request.post("/api/users" if upstream else "/api/signup",
                                     data=credentials, headers={"Origin": origin})
        assert response.ok, response.status
        if upstream:
            page.goto("/auth")
            page.locator("form input:visible").first.fill(credentials["username"])
            page.fill("input[type=password]", credentials["password"])
            page.click("form button[type=submit]")
            expect(page.locator("form input[type=password]")).to_be_hidden()

        title = page.locator('h1 button[aria-label$="Select month"]' if upstream else "#cal-title")
        picker = page.locator('[role="dialog"][aria-label="Select month"]' if upstream else "#cal-picker")
        year_title = picker.locator("h2" if upstream else "#year-title")
        months = picker.locator('[role="group"]' if upstream else "#year-months")
        next_year = picker.locator('a[aria-label="Next year"]' if upstream else "#year-next")
        prev_year = picker.locator('a[aria-label="Previous year"]' if upstream else "#year-prev")

        def check_year(year):
            route(f"/calendar/{year}")
            expect(picker).to_be_visible()
            expect(year_title).to_have_text(str(year))
            expect(months.locator("a" if upstream else ".cal-month")).to_have_count(12)

        def check_month(path, label):
            route(path)
            expect(picker).to_be_hidden()
            expect(title).to_have_text(label)

        december = "/calendar/2024/12"
        march = "/calendar/2025/03"
        page.goto(december)
        check_month(december, "December 2024")
        title.click()
        check_year(2024)

        def capture(year):
            if not (folder := os.getenv("YEAR_CAPTURE")):
                return
            root = Path(folder)
            root.mkdir(exist_ok=True, parents=True)
            name = f"{width}-{year}-{'reference' if upstream else 'port'}"
            page.mouse.move(0, 0)
            page.evaluate("document.fonts.ready")
            picker.evaluate("""async e => {
                await Promise.allSettled(e.getAnimations({subtree:true})
                    .filter(a=>a.effect.getTiming().iterations !== Infinity).map(a=>a.finished));
                await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
            }""")
            page.screenshot(path=root / f"{name}-page.png", animations="disabled")
            image = picker.screenshot(path=root / f"{name}.png", animations="disabled")
            box = picker.bounding_box()
            print(name, box, flush=True)
            # Compare the same Chromium encoder's lossless output, including the edges.
            if not upstream:
                reference = root / f"{width}-{year}-reference.png"
                assert image == reference.read_bytes(), f"Picker differs: {name} vs {reference}"
            captures.append(box)

        capture(2024)
        next_year.click()
        check_year(2025)
        capture(2025)
        months.locator(f'a[href="{march}"]' if upstream else ".cal-month[data-month='2025-03']").click()
        check_month(march, "March 2025")

        title.click()
        check_year(2025)
        prev_year.click()
        check_year(2024)
        page.keyboard.press("Escape")
        check_month(march, "March 2025")

        # Neither changing years nor dismissing should leave a picker entry in the way.
        page.go_back()
        check_month(december, "December 2024")
        page.go_forward()
        check_month(march, "March 2025")

        leap = "/calendar/2024/02/29"
        page.goto(leap)
        check_month(leap, "February 2024")
        title.press("Enter")
        check_year(2024)
        links = months.locator("a" if upstream else ".cal-month")
        expect(links.nth(1)).to_be_focused()
        page.keyboard.press("ArrowDown")
        expect(links.nth(5 if width >= 541 else 4)).to_be_focused()
        page.keyboard.press("Home")
        expect(links.first).to_be_focused()
        page.keyboard.press("ArrowRight")
        page.keyboard.press("Enter")
        check_month(leap, "February 2024")

        page.goto("/calendar/2024")
        check_year(2024)
        page.keyboard.press("Escape")
        check_month("/calendar/2024/01", "January 2024")
        print("PASS year picker", "reference" if upstream else "port", width, flush=True)
        return routes, captures
    finally:
        page.close()


if __name__ == "__main__":
    run(scenario=lambda browser, origin, width: compare(browser, origin, width, exercise))
