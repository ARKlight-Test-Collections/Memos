"""Compare calendar deep links and navigation against upstream."""
import secrets

from playwright.sync_api import expect

from browser import run
from compare_tasks import compare


def exercise(browser, origin, width, upstream):
    page = browser.new_page(base_url=origin, viewport={"width": width, "height": 810})
    page.set_default_timeout(7000)
    credentials = {"username": "cal" + secrets.token_hex(4), "password": secrets.token_hex(16)}
    headers = {"Origin": origin}
    marker = "calendar-" + secrets.token_hex(8)

    def post(path, body):
        response = page.request.post(origin + path, data=body, headers=headers)
        assert response.ok, (path, response.status)
        return response.json()

    try:
        if upstream:
            post("/api/users", credentials)
            token = post("/api/auth/signin", {"passwordCredentials": credentials})
            headers["Authorization"] = "Bearer " + token["accessToken"]
            post("/api/memos", {"content": marker, "visibility": "PRIVATE"})
            page.context.clear_cookies()
            page.goto("/auth")
            page.locator("form input:visible").first.fill(credentials["username"])
            page.fill("input[type=password]", credentials["password"])
            page.click("form button[type=submit]")
        else:
            post("/api/signup", credentials)
            post("/api/memos", {"content": marker})
            page.goto("/")
        expect(page.locator("article").filter(has_text=marker).first).to_be_visible()
        for index, content in enumerate(["**Train** [tickets](https://example.org)", "```py\nprint(7)\n```",
                                         *[f"Plan {i}\n\nextra" for i in range(8)]]):
            day = min(index + 10, 12)
            memo = {"content":content, "createTime":f"2024-12-{day}T08:{index:02}:00Z"}
            if upstream:
                memo["visibility"] = "PRIVATE"
            post("/api/memos", memo)

        title = page.locator("button[aria-label] .mu-button-label" if upstream else "#cal-title")
        paths = []

        def check(month, label):
            expect(page).to_have_url(origin + "/calendar/" + month)
            expect(title.filter(has_text=label).first).to_be_visible()
            paths.append(page.url.removeprefix(origin))

        page.goto("/calendar/2024/12")
        check("2024/12", "December 2024")
        def cell_for(day):
            attr = "data-calendar-date" if upstream else "data-date"
            return page.locator(f'[{attr}="2024-12-{day}"]')

        if width >= 768:
            expect(cell_for(10)).to_contain_text("Train tickets")
            expect(cell_for(10)).not_to_contain_text("https://")
            expect(cell_for(11)).to_contain_text("print(7)")
            expect(cell_for(12)).to_contain_text("more")
            expect(cell_for(12)).not_to_contain_text("extra")
            paths.extend(cell_for(day).inner_text().splitlines() for day in (10,11,12))
        else:
            expect(cell_for(10)).not_to_contain_text("Train")
            if not upstream:
                expect(cell_for(10).locator(".cal-mark")).to_be_visible()
        cell_for(10).focus()
        page.keyboard.press("ArrowRight")
        expect(cell_for(11)).to_be_focused()
        page.locator('a[aria-label="Next month"]' if upstream else "#cal-next").click()
        check("2025/01", "January 2025")
        page.locator('a[aria-label="Previous month"]' if upstream else "#cal-prev").click()
        check("2024/12", "December 2024")

        today, label = page.evaluate("""() => {
            const d = new Date();
            return [d.toLocaleDateString('sv-SE'),
                    d.toLocaleDateString('en-US', {month:'long', year:'numeric'})];
        }""")
        month = today[:7].replace("-", "/")
        page.goto("/calendar/2023/02/29")
        check(month, label)
        day_path = "/calendar/" + today.replace("-", "/")
        cell = (f'a[href="{day_path}"]' if upstream
                else f'#cal-grid button[data-date="{today}"]')
        page.locator(cell).click()
        expect(page).to_have_url(origin + day_path)
        panel = page.locator("article" if upstream else "#cal-panel")
        expect(panel.filter(has_text=marker).first).to_be_visible()
        return paths + [page.url.removeprefix(origin)]
    finally:
        page.close()


if __name__ == "__main__":
    run(scenario=lambda browser, origin, width: compare(browser, origin, width, exercise))
