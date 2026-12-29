from playwright.sync_api import expect
from browser import run


def library(browser, origin, width):
    page = browser.new_page(base_url=origin, viewport={"width": width, "height": 810})
    page.set_default_timeout(6000)
    page.on("dialog", lambda d: d.accept("51.5, -0.12" if "latitude" in d.message else "Work" if "name" in d.message else '"work" in tags'))
    page.goto("/")
    page.fill("#username", f"library{width}")
    page.fill("#password", "sample-password")
    page.click("#signup")
    expect(page.locator(".empty")).to_be_visible()
    for text in ["One #work", "Two #home"]:
        page.fill("#editor", text)
        page.press("#editor", "Control+Enter")
        expect(page.locator("article").first).to_contain_text(text)
    page.locator("article").first.locator("input[type=file]").set_input_files(
        {"name": "note.txt", "mimeType": "text/plain", "buffer": b"hi"})
    expect(page.get_by_text("note.txt")).to_be_visible()

    def rail(selector):
        if page.locator("#drawer").is_visible() and not page.locator("#sidebar.open").count():
            page.click("#drawer")
        page.locator(selector).click()

    rail("#create-view")
    page.locator("#view-examples button").first.click()
    expect(page.locator("#view-title")).to_have_value("Pinned")
    expect(page.locator("#view-filter")).to_have_value("pinned")
    page.fill("#view-title", "Work")
    page.locator("#view-examples button").nth(1).click()
    expect(page.locator("#view-title")).to_have_value("Work")
    expect(page.locator("#view-filter")).to_have_value('"work" in tags')
    page.get_by_role("button", name="Save", exact=True).last.click()
    expect(page.locator("#view-title")).to_be_hidden()
    if page.locator("#drawer").is_visible(): page.click("#drawer")
    page.get_by_role("button", name="Work", exact=True).click()
    expect(page.locator("article")).to_have_count(1)
    rail("#create-view")
    page.fill("#view-title", "Bad")
    page.fill("#view-filter", "pinned")
    page.get_by_role("button", name="Validate").click()
    expect(page.locator(".form-error")).to_have_text("Filter is valid")
    page.locator("#feed .view-row button").first.click()
    page.fill("#view-title", "Job")
    page.get_by_role("button", name="Save", exact=True).last.click()
    expect(page.locator("#views")).to_contain_text("Job")
    rail("#attachments")
    expect(page.locator(".attachment-row")).to_contain_text("note.txt")
    rail("#home")
    page.locator("article").first.get_by_role("button", name="More").click()
    page.get_by_role("menuitem", name="Set location").click()
    page.locator(".memo-map").click(position={"x": 100, "y": 200})
    expect(page.locator("#status")).to_have_text("Location saved")
    rail("#home")
    rail("#tag-options")
    expect(page.locator("#tag-options")).to_have_attribute("aria-pressed", "true")
    rail("#map")
    expect(page.locator(".memo-map")).to_be_visible()
    expect(page.locator(".map-pin")).to_have_count(1)
    page.close()
    print("PASS library", width)


run(scenario=library)
